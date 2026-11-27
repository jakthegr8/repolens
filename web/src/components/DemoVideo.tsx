"use client";

import { useRef, useState } from "react";

/**
 * A button that plays the demo video in a modal dialog. The video waits in the closed dialog with preload="none", so
 * the page loads nothing for it until the button is pressed: not even its still image, which Chromium fetches for a
 * video in a closed dialog, so the image is set on the first press. The press starts playback, which a browser
 * allows with sound only from inside the press's own handler. Closing the dialog, by Escape, its close button or a
 * click on the backdrop, pauses the video.
 */
export function DemoVideo() {
  const dialog = useRef<HTMLDialogElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [opened, setOpened] = useState(false);

  function open() {
    setOpened(true);
    dialog.current?.showModal();
    // A browser that refuses to start it leaves the controls for the reader to press play, and a video that fails to
    // load shows its own error in the player, so the rejection needs no handling here.
    video.current?.play().catch(() => undefined);
  }

  return (
    <>
      <button
        type="button"
        onClick={open}
        className="inline-flex h-12 w-fit items-center gap-3 rounded-full border border-sage-200 bg-white pl-1.5 pr-5 text-sm font-semibold text-sage-900 shadow-sm transition hover:-translate-y-px hover:shadow-md dark:border-sage-800 dark:bg-sage-900 dark:text-sage-100"
      >
        <span
          aria-hidden="true"
          className="grid size-9 place-items-center rounded-full bg-lens-700 text-white dark:bg-lens-400 dark:text-sage-950"
        >
          <svg viewBox="0 0 16 16" className="size-4 fill-current">
            <path d="M5.5 3.2V12.8L13 8Z" />
          </svg>
        </span>
        Watch the demo
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="demo-heading"
        onClose={() => video.current?.pause()}
        onClick={(event) => {
          // A click on the backdrop lands on the dialog itself; everything inside it sits in the panel below.
          if (event.target === event.currentTarget) dialog.current?.close();
        }}
        className="m-auto max-h-[92dvh] w-[min(92vw,1040px)] max-w-none overflow-y-auto rounded-3xl border border-sage-200 bg-white p-0 text-sage-900 shadow-2xl backdrop:bg-sage-950/70 backdrop:backdrop-blur-sm dark:border-sage-800 dark:bg-sage-900 dark:text-sage-100"
      >
        <div className="flex flex-col gap-3 p-4 sm:p-5">
          <div className="flex items-center justify-between gap-4">
            <h2 id="demo-heading" className="text-base font-semibold">
              RepoLens demo
            </h2>
            <button
              type="button"
              aria-label="Close the demo"
              onClick={() => dialog.current?.close()}
              className="grid size-9 cursor-pointer place-items-center rounded-full text-sage-600 hover:bg-sage-100 dark:text-sage-400 dark:hover:bg-sage-800"
            >
              <svg viewBox="0 0 16 16" fill="none" aria-hidden="true" className="size-4 stroke-current">
                <path d="M4 4L12 12M12 4L4 12" strokeWidth="1.8" strokeLinecap="round" />
              </svg>
            </button>
          </div>
          <video
            ref={video}
            controls
            preload="none"
            playsInline
            poster={opened ? "/demo/repolens-demo-poster.jpg" : undefined}
            width={1280}
            height={720}
            className="aspect-video h-auto w-full rounded-2xl bg-sage-950"
          >
            <source src="/demo/repolens-demo.mp4" type="video/mp4" />
          </video>
          <p className="text-xs text-sage-600 dark:text-sage-400">
            Music: “Inspired” by Kevin MacLeod (incompetech.com), licensed under CC BY 4.0.
          </p>
        </div>
      </dialog>
    </>
  );
}
