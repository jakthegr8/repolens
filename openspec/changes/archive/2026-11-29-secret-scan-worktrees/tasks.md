# Tasks: secret-scan-worktrees

One group, one pull request.

## 1. The secret scan from a worktree (PR `fix/secret-scan-worktrees`)

- [x] 1.1 Move the scan's docker command, unchanged, from the `secrets` target into `scripts/secret-scan.sh`, and
  run the self-test's case through that script (design decision 3). verify: `make secrets-selftest` passes, and
  `make secrets` in a worktree still reports "0 commits scanned" and exits 0, as before.
- [x] 1.2 Write the failing cases first: the planted credential from a worktree, and a repository with no commits
  (design decision 4). verify: `make secrets-selftest` fails on both, and the Notes quote the failures.
- [x] 1.3 Mount the common git directory read-only at its own path, and fail unless gitleaks reports at least one
  commit scanned (design decisions 1 and 2). verify: `make secrets-selftest` passes, and `make secrets` in a
  worktree reports a non-zero number of commits scanned.
- [x] 1.4 Say what the two targets check, in `make help` and in the commands table of AGENTS.md. verify: `make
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
- 2026-11-29, task 1.1, checked on the maintainer's machine, a Mac whose Docker engine is OrbStack's (29.8.2). With
  the command moved unchanged, `make secrets-selftest` passed, and `make secrets` in this worktree still printed
  "0 commits scanned." and exited 0. Three runs of `/usr/bin/time -p make -s secrets-selftest`, with its one case,
  took 0.86 s to 1.13 s, at a load average of about 5.5.
- 2026-11-29, task 1.2, at `530ac6d`. `make secrets-selftest` passed its first case and failed the two new ones,
  where the scan exited 0:
  - "FAIL: the secret scan passed a worktree whose history contains a credential", after gitleaks's "fatal: not a
    git repository: <scratch>/repo/.git/worktrees/worktree", "0 commits scanned." and "no leaks found";
  - "FAIL: the secret scan passed a repository with no commits", after "0 commits scanned." and "no leaks found".
- 2026-11-29, task 1.3, at `e03a808`. `make secrets-selftest` passed all three cases, and `make secrets` in this
  worktree scanned 566 commits. Just before that commit, the script scanned 565 commits both from this worktree
  and from the main checkout, where `.git` is a folder, while `git rev-list --count --all` counted 571. That
  difference is why design decision 2 does not compare the two counts. Three more cases were checked by hand, and
  are not kept as tests:
  - a checkout made with `git init --separate-git-dir`, whose `.git` file also points outside it, scanned its one
    commit through the same mount;
  - a folder that is not a repository stopped at `git rev-parse`, with "fatal: not a git repository", exit 128;
  - a checkout whose path holds a colon stopped at docker, with "too many colons", exit 125. So it fails rather
    than passes.
- 2026-11-29, review by the reviewer agent: no blockers. Its three should-fix points were all on this file: tick
  the tasks; quote the failures and give the timings, which these Notes now do; and say what proves the third
  scenario. `make secrets` proves that scenario by itself, since the scan now fails when no commits are scanned.
  Three of its notes were left as they are:
  - `grep -q "leaks found: 1"` would also match "leaks found: 10", but the planted repository holds one token;
  - a path with a colon breaks the `-v` flag, as it did before, and the scan then fails, as the note on task 1.3
    says;
  - the scan's output now goes to stdout, where gitleaks wrote it to stderr.

  It also said a `--separate-git-dir` checkout is not covered. It is, as the note on task 1.3 says.
- 2026-11-29, task 1.4, at `dced0aa`. `make check` passed in this worktree, and its secret scan printed "568
  commits scanned." and "no leaks found". In the same run, 520 API tests passed and 2 were skipped, at 95.06%
  coverage, and 194 web tests passed. An earlier run had stopped at `web-lint` with "sh: eslint: command not
  found", because this worktree had no `web/node_modules`. `npm ci` in `web/` fixed that.
- 2026-11-29, the self-test's time, on the same machine at a load average of 17 to 19. The self-test at `5a7ac19`,
  with one case, and the one at `dced0aa`, with three, were run in turn, three times each, under
  `/usr/bin/time -p`. One case took 0.72 s to 3.19 s, and three cases took 2.34 s to 4.48 s. The machine was busy,
  so these figures give the order of the cost, a few seconds, rather than a measurement.
