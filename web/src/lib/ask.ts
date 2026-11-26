import { errorMessage } from "./api";
import { history, type ChatAction, type ChatState } from "./chat";
import { readEvents } from "./sse";

/**
 * Sends a question, with the chat's earlier answers as history, to the web server's `/api/ask`, and feeds the
 * events that stream back to the chat. A JSON error before the stream, or a stream that stops before `done`,
 * ends the run with that error.
 */
export async function ask(
  question: string,
  state: ChatState,
  dispatch: (action: ChatAction) => void,
  fetchImpl: typeof fetch = fetch,
): Promise<void> {
  const body = JSON.stringify({ question, history: history(state) });
  dispatch({ type: "ask", question });
  let response: Response;
  try {
    response = await fetchImpl("/api/ask", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body,
    });
  } catch {
    // fetch rejects only when no response came back at all; the run ends with that as its error.
    dispatch({ type: "fail", message: "The web server could not be reached." });
    return;
  }
  const stream = response.ok && response.headers.get("content-type")?.startsWith("text/event-stream");
  if (!stream || !response.body) {
    dispatch({ type: "fail", message: await errorMessage(response) });
    return;
  }
  let finished = false;
  try {
    for await (const event of readEvents(response.body)) {
      dispatch({ type: "event", event });
      if (event.event === "done") finished = true;
    }
  } catch {
    // The connection dropped part-way. The run then has no `done`, which the check below reports.
  }
  if (!finished) dispatch({ type: "fail", message: "The answer stream ended before the run finished." });
}
