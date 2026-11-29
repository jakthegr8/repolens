# Proposal: chunk-languages

## Why

Only Python, TypeScript and JavaScript are cut along their syntax trees. Every other source file is cut into line
windows, so its chunks start and end mid-definition, and their headers name no function, type or import. The
maintainer asked for more languages, and chose six: Go, Java, Rust, C#, Ruby and PHP.

## What Changes

- **Six grammars.** The official tree-sitter grammars for Go, Java, Rust, C#, Ruby and PHP, from PyPI, pinned by
  hash in `api/uv.lock`.
- **The same rules.** Functions, methods and types become chunks, named in their headers, each method with its
  parent: a class, struct, trait, impl, module or namespace. Leading comments and attributes stay with their
  definition. A file that does not parse falls back to line windows, as Python does.
- **Imports in headers.** Each file's imports are read from the same tree: Go and Java imports, Rust `use`, C#
  `using`, Ruby `require`, and PHP `use`.
- **Chunker version 3.** Chunks of these six languages change, so indexes built now record version 3.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingest` gains one requirement: "Go, Java, Rust, C#, Ruby and PHP are chunked along syntax". The Python and
  TS/JS requirement stays as it is.

## Out of Scope

- Other languages, and a generic rule for grammars with no table.
- Golden questions in the new languages. The retrieval evals' targets hold none of their files, so their results
  are unchanged.
- The README's own sections in the maintainer's voice.

## Impact

- Code: `api/src/repolens/ingest/chunker.py`, its tests, and six small sample programs under
  `api/tests/ingest/samples/`.
- Dependencies: `tree-sitter-go` 0.25.0, `tree-sitter-java` 0.23.5, `tree-sitter-rust` 0.24.2,
  `tree-sitter-c-sharp` 0.24.0, `tree-sitter-ruby` 0.23.1 and `tree-sitter-php` 0.25.2, each a grammar for one of the
  six languages, as prebuilt wheels of 48 to 470 KB.
- Docs: ADR-0002 gets a dated note, and the README's line on chunks names the six languages.
- API spend: none.
