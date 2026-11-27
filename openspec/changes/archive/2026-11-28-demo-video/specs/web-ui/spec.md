# Spec Delta: web-ui

## ADDED Requirements

### Requirement: A demo button plays the video in a dialog

The home page SHALL show a "Watch the demo" button that opens a modal dialog and plays a demo video of RepoLens in
it. No page SHALL show the video, or load more of it than nothing, until the button is pressed. Escape, the dialog's
close button, or a click outside the video SHALL close the dialog and pause the video. The app SHALL serve the video
and its still image itself, so the Content-Security-Policy stays limited to the app's own origin. The dialog SHALL
credit the video's music.

#### Scenario: The page offers the demo behind a button

- **WHEN** the home page renders
- **THEN** it shows a "Watch the demo" button, and its only video sits in a closed dialog, with controls,
  `preload="none"`, no still image yet, and a source `/demo/repolens-demo.mp4` of type `video/mp4`
- **AND** `web/src/app/page.test.tsx` ("offers the demo behind a button") proves it

#### Scenario: The button opens the video

- **WHEN** the reader presses "Watch the demo"
- **THEN** the dialog opens as a modal, the video gets its still image under `/demo/`, and it starts playing
- **AND** `web/src/components/DemoVideo.test.tsx` ("opens the video in a dialog and plays it") proves it

#### Scenario: Closing the dialog pauses the video

- **WHEN** the reader closes the dialog with its close button, with Escape, or by a click outside the video
- **THEN** the dialog closes and the video pauses, and a click inside the dialog leaves it open
- **AND** `web/src/components/DemoVideo.test.tsx` ("pauses the video when the dialog closes") proves it

#### Scenario: The files are the app's own

- **WHEN** the check reads `web/public/demo/`
- **THEN** the video and its still image are there, and the video is an MP4 under 10 MB
- **AND** `web/src/app/page.test.tsx` ("serves the video from the app itself") proves it

#### Scenario: Media from another host stays blocked (negative)

- **GIVEN** the Content-Security-Policy the app sends
- **WHEN** it is read
- **THEN** it sets no `media-src`, so media falls back to `default-src 'self'` and a video from another host would
  not load
- **AND** `web/src/lib/security.test.ts` ("keeps media to the app's own origin") proves it

#### Scenario: The stack serves the video

- **WHEN** the compose smoke asks the web app for the first bytes of `/demo/repolens-demo.mp4`
- **THEN** it answers `206 Partial Content` with the type `video/mp4`, so a player can seek
- **AND** `scripts/compose-smoke.sh` proves it
