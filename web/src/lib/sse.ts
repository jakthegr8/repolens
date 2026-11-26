/** One server-sent event, with its data parsed as one JSON object, as the API's `/ask` stream sends them. */
export type ServerEvent = { event: string; data: Record<string, unknown> };

/**
 * Reads server-sent events from a fetch body. Events may be split across reads at any byte. An event whose data
 * is not one JSON object is skipped, and so is an event the stream ended in the middle of. Lines end in LF or CRLF;
 * the API never sends a bare CR.
 */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<ServerEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let event = "message";
  let data: string[] = [];
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const raw of lines) {
        const line = raw.endsWith("\r") ? raw.slice(0, -1) : raw;
        if (line === "") {
          const parsed = parse(event, data);
          if (parsed) yield parsed;
          event = "message";
          data = [];
          continue;
        }
        const colon = line.indexOf(":");
        if (colon === 0) continue; // a comment
        const field = colon === -1 ? line : line.slice(0, colon);
        const value = colon === -1 ? "" : line.slice(colon + 1).replace(/^ /, "");
        if (field === "event") event = value;
        else if (field === "data") data.push(value);
      }
    }
  } finally {
    reader.releaseLock();
  }
}

function parse(event: string, data: string[]): ServerEvent | null {
  if (data.length === 0) return null;
  let value: unknown;
  try {
    value = JSON.parse(data.join("\n"));
  } catch {
    return null; // malformed data: the event is skipped, and the stream goes on
  }
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  return { event, data: value as Record<string, unknown> };
}
