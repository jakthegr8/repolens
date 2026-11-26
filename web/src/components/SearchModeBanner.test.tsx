import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { getApiHealth } from "@/lib/api";

import { SearchModeBanner } from "./SearchModeBanner";

function health(fields: object) {
  const body = { status: "ok", db: "ok", version: "0.2.0", ...fields };
  return getApiHealth("http://api.test", async () => Response.json(body));
}

const BANNER = /answers need an Anthropic API key/i;

describe("SearchModeBanner", () => {
  it("shows the banner without a key", async () => {
    const { answers } = await health({ answers: "no_key" });
    render(<SearchModeBanner answers={answers} searchMode={false} />);
    const banner = screen.getByRole("note");
    expect(banner).toHaveTextContent(BANNER);
    expect(banner).toHaveTextContent(/search results/);
  });

  it("hides the banner with a key", async () => {
    const { answers } = await health({ answers: "enabled" });
    render(<SearchModeBanner answers={answers} searchMode={false} />);
    expect(screen.queryByText(BANNER)).toBeNull();
  });

  it("shows the banner for a search-mode answer", async () => {
    const { answers } = await health({ answers: "enabled" });
    render(<SearchModeBanner answers={answers} searchMode />);
    expect(screen.getByText(BANNER)).toBeInTheDocument();
  });

  it("shows no banner while health does not report answers", async () => {
    const { answers } = await health({});
    expect(answers).toBe("unknown");
    render(<SearchModeBanner answers={answers} searchMode={false} />);
    expect(screen.queryByText(BANNER)).toBeNull();
  });
});
