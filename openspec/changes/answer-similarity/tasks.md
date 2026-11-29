# Tasks: answer-similarity

One group, one pull request.

## 1. Similarity from search to the drawer (PR `feat/answer-similarity`)

- [ ] 1.1 Write the failing tests first:
  - in `api/tests/retrieval/test_similarity.py`: `test_hybrid_hits_carry_their_dense_similarity`,
    `test_a_hit_only_full_text_found_carries_its_similarity` and `test_full_text_mode_carries_no_similarity`;
  - in `api/tests/answering/test_ledger.py`: the `retrieved` key set in `test_one_row_per_answer`, and
    `test_retrieved_keeps_the_similarity` and `test_retrieved_keeps_a_missing_similarity_as_null`;
  - in `web/src/components/WhyThisAnswer.test.tsx`: the table's columns in "shows the ledger row", and "shows how
    close each chunk is to the question", "keeps close dots apart" and "says when a chunk's similarity was not
    recorded".

  verify: they fail before 1.2 and 1.3.
- [ ] 1.2 Keep the similarity: each `Hit` carries it in dense and hybrid modes, and `_retrieved` writes it to the
  ledger. verify: `make api-lint api-types`, and the new API tests pass.
- [ ] 1.3 Show it: the "Similarity" column and the scale below the chunks table. verify: `make web-lint
  web-types web-test`, with the coverage floors met.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `answer-similarity`, and
  `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, as the honest version of a map of the embedding space: the
  number the search already computes, kept and shown on a straight scale. No model is called for this change.
