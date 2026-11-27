# Proposal: demo-video

## Why

A first-time reader meets RepoLens on its home page, which has a headline and an empty ingest form, and nothing that
shows the product working. A demo video now exists, about four and a half minutes long. It indexes a repository
from an empty start, asks three questions, opens a citation and the "Why this answer" drawer, then explains how
RepoLens is built and tested. The maintainer asked for it behind a demo button that opens it in a pop-up, and not
embedded in any page.

## What Changes

- **A "Watch the demo" button** under the home page's introduction.
- **The button opens a modal dialog that plays the video.** Escape, the close button or a click outside the video
  closes the dialog and pauses the video.
- **Nothing on the page shows or loads the video until the button is pressed.** The dialog is closed, and its
  video has `preload="none"`.
- **The app serves the video and its still image itself,** from `web/public/demo/`, so the
  Content-Security-Policy stays as it is. The web image copies `public/`, which it did not before, and the compose
  smoke fetches the video.
- **The music's CC BY credit** stands under the video in the dialog.

## Capabilities

### Modified Capabilities

- `web-ui`: a demo button plays the video in a dialog, served by the app itself.

## Out of Scope

- **The README.** It does not show the video.
- **A transcript, or a captions track.** The video's captions are part of its picture.
- **Hosting on a video service** (Loom, YouTube). An embed would need `frame-src` opened and would load a third
  party.
- **Re-recording the video** when the app changes. It shows the app as it was on 28 Nov 2026.

## Assumptions Taken as Defaults

- **One H.264 file at 1280x720, under 10 MB,** keeps the image small.
- **The still image** is a frame of the video that shows a cited answer.

## Impact

- **Repository and image size:** both grow by the video, under 10 MB.
- **Dependencies:** none. The dialog is the browser's `<dialog>` element.
- **Spend:** none. Nothing here calls a model.
