# Tasks: chunk-languages

One group, one pull request.

## 1. Six more languages along their syntax (PR `feat/more-grammars`)

- [ ] 1.1 Write the failing tests first, with a sample program per language under `api/tests/ingest/samples/`:
  - in `api/tests/ingest/test_chunker.py`: `test_definitions_are_named_in_each_language` and
    `test_unparsable_go_falls_back`;
  - in `api/tests/ingest/test_chunk_invariant.py`: `test_chunks_cover_the_language_samples_exactly`.

  verify: they fail before 1.2.
- [ ] 1.2 Add the six grammars and their node types to the chunker, and bump the chunker version to 3. verify:
  `make api-lint api-types`, and the ingest tests pass.
- [ ] 1.3 Add a dated note to ADR-0002, and name the six languages in the README's line on chunks. verify: `make
  check`.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunk-languages`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request for more languages. They chose Go, Java, Rust, C#, Ruby and PHP,
  and approved downloading the six grammars from PyPI. No model is called.
