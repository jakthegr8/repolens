# Proposal: secret-scan-worktrees

## Why

`make secrets` runs gitleaks in docker with only the checkout mounted, at `/repo`. In a git worktree, `.git` is a
file that points at `<main checkout>/.git/worktrees/<name>`, outside that mount. Git in the container then stops
with "fatal: not a git repository", and gitleaks 8.30.1 logs it, reports "0 commits scanned" and "no leaks found",
and exits 0. So `make check` passes in a worktree having scanned no history, and the maintainer works in
worktrees by default. This was seen on 2026-11-29. CI runs in a clone, where `.git` is a directory inside the
mount, so the scan in CI reads the history.

The self-test did not notice, for two reasons. It scans a throwaway clone, and it runs its own copy of the
docker command, not the one `make secrets` runs.

## What Changes

- **The scan also mounts the repository's common git directory,** read-only, at its own path. So the scan reads
  the history from a clone and from a worktree.
- **The scan fails unless gitleaks reports at least one commit scanned,** as well as when gitleaks fails.
- **The scan moves into `scripts/secret-scan.sh`.** `make secrets` runs it, and the self-test runs the same script
  in place of its own copy of the command.
- **The self-test gains two cases:** the planted credential, found from a worktree, and a repository with no
  commits, which the scan must fail.
- **`make help` and AGENTS.md** say what the two targets now check.

## Capabilities

### Modified Capabilities

- `quality-gates`: the secret scan reads the history from a clone or a worktree, and fails when it scans no
  commits.

## Out of Scope

- **Worktrees linked by relative paths,** made with `git worktree add --relative-paths` or
  `worktree.useRelativePaths`. The container cannot follow such a link from `/repo`, so the scan reads no commits,
  and it now fails instead of passing.
- **A partial read.** If git fails partway through the history and gitleaks still reports some commits, the
  scan passes. The gate checks that history was read, not that all of it was.
- **Shallow clones.** The scan reads the commits a clone has. CI fetches the full history.
- **The gitleaks version and the CI workflow.** Both stay as they are: gitleaks 8.30.1, and a `secrets` job that
  runs `make secrets` and `make secrets-selftest`.

## Assumptions Taken as Defaults

- **The count comes from gitleaks's log line "N commits scanned."**, as 8.30.1 words it. If a later release words
  it differently, the scan fails rather than passes.
- **The common git directory is mounted read-only,** since the scan only reads it. The checkout stays mounted as
  it was.
- **The host's git is 2.31 or later,** for `git rev-parse --path-format=absolute`.

## Impact

- **Dependencies:** none.
- **CI minutes:** the self-test runs gitleaks three times instead of once, each time on a throwaway repository of
  at most one commit. The Notes give the time the self-test took before and after.
- **Spend:** none. Nothing here calls a model.
