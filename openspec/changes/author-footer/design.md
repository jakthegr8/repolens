# Design: author-footer

## Context

The home page (`web/src/app/page.tsx`) is a server component: a header, then `<main>` with the hero, the ingest
panel and the chat. The page's shell is prerendered when the image is built. The chat's own `<footer>`, the session
cost, sits inside `<main>`. The maintainer's site has sections with fixed anchors, among them `#contact`.

## Goals / Non-Goals

- Goal: a visitor can see who built RepoLens and reach him in one click.
- Goal: the page holds no mail address.
- Non-goal: an author that changes per deployment.

## Decisions

### 1. The footer links to the author's site for profile and contact

The footer's first link, the author's name, goes to akj.is-a.dev, and "Contact" goes to its `#contact` section.
The page then holds no mail address, and the contact details stay in one place, which the maintainer already keeps
up to date.

- Rejected: a `mailto:` link. Both the page and the repository are public, so the address would be scraped.
- Rejected: a contact form. It needs a mail service and a way to stop spam, for a one-person project.

### 2. A static server component after `<main>`

`SiteFooter` renders plain links and text on the server, with no state and no script. It sits after `<main>`, so it
is the page's `contentinfo` landmark; the chat's footer stays inside `<main>`.

- Rejected: a client component. Nothing in it changes after the page loads.
- Rejected: the root layout. The app has one page, and a test of that page then proves the footer.

### 3. External links open in a new tab, without access to the page that opened them

Each link carries `target="_blank"` and `rel="noopener noreferrer"`, so a visitor keeps the demo open, and the
opened page cannot reach back into it.

- Rejected: opening in the same tab. A visitor on the demo would lose the conversation.

### 4. The author is written in the code

The name, the two site links and the GitHub links are constants in the component, and the copyright year matches
`LICENSE`.

- Rejected: a deployment setting, as for the example source. The author does not change with the deployment, and
  the MIT licence already requires the copyright notice to stay.
