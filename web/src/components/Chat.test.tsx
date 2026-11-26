import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ANSWER_EVENTS, eventStream, sse } from "@/lib/events.fixture";

import { Chat } from "./Chat";

describe("Chat", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("asks a question and shows the streamed answer", async () => {
    const fetchMock = vi.fn(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "How are passwords hashed?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.getByText("How are passwords hashed?")).toBeInTheDocument();
    expect(screen.getByText("Retrieved 6 passages")).toBeInTheDocument();
    expect(screen.getByText(/open_file/)).toBeInTheDocument();
    expect(screen.getByText(/\$0\.012 for 1 answer/)).toBeInTheDocument();
    expect(screen.queryByText(/answers need an Anthropic API key/i)).toBeNull();
    expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled();
    expect(screen.getByLabelText("Question")).toHaveValue("");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("prints steps it cannot read as text", async () => {
    const steps = [
      sse("step", { kind: "rewrite", question: { text: "q" } }),
      sse("step", { kind: "tool", name: ["open_file"], input: "app/auth.py", ok: 1, handles: null }),
      sse("step", { kind: 42 }),
    ];
    vi.stubGlobal("fetch", vi.fn(async () => eventStream([...steps, ...ANSWER_EVENTS])));
    render(<Chat answers="enabled" />);

    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "How are passwords hashed?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.getByText("Rewrote the question as: [object Object]")).toBeInTheDocument();
    expect(screen.getByText('open_file "app/auth.py"')).toBeInTheDocument();
  });
});
