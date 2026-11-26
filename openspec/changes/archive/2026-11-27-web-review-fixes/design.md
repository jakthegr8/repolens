# Design: web-review-fixes

## Context

m3-quality's group 5 shipped the "Why this answer" drawer and a contrast test over the installed palette. A
review of that code after it merged found five small faults. This change fixes them, and adds no feature.

## Goals / Non-Goals

**Goals:**
- A row that never arrives ends in an error the reader can act on.
- The contrast test's list and its scan cannot pass for the wrong reason.

**Non-Goals:**
- New content in the drawer, or a redesign of the contrast test.

## Decisions

### 1. The limit is an `AbortSignal.timeout()` on the request

The drawer passes `AbortSignal.timeout(10_000)` to its `fetch`. 10 s is a design parameter. The signal covers the
response and its body. Nothing else aborts that signal, so when the request ends in an error, or the body cannot
be read, the drawer looks at the signal:
- aborted: the limit passed, and the drawer says the record took too long to load;
- not aborted: it reports an unreachable server or an unreadable record, as before.

After a failed load the drawer holds no row, so opening it again starts a new request with a new limit.

- Rejected: telling a timeout by the error's name. The standard gives `TimeoutError`, but engines differ on the
  error an aborted fetch rejects with.
- Rejected: a timer and a hand-made `AbortController`. `AbortSignal.timeout()` does the same with no timer to clear.
- Rejected: no limit, and a Cancel button. The reader would still wait on a request that cannot finish.
- Rejected: a limit in the proxy route. The drawer would still wait on a proxy that stalls.

### 2. A pair's themes must agree

`check()` fails a pair whose text class has `dark:` while its background has none. The other way round stays
valid. A text class with no `dark:` twin on its element shows in both themes, so it has a pair on a `dark:`
background too.

- Rejected: checking this in the scan. The scan reads the components, and this fault is in the list.

### 3. The scan reads string literals with TypeScript's parser

`scan()` takes each file's string literals from `ts.createSourceFile`: plain strings, templates without holes,
and the pieces of a template with holes, joined as one element's classes. A comment and an element's text are not
string literals, so a quote in either cannot pair with the quote of a class string.

- Rejected: a stricter pattern for quotes. A pattern has to guess where a string starts, which a parser knows.
- Rejected: reading only `className` attributes. Class strings also sit in constants and in templates.
- Rejected: a parser added for this. `typescript` is already installed for the type check.

## Other fixes

- `aria-controls` is set only while the drawer is rendered, because the id it names exists only then.
- The contrast test's file filter turns `\` into `/` before it matches, in a function a test calls with both
  forms.

## Risks / Trade-offs

- [The limit cuts off a slow but healthy load] → A ledger row is one read by id. The drawer says what happened,
  and opening it again retries.
- [The contrast test now loads TypeScript's parser] → Only the test imports the module, so the app does not ship
  the parser.
- [A class name assembled from pieces stays invisible to the scan] → Unchanged, and the scan's comment says so.
