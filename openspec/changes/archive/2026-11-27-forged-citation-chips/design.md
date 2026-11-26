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

The check fails safe. With no position, or a span that does not match, the page shows text. The parser's types
allow a link with no node, no position or no offset. One test stands in for the parser and hands the renderer
each of those, and each stays text (`web/src/components/Answer.position.test.tsx`).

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

Found while building (2026-11-27), in the review of the first fix:
- The first version read a destination up to the next white space, and a substitution does not look again
  inside what it has read. Of two forged links with nothing between them, only the first was broken, and a link
  inside another's destination was missed. Each `](` and `]:` is now judged by its own destination.
- A destination is now read to where CommonMark ends one: in angle brackets at the closing `>`, otherwise at a
  space, a control character, or a `)` that closes no `(` inside it. So an ordinary link is no longer broken
  because an encoded mention follows it. Where the reading differs from a parser's, it reads further, which
  can only break one more link.
- CR and CRLF now count as the line ending before a destination, as Markdown takes them. The first version
  accepted only LF.
- A destination is read for at most 512 characters, a design parameter. One that runs past that is escaped
  unread. That bounds the work a hostile answer can cause to 512 characters for each opener.

Found while building (2026-11-27), in the second review and in a check against the page's parser:
- Inside a block quote, the next line's `>` markers sit between the line ending and the destination, and
  Markdown strips them. The pass read the marker as the destination. The gap before a destination now takes
  those markers too.
- A browser drops tabs and line breaks from a destination before it decodes percent-escapes, so `%6`, a tab
  written as a character reference, then `3` is a `c`. The pass decoded in the other order and missed it.
- The page's parser was made the judge once, by hand: 6,000 forged links, generated in paragraphs, block quotes,
  lists and headings, went through the server's pass and then through that parser. 3,133 of them were links to
  a reference before the pass, and none after. The scripts are not committed. What is committed is a page test
  that the parser reads the server's escaped forms as text.

## Risks / Trade-offs

- [An answer that quotes such a link inside a code block gets the backslash too] → Only a link that decodes to a
  reference is touched, which no indexed code is likely to hold. The quoted-code check runs before `render()`.
- [The page's check leans on the parser's offsets] → A test renders references after wide characters, tabs and
  CRLF line endings. A wrong offset shows text, not a chip.
- [A browser decodes in a way the server's check does not model] → The page's own check does not decode at all.
