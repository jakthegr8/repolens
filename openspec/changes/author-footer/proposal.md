# Proposal: author-footer

## Why

The maintainer asked for his details on the site: who built it, how to reach him, and the rights. Today the page
names no author, and the README says the demo's password "is shared on request" without saying how to ask. The
maintainer's own site, akj.is-a.dev, already carries his profile and his contact details.

## What Changes

- **A footer on the home page:** "Built by Arun Kumar Jayakodi", linking to akj.is-a.dev, then links to Contact
  (akj.is-a.dev's contact section), GitHub, the source repository and the MIT licence, and "© 2026 Arun Kumar
  Jayakodi". It is static: rendered on the server, with no script of its own.
- **An Author section in the README,** with the same links, and the way to ask for the demo's password.

## Capabilities

### Modified Capabilities

- `web-ui`: the home page names its author and links to contact, source and licence.

## Out of Scope

- A mail address on the page or in the repository. The maintainer's site carries it, so the footer links there
  instead, and nothing here can be scraped for one.
- A contact form, which would need a mail service.
- An About page, a privacy notice and link previews for sharing. The maintainer chose the footer and the README
  section.
- The maintainer's site itself: adding RepoLens there is a change in that site's own repository.

## Assumptions

- The name is shown as "Arun Kumar Jayakodi", as in `LICENSE`.
- The year in the copyright line is 2026, as in `LICENSE`, and is written out rather than computed.
- The links open in a new tab, so a visitor keeps the demo open.

## Impact

- API spend: none. New dependencies: none. CI minutes: one more web test, a fraction of a second.
- Every deployment shows the same author: the author is part of the project, unlike the example source, which is a
  setting of each deployment.
