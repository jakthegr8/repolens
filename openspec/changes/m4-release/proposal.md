# Proposal: m4-release

## Why

RepoLens works and is measured, but a newcomer cannot yet find their way through it quickly:
- the README lists what exists, but has no architecture view and no map from each concern to its evidence;
- the reasoning behind the choices is spread across ADRs and specs;
- there is no runbook;
- nobody has run the quickstart on a clean clone.

M3 also measured one weakness worth fixing before hand-over. Answers to unanswerable questions often say the
feature is absent without the sentence that marks them `not_found`. M4 makes the repository ready to hand over.

## What Changes

- **The not-found wording.**
  - The answer prompt asks for "Not found in this codebase." whenever the code does not do what the question
    asks, with any evidence of the absence after it.
  - The recordings are made again, and the answer evals run again, so the effect is measured against a bar set
    before the run.
  - ADR-0006 gets the new numbers.
- **README numbers generated, links checked:**
  - `python -m repolens.evals report` also writes the retrieval and answer tables into the README, between
    markers, and `--check` fails when either section is stale.
  - A test checks that every relative link in the repository's Markdown resolves.
- **The README, in this order:**
  1. What it is, with screenshots, and a short recording of an answer streaming if one can be made.
  2. The quickstart: the tools it needs and the ports it binds, keyless first, then with a key, what leaves the
     machine with each key, and `RUNBOOK.md` for when a step fails.
  3. Where to look: a table from each concern to the file, test or results that show it.
  4. Architecture: a diagram with solid lines for what is built and dashed lines for the production plan,
     beside a Layer / Choice / Why table.
  5. RAG decisions.
  6. Results: the generated tables.
  7. Guardrails and observability.
  8. Production on Azure, with an AWS paragraph.
  9. Key decisions, pointing at the ADRs.
  10. Standards followed and skipped.
  11. How AI tools were used.
  12. What comes next.

  Sections 5, 8, 9, 10, 11 and 12 are judgment. They ship as `[ARUN: …]` bullet skeletons, holding facts and
  pointers for the maintainer to rewrite in their own words.
- **`RUNBOOK.md`:** a Symptom / Where to look / Fix table for every failure RepoLens reports, with rollback steps
  for a bad deploy and a bad index. A test checks that it names every error code and HTTP status the API and the
  web routes return.
- **A clean-clone run:** a fresh agent follows only the README, on a fresh clone, with images built without
  cache. Every step that fails is fixed.
- **A cold read:** a fresh agent that has not seen the work reads the clean clone, and lists every claim that the
  code, tests or results do not back. Each one is fixed or removed.

## Capabilities

### New Capabilities

- `docs`: the report writes and checks the README's results sections, every relative link resolves, and the
  runbook covers every reported failure.

### Modified Capabilities

- `answering`: the prompt asks for the not-found sentence whenever the code does not do what is asked.
- `local-stack`: ONNX Runtime's usage telemetry stays off, found by the clean-clone run.

## Out of Scope

- **Writing the judgment sections.** They are the maintainer's, so they ship as skeletons.
- **A real clean machine.** None is available here. A fresh clone with images built without cache is the
  nearest, and the Notes say so.
- **A live deployment on Azure or AWS.** The README describes a plan.
- **Retrieval tuning,** the reranker and the MCP server, as before.
- **Recording a video.** That is the hand-off, M5, outside the repository.

## Assumptions Taken as Defaults

- **The marker format:** `<!-- results:retrieval -->` and `<!-- results:answers -->`, each closed by
  `<!-- /results -->`.
- **The link check** covers relative links in tracked Markdown files. External links are not fetched.
- **The cold read** runs once. One more round follows only if it finds a step that fails.

## Impact

- **API spend.** These are estimates from M3's measured costs, not measurements:
  - recording the 9 runs again, about $0.12;
  - one answer-eval run, about $1.10 (M3's cost $1.07);
  - a keyed question during the clean-clone run, about $0.02.

  That is about $1.25 in all. I stop and ask before any single run estimated above $2.
- **Dependencies:** none. Mermaid renders on GitHub without one.
- **CI:** no new job. The link check and the runbook check are tests in the `api` job, and `make eval-report`,
  in the `eval-smoke` job, checks the README sections.
