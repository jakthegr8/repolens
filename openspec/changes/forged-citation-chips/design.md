# Design: forged-citation-chips

## Context

`render()` turns each valid citation into `[n](#cite-n)`. Before that it neutralises what the model wrote
itself: two patterns remove links and definitions whose destination starts with the literal `#cite-`, and a
replace breaks every other literal `#cite-`. The page turns any link whose decoded destination is `#cite-n` into
a chip. Between the two sits Markdown's decoding of a destination, which the server's checks do not model.

## Goals / Non-Goals

**Goals:**
- A chip appears only where the server put a reference.
- A client that renders the answer's Markdown some other way gets no forged anchor either.

**Non-Goals:**
- Policing the rest of what a model writes into an answer.

## Decisions

### 1. The page reads the link's source, not its destination

The answer component takes each link's position from the Markdown parser, cuts that span out of the answer's
text, and shows a chip only when the span is exactly `[n](#cite-n)` with `n` among the answer's citations. The
server breaks every literal `#cite-` in the model's own text before it writes its references, so that exact
form can only be the server's. A link that decodes to `#cite-n` some other way shows its text.

The check fails safe. With no position, or a span that does not match, the page shows text.

- Rejected: decoding the destination in the page and comparing. The destination arrives decoded, which is the
  problem; the source is what tells the two apart.
- Rejected: trusting the server's check alone. The page is the last place that can refuse a chip.
- Rejected: a random token in each reference. It closes the hole by construction, but changes the event
  contract and every test that names a reference.

### 2. The server breaks a link where its destination starts

A link destination can only start after `](`, in an inline link or an image, or after a definition's `]:`. After
its literal checks, `render()` visits each such place and decodes the text that follows:
1. as Markdown does: backslash escapes of punctuation, then character references;
2. as a browser does with the result: tabs and line breaks dropped, leading spaces and control characters
   skipped, percent-escapes decoded.

If the decoded text starts with `#cite-`, a backslash goes before the `(` or the `:`. The text is then no longer
a link, whatever the shape of its label. The literal checks stay as they are, so a literal forged link still
becomes its plain link text.

Decoding more than a given client does is safe: at worst a link that would not have reached a reference is
broken too.

- Rejected: widening the two patterns to accept encoded destinations. They also match on the label's shape, and
  a label with a line break slips past them; only the literal replace caught those.
- Rejected: a Markdown parser on the server. A new dependency, to find one kind of link.
- Rejected: removing every link the model writes. Answers may link nowhere today, but breaking them all would
  change answers that quote Markdown.

## Risks / Trade-offs

- [An answer that quotes such a link inside a code block gets the backslash too] → Only a link that decodes to a
  reference is touched, which no indexed code is likely to hold. The quoted-code check runs before `render()`.
- [The page's check leans on the parser's offsets] → A test renders references after wide characters, tabs and
  CRLF line endings. A wrong offset shows text, not a chip.
- [A browser decodes in a way the server's check does not model] → The page's own check does not decode at all.
