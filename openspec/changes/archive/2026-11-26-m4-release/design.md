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

The change alters every recorded request, so `make record-answers` records the 9 runs again. If the new recording
of the `unanswerable` run does not end `not_found`, it is not recorded again in the hope of another answer. The
Notes record it, and the next step goes to the maintainer.

`make eval-answers` then runs once more. Its bar is set here, before the run, as a parameter and not a finding:
- agent mode gives the not-found outcome on more than M3's 3 of the 6 unanswerable cases;
- both modes still answer all 24 answerable cases, as they did in M3.

If the run misses the bar, the numbers go in as measured, and ADR-0006 says the change did not work. A second
attempt waits for the maintainer's call, since it costs another run. Either way, ADR-0006 puts the new numbers
beside M3's. M3's stay readable in the commit that recorded them, and the ADR links that commit.

- Rejected: recognising absence in other words, such as "It doesn't", in code. That is fragile, and it would
  turn some real answers into refusals.
- Rejected: letting the judge set the outcome. That adds a model call to every answer.

### 2. The README's numbers are generated

`python -m repolens.evals report` writes two README sections, between `<!-- results:retrieval -->` and
`<!-- results:answers -->`, each closed by `<!-- /results -->`. Each holds its results file as the report renders
it, without the title line, and with each heading two levels lower. So the retrieval file's `##` heading for each
repository becomes `####`, under the README's own `###` headings. The line that says the text is generated stays.

With `--check`, as in CI, the report fails when a README section differs from what its results produce. With or
without `--check`, it fails and writes nothing when a section's opening marker is missing or appears twice, or
when no closing marker follows it before the next section or the end of the file. Prose elsewhere in the README
gives no metric. It points at these sections instead.

- Rejected: quoting numbers in prose, as M3 did. They can drift from the results with nothing to catch it.

### 3. Links resolve

A test reads every tracked Markdown file. For each relative link, `[text](path)` or `[text](path#anchor)`, it
checks that the path exists from the file's folder. External links and in-page anchors are not checked, so the
test needs no network.

- Rejected: a link-checking tool. It would be a new dependency for one loop.

Found while building (2026-11-26): a link inside code, fenced or inline, is not a link once rendered, so the
check skips it. This decision's own `[text](path)` is one. A target that resolves outside the repository,
such as `/etc/hosts` or a `..` path that climbs out, counts as broken, so no link passes on a file that only one
machine has.

### 4. The runbook

`RUNBOOK.md` is a table with three columns: Symptom (what the user sees), Where to look (the log line, endpoint or
command), and Fix. It has a row for each `error` event code and each error status, as collected below. It also
covers the failures that are not statuses: a Voyage 429, an ingest that stays `indexing`, a stale results check,
and the smoke.

Two rollbacks follow the table: a bad deploy, back to the previous image tag, and a bad index, ingest the
previous source again.

A test collects the codes and statuses from the source with plain regular expressions, and checks that the
runbook names each one, so a new code cannot land unexplained. In `api/src/repolens/`, it collects:
- codes: the arguments of `FailureKind`, and the value of every `"code": "<name>"` pair. Today these are
  `upstream`, `auth`, `spend_limit` and `internal`;
- statuses: the first argument of every `HTTPException(` call, across a line break, and every
  `status_code = <n>`, whether set on a response or passed as a keyword. Today these are 400, 404, 409, 429 and
  503.

In `web/src/app/api/`, it collects the statuses of every `refuse(<n>` call and every `status: <n>` literal. Today
these are 400, 403, 415 and 502.

The framework returns two statuses that the source never names, so the test adds them by name: 422, which FastAPI
returns for a request that fails validation, and 500, which Starlette returns for an unhandled error. Only
statuses of 400 and above count, so the 202 of `POST /repos` is left out. The 400 row also covers
`TrustedHostMiddleware`'s refusal of an unknown host, and the 404 row covers an unknown path. Starlette's 405, for
a method a route does not serve, is left out, since the web app sends none.

- Rejected: a runbook written once and left to drift.
- Rejected: a list typed into the test. It would drift as the runbook would.
- Rejected: parsing the source properly. That needs a TypeScript parser, a new dependency, for four patterns.

Found while building (2026-11-26): compose builds the images from the checkout and keeps no earlier one, so the
runbook's deploy rollback rebuilds the last good commit. A deploy that pushes images to a registry would redeploy the
previous tag, as planned above.

### 5. The README's shape and skeletons

The README follows the order in the proposal. The judgment sections hold bullets that start `[ARUN: …]`. Each
gives the facts and links the maintainer needs, such as the ADR, the eval row or the measured weak spot. The
wording is left to them.

These bullets are the one placeholder allowed on `main`, and only in `README.md`. CONTRIBUTING's rule against
TODO markers holds everywhere else. The README's status line names the sections still to be written. None may
remain when the repository goes public: `git grep -n '\[ARUN:' -- README.md` returning nothing is a step of the
hand-off.

The architecture diagram is Mermaid. Solid lines mean built, and dashed lines mean the production plan, which is
App Service or Container Apps, Azure Database for PostgreSQL, and Key Vault. Beside it, a Layer / Choice / Why
table gives one line for each layer, with a link to its ADR.

- Rejected: an image file for the diagram. It cannot be diffed and goes stale.
- Rejected: writing the judgment sections myself. They are the maintainer's to own and defend.

### 6. The clean-clone run

Once group 3 is merged, `main` is cloned fresh into a temporary folder, with no `.env.local` and no `.tools`. Its
images are built with `--no-cache`. A fresh agent with no other context follows only the README:
1. the keyless quickstart;
2. then one keyed question.

Agents never read or copy key files, so for the keyed question a compose override points the clean clone's `api`
service at the maintainer's existing key file. That is the one step not taken from the README, and the Notes say
so. The agent keeps a step log, giving each command it ran from the README and what happened, and reports every
step that fails or confuses. Each finding is fixed. The Notes give the commit cloned, the log in short, and each
finding with its fix.

- Rejected: claiming a clean machine. Docker's base images and the host's tools are already present, and the
  Notes say so.

Found while building (2026-11-26): the clean clone found that the API's first log line is not JSON. It comes
from ONNX Runtime 1.32, which runs the local model and starts Microsoft's usage-telemetry uploader by default,
against the README's "No key: nothing leaves this machine". Checked in the API image with no network: with a
writable home folder, the uploader created its state folder there, and with `ORT_DISABLE_TELEMETRY=1` it did not.
RepoLens now sets that variable when its package loads (the `local-stack` delta).

### 7. The cold read

A fresh agent that has not seen the work reads the clean clone: the README, the docs, the code and the results.
It lists every claim that nothing committed backs, and every step it could not follow. Each one is fixed or
removed, and the Notes record what changed.

## Delivery

Four groups, each one pull request:
1. the generated README sections and the link check;
2. the not-found wording, recorded and measured again;
3. the README rewrite, the diagram, and `RUNBOOK.md` with its check;
4. the clean-clone run and the cold read, with their fixes.

Group 2 can start beside group 1, but its eval run waits until group 1 merges, so that the report writes the new
numbers into the README as well as into `answers.md`. Group 3 needs group 1's markers, and group 4 needs the
rest.

## Risks / Trade-offs

- [The prompt change could hurt answers to answerable questions] → The answer evals run again on all 30 cases,
  and ADR-0006 compares the two runs.
- [The skeletons look unfinished] → They are, by design. The maintainer writes them before the repository goes
  public, and the status line says so until then.
- [The cold read is one agent's reading] → It looks for unbacked claims and failures, which are checkable, rather
  than giving an impression.
