# Proposal: forged-citation-chips

## Why

A model can attach a citation chip to a claim the server never tied to it. The server breaks links the model
writes to `#cite-n`, but only when the destination is spelled literally. Markdown decodes character references
and backslash escapes in a link's destination, so `[1](#cite&#45;1)`, `[1](#cite\-1)`, `[1](<#cite&#x2d;1>)` and a
reference definition written with an entity all reach the page as `#cite-1`. The page then shows the chip of
real citation 1 beside the claim. The cited lines are real, but the claim looks checked when it is not. Text
planted in an indexed repository could ask the model to write exactly this.

A security survey of the merged code found it, and a render of each spelling in the answer component confirmed
it. m2-answers' design says of the literal case: "so the model cannot forge a reference". This change makes that
true for the other spellings.

## What Changes

- **The page shows a chip only for the form the server writes.** A link becomes a chip when its Markdown source
  is exactly `[n](#cite-n)` and `n` names one of the answer's citations. Any other link whose destination reaches
  `#cite-n` stays plain text.
- **The server breaks every spelling.** After its literal checks, `render()` looks at each place a link
  destination can start. If what follows decodes to a `#cite-` anchor, it escapes the bracket, so the text is no
  longer a link. It decodes as Markdown does (backslash escapes, character references) and then as a browser does
  (tabs and line breaks dropped, leading spaces skipped, percent-escapes).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `answering` gains one requirement, "A link to a reference is neutralised however it is spelled". "Citations
  name a source handle and lines" stays as it is.
- `web-ui`: "Citation chips open the cited lines" says which links become chips.

## Out of Scope

- Other text a model can write into a cited answer: prose, commands, plain-text URLs. The security survey lists
  them, and they belong to a later change.
- A token in each reference that the model cannot know. It would change the event contract.
- Raw HTML in an answer. The page never renders it.

## Assumptions Taken as Defaults

- The server writes each reference as `[n](#cite-n)` and nothing else, as the event contract says.
- The page gets the answer's Markdown unchanged, so the offsets its parser reports index into that text. If they
  ever did not, a reference would show as plain text, never as a wrong chip.
- A client other than this page decodes a link's destination as CommonMark and the URL standard say.

## Impact

- Code: `web/src/components/Answer.tsx`, `api/src/repolens/answering/citations.py`, and their tests.
- Dependencies: none new. The server uses `html.unescape` and `urllib.parse.unquote` from the standard library.
- API spend: none. The recordings replay unchanged, since no request to the model changes. CI minutes: no new
  job.
- The event contract is unchanged.
