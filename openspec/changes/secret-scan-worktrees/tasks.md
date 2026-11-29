# Tasks: secret-scan-worktrees

One group, one pull request.

## 1. The secret scan from a worktree (PR `fix/secret-scan-worktrees`)

- [ ] 1.1 Move the scan's docker command, unchanged, from the `secrets` target into `scripts/secret-scan.sh`, and
  run the self-test's case through that script (design decision 3). verify: `make secrets-selftest` passes, and
  `make secrets` in a worktree still reports "0 commits scanned" and exits 0, as before.
- [ ] 1.2 Write the failing cases first: the planted credential from a worktree, and a repository with no commits
  (design decision 4). verify: `make secrets-selftest` fails on both, and the Notes quote the failures.
- [ ] 1.3 Mount the common git directory read-only at its own path, and fail unless gitleaks reports at least one
  commit scanned (design decisions 1 and 2). verify: `make secrets-selftest` passes, and `make secrets` in a
  worktree reports a non-zero number of commits scanned.
- [ ] 1.4 Say what the two targets check, in `make help` and in the commands table of AGENTS.md. verify: `make
  check` passes in a worktree, and its output reports a non-zero number of commits scanned.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows
  `secret-scan-worktrees`, and `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, after `make check` passed in a worktree having scanned no
  history. In this worktree, `make secrets` printed "fatal: not a git repository: <main
  checkout>/.git/worktrees/<name>", then "0 commits scanned." and "no leaks found", and exited 0. Earlier the same
  day, the same image with the main checkout's `.git` also mounted read-only at its own path scanned 583 commits.
  No model is called.
