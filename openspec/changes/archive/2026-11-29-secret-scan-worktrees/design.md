# Design: secret-scan-worktrees

## Context

`make secrets` runs `docker run --rm -v "$(CURDIR):/repo" <gitleaks image> git /repo`. In a clone, `/repo/.git` is
the git directory, and the scan reads the whole history. In a worktree, `/repo/.git` is a file holding
`gitdir: <main checkout>/.git/worktrees/<name>`, an absolute path. That directory's `commondir` file points two
levels up, at `<main checkout>/.git`, where the objects and refs live. Neither path is inside the container.

gitleaks 8.30.1 treats git's failure as a log line, not an error: it logs "fatal: not a git repository" at ERR,
then "0 commits scanned." and "no leaks found", and exits 0. So the exit status cannot tell a clean history from
no history.

The image runs as root, its git is 2.49.1, and its global git configuration sets `safe.directory=*`, so git's
ownership check does not object to another mount. Git writes the real path of the git directory into a worktree's
`.git` file, with symlinks resolved, and `git rev-parse --path-format=absolute --git-common-dir` prints the same
real path. On macOS, for example, both say `/private/var/folders/…` for a repository made under `/var/folders/…`.

## Goals / Non-Goals

Goals: the scan reads the full history from a clone and from a worktree; it fails when it reads no commits; and
the self-test proves both with the command that `make secrets` runs.

Non-goals: worktrees linked by relative paths, partial reads, shallow clones, and a new gitleaks version.

## Decisions

### 1. Mount the common git directory at its own path

The scan mounts `git rev-parse --path-format=absolute --git-common-dir`, read-only, at the same path inside the
container, besides the checkout at `/repo`. In a worktree, that makes the `.git` file's link and the `commondir`
link resolve, with no change to either. In a clone, the common directory is the checkout's own `.git`, which
`/repo` already holds, so the second mount reads the same files. One command serves both.

- Rejected: mounting the main checkout's parent folder, or the home folder. The container would see far more
  than the history it scans.
- Rejected: detecting a worktree and mounting only then. Two paths, and only the clone path runs in CI.
- Rejected: running the checksum-pinned gitleaks from `.tools/bin` on the host, which reads worktrees natively.
  The scan would then use the host's git, which differs between machines, and CI's `secrets` job would need
  `make tools` first.
- Rejected: copying the history into a temporary clone and scanning that. It copies every object on every run.

### 2. Fail unless gitleaks reports at least one commit scanned

The scan keeps gitleaks's output, prints it, and passes a non-zero exit through as it is. After a zero exit, it
requires a line matching `N commits scanned` with N of at least 1, and otherwise fails, saying that it scanned
no commits. It looks for a positive count rather than for "0 commits scanned": if a later release words the line
differently, the scan fails instead of passing. gitleaks prints the count as plain digits, without thousands
separators: "1001 commits scanned." for a repository of 1,001 commits.

- Rejected: failing on "0 commits scanned" only. A reworded line would pass a scan that read nothing.
- Rejected: failing on any ERR line as well. Nothing here has shown a partial read, and the self-test has no case
  that would prove such a check. The proposal names it as out of scope.
- Rejected: checking `git rev-list --count --all` on the host against gitleaks's count. gitleaks counts the
  commits it read diffs from, which need not equal git's count, so the two would differ on correct runs.

### 3. The scan lives in `scripts/secret-scan.sh`, and the self-test runs it

The self-test used its own copy of the docker command, so it could not see that the command in `make secrets`
missed the history in a worktree. The command moves into `scripts/secret-scan.sh`, which takes the checkout to
scan and reads the image from `GITLEAKS_IMAGE`, as the self-test does. `make secrets` runs it on the checkout, and
the self-test runs it on throwaway repositories.

- Rejected: keeping the command in the Makefile and having the self-test run `make -C <repository> -f <Makefile>
  secrets`. The count check would then be shell in a recipe, run by `/bin/sh`, which is dash in CI.
- Rejected: adding the mount to both copies. Two copies drift apart, which is how this bug got past the
  self-test.

### 4. The self-test's cases

`scripts/check-secret-scan.sh` makes one throwaway repository with the planted token, a worktree of it, and a
second repository with no commits. It expects the scan to fail on each:
- **the repository:** reporting the one leak, as before;
- **the worktree:** reporting the one leak. The old command scans 0 commits here and passes;
- **the empty repository:** saying it scanned no commits. gitleaks scans 0 commits from it and exits 0, as it did
  in the worktree, so this case stands in for any checkout the container cannot read.

It checks every case and reports each failure, then exits non-zero if any failed, so one run shows every broken
case.

- Rejected: provoking the no-commits case with the bug itself, a worktree whose git directory is not mounted.
  The script always mounts it, and a switch to skip the mount would exist only for its test.
- Rejected: a folder that is not a repository. `git rev-parse` fails on it before gitleaks runs, so it would
  test git rather than the count check.
