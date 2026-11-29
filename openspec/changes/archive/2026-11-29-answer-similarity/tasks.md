# Tasks: answer-similarity

One group, one pull request.

## 1. Similarity from search to the drawer (PR `feat/answer-similarity`)

- [x] 1.1 Write the failing tests first:
  - in `api/tests/retrieval/test_similarity.py`: `test_hybrid_hits_carry_their_dense_similarity`,
    `test_a_hit_only_full_text_found_carries_its_similarity` and `test_full_text_mode_carries_no_similarity`;
  - in `api/tests/answering/test_ledger.py`: the `retrieved` key set in `test_one_row_per_answer`, and
    `test_retrieved_keeps_the_similarity` and `test_retrieved_keeps_a_missing_similarity_as_null`;
  - in `web/src/components/WhyThisAnswer.test.tsx`: the table's columns in "shows the ledger row", and "shows how
    close each chunk is to the question", "keeps close dots apart" and "says when a chunk's similarity was not
    recorded".

  verify: they fail before 1.2 and 1.3.
- [x] 1.2 Keep the similarity: each `Hit` carries it in dense and hybrid modes, and `_retrieved` writes it to the
  ledger. verify: `make api-lint api-types`, and the new API tests pass.
- [x] 1.3 Show it: the "Similarity" column and the scale below the chunks table. verify: `make web-lint
  web-types web-test`, with the coverage floors met.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `answer-similarity`, and
  `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, as the honest version of a map of the embedding space: the
  number the search already computes, kept and shown on a straight scale. No model is called for this change.
- 2026-11-29, built. At the test commit every new test failed: the three in `test_similarity.py` and the two
  `_retrieved` tests on a missing `similarity` key, and four drawer tests on the missing column and scale. The
  query in `test_similarity.py` was chosen by a one-off run, not committed, which showed that with a dense list
  one chunk deep it returns one hit that only full-text search found.
- 2026-11-29, two test changes came with the code. The drawer tests read a dot's place as a number, since the
  browser writes "80.00%" back as "80%". "marks what a row leaves out" gained the new column's cell, "not
  recorded", which its row has no value for.
- 2026-11-29, checked without gitleaks and the models: the API lint and strict types, the three new search
  tests and the two `_retrieved` tests against the test database, `test_fusion.py`, and `make web-lint
  web-types web-test` with the coverage floors met. `test_similarity.py` indexes with a scanner that finds
  nothing, so it runs here. The other database tests ingest with gitleaks, and `test_search.py` and the ledger's
  `test_one_row_per_answer` need it, so CI is their first run with this change.
- 2026-11-29, review by the reviewer agent: no blockers, one should-fix and notes. Fixed: the full-text-only test
  rested on its query giving two different top chunks, which nothing in the test showed. It now asserts that
  premise, two hits, one from each list, and its comment names them. The design no longer gives a vector's
  length, which is the test model's. The rest needed no change. `npx next build` in `web/`, which `make check`
  does not run, passed.
- 2026-11-29, seen once in a browser, against a stand-in for the API that is not committed. A ledger row with six
  similarities between 0.42 and 0.81 showed each in the table and on the scale, with the three that sat within
  0.07 of each other stacked on three rows, in the dark theme and the light one.
