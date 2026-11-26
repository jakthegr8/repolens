import { describe, expect, it } from "vitest";

import { ANSWER_EVENTS, sse, streamOf } from "./events.fixture";
import { readEvents, type ServerEvent } from "./sse";

const MALFORMED = 'event: token\ndata: {"text": "cut off\n\n';

// Every event of a run, with one malformed data line between the provisional text and the answer.
const text = [...ANSWER_EVENTS.slice(0, 4), MALFORMED, ...ANSWER_EVENTS.slice(4)].join("");

const expected: ServerEvent[] = ANSWER_EVENTS.map((block) => {
  const [eventLine, dataLine] = block.split("\n");
  return { event: eventLine.slice("event: ".length), data: JSON.parse(dataLine.slice("data: ".length)) };
});

function chunked(bytes: Uint8Array, sizes: number[]): Uint8Array[] {
  const chunks: Uint8Array[] = [];
  let at = 0;
  for (let i = 0; at < bytes.length; i++) {
    const size = sizes[i % sizes.length];
    chunks.push(bytes.slice(at, at + size));
    at += size;
  }
  return chunks;
}

async function collect(stream: ReadableStream<Uint8Array>): Promise<ServerEvent[]> {
  const events: ServerEvent[] = [];
  for await (const event of readEvents(stream)) events.push(event);
  return events;
}

describe("readEvents", () => {
  it("parses events split across reads", async () => {
    const bytes = new TextEncoder().encode(text);
    // Single bytes split the em dash in the provisional text, a three-byte character, across reads.
    for (const sizes of [[bytes.length], [1], [2], [3], [7, 1, 13], [64, 5, 2, 31]]) {
      expect(await collect(streamOf(chunked(bytes, sizes)))).toEqual(expected);
    }
  });

  it("reads CRLF line endings and skips comments", async () => {
    const block = sse("step", { kind: "retrieve", hits: 2 }).replaceAll("\n", "\r\n");
    const events = await collect(streamOf([": keep-alive\r\n\r\n", block.slice(0, 20), block.slice(20)]));
    expect(events).toEqual([{ event: "step", data: { kind: "retrieve", hits: 2 } }]);
  });

  it("drops an event the stream cut off", async () => {
    const events = await collect(streamOf([sse("done", {}).slice(0, -1)]));
    expect(events).toEqual([]);
  });

  it("reads the event name and its data, and nothing else", async () => {
    const stream = [
      // Fields the page has no use for, and data that runs over two lines.
      'id: 7\nretry: 100\nevent: step\ndata: {"kind": "retrieve",\ndata: "hits": 2}\n\n',
      // No event line: the name defaults to "message".
      'data: {"plain": true}\n\n',
      // No space after the colons.
      'event:token\ndata:{"text":"tight"}\n\n',
      // An event with no data, and one whose data line has no colon and so no value.
      "event: ping\n\n",
      "event: token\ndata\n\n",
      // JSON that is not an object.
      "event: token\ndata: [1, 2]\n\n",
      "event: token\ndata: null\n\n",
      "event: token\ndata: 7\n\n",
      'event: done\ndata: {"answer_id": null}\n\n',
    ];

    expect(await collect(streamOf(stream))).toEqual([
      { event: "step", data: { kind: "retrieve", hits: 2 } },
      { event: "message", data: { plain: true } },
      { event: "token", data: { text: "tight" } },
      { event: "done", data: { answer_id: null } },
    ]);
  });

  it("frees the stream when its reader stops early", async () => {
    const stream = streamOf(ANSWER_EVENTS);
    for await (const event of readEvents(stream)) {
      expect(event.event).toBe("step");
      break;
    }
    // The lock is released, so the caller can cancel the rest.
    expect(stream.locked).toBe(false);
    await stream.cancel();
  });
});
