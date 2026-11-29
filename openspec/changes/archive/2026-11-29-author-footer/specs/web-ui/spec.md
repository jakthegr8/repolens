## ADDED Requirements

### Requirement: The home page names its author and links to contact, source and licence

The home page SHALL end with a footer, outside `<main>`, that names the author, Arun Kumar Jayakodi, as a link to
https://akj.is-a.dev, and links to Contact (https://akj.is-a.dev/#contact), the author's GitHub
(https://github.com/jakthegr8), the source repository (https://github.com/jakthegr8/repolens) and its MIT licence,
followed by "© 2026 Arun Kumar Jayakodi". Each of these links SHALL open in a new tab with
`rel="noopener noreferrer"`. The page SHALL hold no mail address.

#### Scenario: The footer names the author, with contact, source and licence

- **WHEN** the home page is rendered
- **THEN** it ends with a footer after `<main>` that holds the five links, each opening in a new tab with
  `rel="noopener noreferrer"`, and the copyright line
- **AND** `web/src/app/page.test.tsx` ("names its author, with contact, source and licence links") proves it

#### Scenario: No mail address on the page (negative)

- **WHEN** the home page is rendered
- **THEN** its HTML holds no `mailto:` link and no mail address; the contact is the author's own site
- **AND** `web/src/app/page.test.tsx` ("names its author, with contact, source and licence links") proves it
