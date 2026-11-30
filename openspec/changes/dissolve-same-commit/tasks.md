# Tasks: dissolve-same-commit

The failing test is committed before the code that makes it pass.

## 1. The dissolve's cleanup in the same commit (PR `fix/dissolve-same-commit`)

- [ ] 1.1 Write the failing test first: in `web/src/components/Dissolve.test.tsx`, "drops its particles in the same
  commit that brings its children back". verify: it fails, and the Notes quote the failure.
- [ ] 1.2 Make the dissolve's effect a layout effect (design decision 1). verify: `make check` passes, the
  IngestPanel tests pass 20 runs in a row, and in a browser, against a stand-in API, the report dissolves and a
  failed ingest brings it back whole, also mid-dissolve.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `dissolve-same-commit`, and
  `make spec` passes.

## Notes

- 2026-11-30, drafted after CI on `main` failed twice on "brings the report back whole when the ingest fails
  mid-dissolve", in runs 46356138665 and 46356970798: "expected 200 to be +0". PR #93 passed the same check with the
  same tree.
