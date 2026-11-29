# Tasks: chunk-languages

One group, one pull request.

## 1. Six more languages along their syntax (PR `feat/more-grammars`)

- [x] 1.1 Write the failing tests first, with a sample program per language under `api/tests/ingest/samples/`:
  - in `api/tests/ingest/test_chunker.py`: `test_definitions_are_named_in_each_language` and
    `test_unparsable_go_falls_back`;
  - in `api/tests/ingest/test_chunk_invariant.py`: `test_chunks_cover_the_language_samples_exactly`.

  verify: they fail before 1.2.
- [x] 1.2 Add the six grammars and their node types to the chunker, and bump the chunker version to 3. verify:
  `make api-lint api-types`, and the ingest tests pass.
- [x] 1.3 Add a dated note to ADR-0002, and name the six languages in the README's line on chunks. verify: `make
  check`.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunk-languages`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request for more languages. They chose Go, Java, Rust, C#, Ruby and PHP,
  and approved downloading the six grammars from PyPI. No model is called.
- 2026-11-29, built. At the test commit all 19 new tests failed, since files in these languages were cut into
  line windows. Three of the test's expectations had miscounted characters at the budget of 60, and were
  corrected with the code: Rust's `Memory`, with its attribute, is 61 characters and PHP's `Describes` 63, so
  both split into their members; and C#'s doc comment with its signature, 62, falls in two parts that both
  carry the method's label. The six grammars' node types were read off the samples first, and the new names
  were then checked against the Python, TypeScript, TSX and JavaScript grammars: only `call`, `class` and
  `module` exist there. `class` and `module` are containers in Ruby files only, and a Python call is never a
  top-level node.
- 2026-11-29, review by the reviewer agent: no blockers, one should-fix and notes. Fixed: a PHP `use` group,
  `use function` and an alias are named as what they import, and a Ruby `require` of an interpolated string is
  left out, both in `test_imports_are_named_as_imported`, which failed before the fix. Recorded as non-goals:
  Rust's braces and aliases in import names, and grouped Go types, file-scoped C# namespaces and braced PHP
  namespaces as containers. The pull request gives each dependency's reason.
- 2026-11-29, `make check` passed on the final tree: 520 API tests passed and 2 skipped, at 95.06% coverage
  against a floor of 93%, and the web's 194 tests, which this change does not touch.
