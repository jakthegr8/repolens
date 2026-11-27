import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DemoVideo } from "./DemoVideo";

// jsdom has no showModal() or close(). These stand in for the browser's: close() on an open dialog fires "close",
// as a browser does whatever closed it, Escape included, and does nothing on a closed one.
const showModal = vi.fn(function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
});
const close = vi.fn(function (this: HTMLDialogElement) {
  if (!this.hasAttribute("open")) return;
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
});

beforeEach(() => {
  Object.assign(HTMLDialogElement.prototype, { showModal, close });
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockReturnValue(undefined);
});

afterEach(() => {
  const prototype = HTMLDialogElement.prototype as Partial<HTMLDialogElement>;
  delete prototype.showModal;
  delete prototype.close;
  showModal.mockClear();
  close.mockClear();
  vi.restoreAllMocks();
});

function setup() {
  const { container } = render(<DemoVideo />);
  const dialog = container.querySelector("dialog")!;
  const video = dialog.querySelector("video")!;
  const open = () => fireEvent.click(screen.getByRole("button", { name: "Watch the demo" }));
  return { dialog, video, open };
}

describe("DemoVideo", () => {
  it("opens the video in a dialog and plays it", () => {
    const { dialog, video, open } = setup();
    expect(dialog).not.toHaveAttribute("open");
    expect(video).toHaveAttribute("preload", "none");
    expect(video).not.toHaveAttribute("poster");
    expect(video.play).not.toHaveBeenCalled();

    open();

    expect(showModal).toHaveBeenCalledTimes(1);
    expect(dialog).toHaveAttribute("open");
    expect(video.play).toHaveBeenCalledTimes(1);
    expect(video).toHaveAttribute("poster", "/demo/repolens-demo-poster.jpg");
    // The dialog is named by its heading, and its video keeps its controls.
    expect(screen.getByRole("dialog", { name: "RepoLens demo" })).toBe(dialog);
    expect(video).toHaveAttribute("controls");
  });

  it("stays open with its controls when the browser refuses to play", async () => {
    const { dialog, video, open } = setup();
    vi.mocked(video.play).mockRejectedValueOnce(new DOMException("The user has not interacted", "NotAllowedError"));

    open();
    await Promise.resolve(); // let the refusal settle: it must not escape as an unhandled rejection

    expect(dialog).toHaveAttribute("open");
    expect(video).toHaveAttribute("controls");
  });

  it("pauses the video when the dialog closes", () => {
    const { dialog, video, open } = setup();

    // The close button.
    open();
    fireEvent.click(screen.getByRole("button", { name: "Close the demo" }));
    expect(dialog).not.toHaveAttribute("open");
    expect(video.pause).toHaveBeenCalledTimes(1);

    // Escape: the browser closes the dialog itself and fires "close".
    open();
    dialog.removeAttribute("open");
    fireEvent(dialog, new Event("close"));
    expect(video.pause).toHaveBeenCalledTimes(2);

    // A click inside the dialog leaves it open; a click on the backdrop lands on the dialog itself, and closes it.
    open();
    const heading = screen.getByRole("heading", { name: "RepoLens demo" });
    fireEvent.click(heading);
    fireEvent.click(heading.closest("div")!.parentElement!); // the panel's padding
    fireEvent.click(video);
    expect(dialog).toHaveAttribute("open");
    fireEvent.click(dialog);
    expect(dialog).not.toHaveAttribute("open");
    expect(video.pause).toHaveBeenCalledTimes(3);
  });
});
