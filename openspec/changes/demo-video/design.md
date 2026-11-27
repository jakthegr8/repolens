# Design: demo-video

## Context

The video is made outside the repository, from a recorded browser take, a narration and a music bed. Its master is
1600x900 and 28 MB. The web app is a Next.js app built as a standalone server. Its Content-Security-Policy sets
`default-src 'self'` and `frame-src 'none'`, and its fonts and logo already load from the app itself (`web-ui`,
"Fonts and the logo load from the app"). The app has no dialog yet.

## Goals / Non-Goals

Goals: a reader can watch the video from the home page in one click, served without a third party, and the page
costs nothing more until they do.

Non-goals: the video on any page, the README, a transcript, and keeping the video in step with later app changes.

## Decisions

### 1. A button and the browser's own dialog

A "Watch the demo" button under the introduction opens a `<dialog>` with `showModal()`. The browser then keeps
focus inside the dialog, closes it on Escape, puts it above the page with a backdrop, and returns focus to the
button when it closes. A close button and a click on the backdrop close it too. Closing pauses the video, and
opening it again carries on from there.

- Rejected: a dialog library. The `<dialog>` element does what is needed with no dependency.
- Rejected: the video on the page, under the introduction or beside it. The maintainer tried both and asked for a
  button instead.

### 2. The video plays from the button's press

The `<video>` element stays in the closed dialog with `preload="none"`, so the page downloads nothing for it.
The click that opens the dialog also calls `play()`. A browser allows sound when playback starts from a press, and
Safari allows it only inside that press's handler, which is why the element exists before the press. If a browser
still refuses, its controls stay for the reader to press play. The still image is set when the dialog opens: on a
video in a closed dialog, Chromium still fetches the still image with the page.

- Rejected: creating the element when the dialog opens, with `autoplay`. The element would appear after the
  press's handler had returned, and Safari would block its sound.

Found while building (2026-11-28): the first build set the still image on the video from the start. Checked in a
production build, Chromium fetched it with the page, although the dialog was closed and the video had
`preload="none"`. The image is now set on the first press, and the page tests require no still image before it.

### 3. The app serves the video itself

The video and its still image live in `web/public/demo/`, and Next.js serves them at `/demo/`, with range requests
for seeking. The page names no other host, so `default-src 'self'` already allows the video, and the policy does
not change. The web image copies `public/` into the standalone server; until now it had no `public/` to copy.

- Rejected: a Loom or YouTube embed. It needs `frame-src` opened, it loads a third party with its cookies, and it
  needs an account on that service.
- Rejected: Git LFS. A clone then needs LFS, and GitHub meters LFS bandwidth.

### 4. One file, under 10 MB

The video is encoded once, at 1280x720 with H.264 and AAC, with its index at the front (`+faststart`) so it starts
before it has fully loaded. A test fails if the file grows past 10 MB.

- Rejected: the 1600x900 master. At 28 MB it is three times the download, for a similar picture at the size the
  dialog shows it.

## Risks / Trade-offs

- **The video ages.** It shows the app on 28 Nov 2026.
- **jsdom has no `showModal()`.** The component tests stand in for it, and the production build was checked in a
  browser.
