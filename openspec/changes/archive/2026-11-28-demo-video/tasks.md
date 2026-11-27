# Tasks: demo-video

One group, one pull request.

## 1. A demo button that plays the video in a dialog (PR `feat/demo-video`)

- [x] 1.1 Write the failing tests first:
  - `web/src/components/DemoVideo.test.tsx`: "opens the video in a dialog and plays it" and "pauses the video when
    the dialog closes";
  - `web/src/app/page.test.tsx`: "offers the demo behind a button" and "serves the video from the app itself";
  - `web/src/lib/security.test.ts`: "keeps media to the app's own origin".

  verify: the new tests fail, except the policy test, which pins the policy as it is, and the Notes quote the
  failures.
- [x] 1.2 Add the button and the dialog, copy `public/` into the web image, and fetch the video in the compose smoke
  (design decisions 1 to 3). verify: `make web-lint web-types web-test` passes.
- [x] 1.3 Encode the video and its still image into `web/public/demo/` (design decision 4). verify: "serves the
  video from the app itself" passes, the Notes give the file's size, and a production build plays the video from
  the button in a browser.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows `demo-video`, and
  `make spec` passes.

## Notes

- 2026-11-28, drafted at the maintainer's request for a demo button that plays the video in a pop-up, not embedded
  in any page.
- 2026-11-28, task 1.1, checked on the maintainer's machine at `8d9d3b9`. The policy test passed on arrival, since
  it pins the policy as it was. The others failed as they should:
  - `DemoVideo.test.tsx`: "Failed to resolve import "./DemoVideo"";
  - "offers the demo behind a button": the page had no such button;
  - "serves the video from the app itself": "ENOENT: no such file or directory, open
    '…/web/public/demo/repolens-demo.mp4'".
- 2026-11-28, task 1.2, checked on the same machine: `make web-lint web-types web-test` passes, within `make check`.
  The compose smoke's new check runs in CI's `compose-smoke` job, not in `make check`.
- 2026-11-28, task 1.3. The video is the final take of 28 Nov 2026, re-encoded at 1280x720 with H.264 (CRF 28) and
  AAC at 64 kb/s: 278.25 s and 8,615,379 bytes. Its still image is the take's frame of an open citation, checked
  against the index: 1280x720, 111,333 bytes.
- 2026-11-28, checked live in a production build, served by `.next/standalone/server.js` with `public/` beside it,
  as the image does, in Chromium at 1440x900:
  - a range request for the video answered 206 with `video/mp4`;
  - the first build fetched the still image with the page, from the closed dialog. "offers the demo behind a
    button" and "opens the video in a dialog and plays it" then required no still image before the press, failed
    at `b2d71b8`, and pass since `5b3ab15`, which sets it on the first press;
  - after that fix, a fresh page load requested nothing under `/demo/`;
  - pressing "Watch the demo" opened the dialog as a modal, with focus on its close button, and the video played
    with sound;
  - Escape closed it and paused the video, and focus went back to the button. A click on the backdrop did the same.
- 2026-11-28, review by the reviewer agent: no blocker. Fixed:
  - **Should-fix.** The design's decision 2 had been edited in place when the still image moved to the first press.
    It now says so in a dated "Found while building" note.
  - **Notes.**
    - The dialog keeps to 92% of the screen's height and scrolls, so its controls stay reachable on a short screen.
    - The close button's hover colours are now contrast pairs.
    - The stand-in `close()` does nothing on a closed dialog, as a browser does.
    - The tests click the panel's padding, and cover a browser that refuses to play.
    - The file check reads the still image's JPEG bytes, and closes what it opens.

  Not changed: `play()`'s rejection is still caught without a branch. A refused start leaves the controls, and a
  video that fails to load shows its own error in the player. The comment now says both.
- 2026-11-28, `make check` on the final commit: 13 spec items, 464 API tests with 2 skipped (95.05% of lines and
  branches), and 165 web tests, covering 99.54% of statements, 97.34% of branches, 100% of functions and 100% of
  lines.
