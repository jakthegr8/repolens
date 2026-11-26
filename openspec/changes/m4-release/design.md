# Design: m4-release

## Context

M0 to M3 built and measured RepoLens. The README has grown one bullet per change, and its numbers are typed from
the results files by hand. M3's answer evals found that the refusal measure counts wording: answers that say a
feature is absent, without the exact not-found sentence, are scored as answered.

## Goals / Non-Goals

Goals: a README that a newcomer can follow from first command to architecture to evidence; numbers that cannot
drift from the results; a runbook; and the M3 weakness fixed and measured again.

Non-goals: new features, writing the maintainer's judgment, and a live cloud deployment.

## Decisions

### 1. The not-found wording

The answer prompt's rule becomes: if the code does not do what the question asks about, or the sources and tools
do not show the answer, open the reply with exactly "Not found in this codebase.", then give any evidence of the
absence, cited. That matches the outcome rule, which already keeps the citations of an answer that opens with the
sentence (M2, design decision 6).

The change alters every recorded request, so `make record-answers` records the 9 runs again. `make eval-answers`
then runs once more, and ADR-0006 gets the new refusal numbers beside the old ones.

- Rejected: recognising absence in other words, such as "It doesn't", in code. That is fragile, and it would
  turn some real answers into refusals.
- Rejected: letting the judge set the outcome. That adds a model call to every answer.

### 2. The README's numbers are generated

`python -m repolens.evals report` writes two README sections, the retrieval table and the answer table, between
`<!-- results:retrieval -->` and `<!-- results:answers -->`, each closed by `<!-- /results -->`. They are the
same tables as `retrieval.md` and `answers.md`, without those files' headings.

With `--check`, as in CI, the report fails when a README section differs from what the results produce, or when
a marker is missing or appears twice. Prose elsewhere in the README gives no metric. It points at
these sections instead.

- Rejected: quoting numbers in prose, as M3 did. They can drift from the results with nothing to catch it.

### 3. Links resolve

A test reads every tracked Markdown file. For each relative link, `[text](path)` or `[text](path#anchor)`, it
checks that the path exists from the file's folder. External links and in-page anchors are not checked, so the
test needs no network.

- Rejected: a link-checking tool. It would be a new dependency for one loop.

### 4. The runbook

`RUNBOOK.md` is a table with three columns: Symptom (what the user sees), Where to look (the log line, endpoint or
command), and Fix. It has a row for each `error` event code (`upstream`, `auth`, `spend_limit`, `internal`). It
has a row for each HTTP status the API returns (400, 404, 409, 422, 429, 503), and for those the web routes add
(403, 415, 502). It also covers the failures that are not statuses: a Voyage 429, an ingest that stays
`indexing`, a stale results check, and the smoke.

Two rollbacks follow the table: a bad deploy, back to the previous image tag, and a bad index, ingest the
previous source again.

A test lists the codes and statuses from the code and checks that the runbook names each one, so a new error
code cannot land unexplained. It takes the codes from `FailureKind` and every literal `"code"` in the API. It
takes the statuses from every `HTTPException` and `status_code` in the API, from FastAPI's 422 for a request that
fails validation, and from every `status` in the web routes.

- Rejected: a runbook written once and left to drift.

### 5. The README's shape and skeletons

The README follows the order in the proposal. The judgment sections hold bullets that start `[ARUN: …]`. Each
gives the facts and links the maintainer needs, such as the ADR, the eval row or the measured weak spot. The
wording is left to them.

The architecture diagram is Mermaid. Solid lines mean built, and dashed lines mean the production plan, which is
App Service or Container Apps, Azure Database for PostgreSQL, and Key Vault. Beside it, a Layer / Choice / Why
table gives one line for each layer, with a link to its ADR.

- Rejected: an image file for the diagram. It cannot be diffed and goes stale.
- Rejected: writing the judgment sections myself. They are the maintainer's to own and defend.

### 6. The clean-clone run

The repository is cloned fresh into a temporary folder, with no `.env.local` and no `.tools`. Its images are
built with `--no-cache`. A fresh agent with no other context follows only the README:
1. the keyless quickstart;
2. then one keyed question.

Agents never read or copy key files, so for the keyed question a compose override points the clean clone's `api`
service at the maintainer's existing key file. That is the one step not taken from the README, and the Notes say
so. The agent reports every step that fails or confuses. Each finding is fixed, and the Notes record the run.

- Rejected: claiming a clean machine. Docker's base images and the host's tools are already present, and the
  Notes say so.

### 7. The cold read

A fresh agent that has not seen the work reads the clean clone: the README, the docs, the code and the results.
It lists every claim that nothing committed backs, and every step it could not follow. Each one is fixed or
removed, and the Notes record what changed.

## Delivery

Four groups, each one pull request:
1. the not-found wording, recorded and measured again;
2. the generated README sections and the link check;
3. the README rewrite, the diagram, and `RUNBOOK.md` with its check;
4. the clean-clone run and the cold read, with their fixes.

Groups 1 and 2 can run side by side. Group 3 needs group 2's markers, and group 4 needs the rest.

## Risks / Trade-offs

- [The prompt change could hurt answers to answerable questions] → The answer evals run again on all 30 cases,
  and ADR-0006 compares the two runs.
- [The skeletons look unfinished] → They are, by design. The maintainer writes them before the repository goes
  public, and the status line says so until then.
- [The cold read is one agent's reading] → It looks for unbacked claims and failures, which are checkable, rather
  than giving an impression.
