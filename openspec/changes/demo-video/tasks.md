# Tasks: demo-video

One group, one pull request.

## 1. A demo button that plays the video in a dialog (PR `feat/demo-video`)

- [ ] 1.1 Write the failing tests first:
  - `web/src/components/DemoVideo.test.tsx`: "opens the video in a dialog and plays it" and "pauses the video when
    the dialog closes";
  - `web/src/app/page.test.tsx`: "offers the demo behind a button" and "serves the video from the app itself";
  - `web/src/lib/security.test.ts`: "keeps media to the app's own origin".

  verify: the new tests fail, except the policy test, which pins the policy as it is, and the Notes quote the
  failures.
- [ ] 1.2 Add the button and the dialog, copy `public/` into the web image, and fetch the video in the compose smoke
  (design decisions 1 to 3). verify: `make web-lint web-types web-test` passes.
- [ ] 1.3 Encode the video and its still image into `web/public/demo/` (design decision 4). verify: "serves the
  video from the app itself" passes, the Notes give the file's size, and a production build plays the video from
  the button in a browser.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows `demo-video`, and
  `make spec` passes.

## Notes

- 2026-11-28, drafted at the maintainer's request for a demo button that plays the video in a pop-up, not embedded
  in any page.
