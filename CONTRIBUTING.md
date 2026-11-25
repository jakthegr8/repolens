# Contributing

## Workflow

1. **Spec first.** Each piece of work starts as an OpenSpec change: a proposal, spec deltas with scenarios, a
   design, and tasks. Each task names the test that proves it.
2. **Test first.** Commit the failing test, then the code that makes it pass.
3. **One pull request per task group.** Run `make check` before pushing, and fill in the PR template.
4. **Merge on green.** A pull request merges by rebase, and only when every CI job is green. Each milestone
   ends with the maintainer's review of the merged work, then `openspec archive`.

## Review standard for AI-written code

Code written with an AI assistant meets the same bar as any other code, plus the checks below. A change is
approved only when every item is true.

1. **The test came first.** It fails without the change and passes with it. The failing-test commit is in the
   history.
2. **Every new dependency** has a one-line reason in the PR, and is the smallest one that does the job.
3. **Failures are visible.** There is no broad `except` or `catch` that hides an error. Errors are handled where
   something can be done about them; otherwise they propagate. A deliberate catch-all says why in a comment.
4. **Nothing is left over.** No dead code, commented-out code, TODO markers or debug prints.
5. **Claims match evidence.** Docs, comments and PR descriptions claim only what the code and the committed
   eval results show.
6. **Untrusted input is checked at the boundary.** This covers indexed repository content, URLs, paths and
   model output.
7. **Prompt changes are measured.** A changed prompt gets a new prompt version, and the evals are re-run with
   the results committed.
8. **The author can explain every line.** A line nobody can explain is removed.

The read-only `reviewer` agent (`.claude/agents/reviewer.md`) runs this list against the diff before a PR
opens. Its findings, and what it could not verify, go in the PR description.
