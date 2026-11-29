# Design: chunk-languages

## Context

The chunker is table-driven. A file's extension picks its grammar. Node types say which definitions hold
members (classes), which are functions, and which wrap another (decorators, `export`). A container that is too
big is chunked member by member with itself as the parent, and small neighbours merge. Imports are read from the
file's top-level statements. Comments that precede a node go with it, because `_members` leaves them out.

## Goals / Non-Goals

**Goals:**
- Give the six languages the chunks Python gets: whole definitions, named, with their parents and imports.
- Change nothing for Python, TypeScript, JavaScript, Markdown or plain text.

**Non-Goals:**
- Fields, properties and constants as named definitions.
- Per-language tuning of the budget.
- Import names exactly as written: a Rust `use a::{b, c}` keeps its braces, and a Rust or C# alias stays in
  its name.
- Grouped Go type declarations, file-scoped C# namespaces and braced PHP namespaces as containers: their
  members are chunked as plain code.

## Decisions

### 1. The official grammars, one package each

Each language uses its grammar from the tree-sitter organisation on PyPI, as Python, TypeScript and JavaScript
already do. Each is a prebuilt wheel of under 0.5 MB.

- Rejected: tree-sitter-language-pack. ADR-0002 rejected it on 2026-11-26: it downloads grammars at run time.
- Rejected: community grammars for these six. The official ones exist and are maintained.

### 2. The existing tables, extended

New node types join the existing tables, with three additions: a table of name fields for definitions whose
name is not in `name` (a Rust `impl` is named by its `type`), a set of node types that are always methods (Go's
methods are top-level), and the comment and attribute types that go with the next definition (Rust's
`line_comment`, `block_comment` and `attribute_item`, and Java's comments).

- Rejected: a module per language. The rules are the same; only the node names differ.

### 3. A Go method is named by its receiver

`func (o *Order) Total()` is named `Order.Total`, from the receiver's type, since Go methods sit at the top level
with no enclosing type to be their parent.

- Rejected: the bare name `Total`. Its header would not say which type it belongs to.

### 4. New kinds

Chunks of the new definitions take the kinds `struct`, `trait`, `impl`, `module` and `namespace`, beside the
existing ones. The column is free text, so no migration is needed.

### 5. Chunker version 3

The version is bumped, because chunk boundaries and headers change for files in these languages.

- Rejected: keeping version 2. An index built before this change chunks these files as windows, and would claim
  the same version.

## Risks / Trade-offs

- [Grammar versions differ in node names] → The samples pin what each grammar produces, so a grammar update that
  renames a node fails a test instead of silently dropping names.
- [No retrieval measurement] → The evals' targets have no files in these languages. The tests check the chunks'
  shape; whether syntax chunks retrieve better than line windows for these languages is not measured.
