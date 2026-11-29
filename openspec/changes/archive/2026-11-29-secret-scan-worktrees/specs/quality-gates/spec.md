# Spec Delta: quality-gates

## ADDED Requirements

### Requirement: The secret scan reads the history from a clone or a worktree

`make secrets` SHALL scan the full git history of the checkout it runs in, whether that checkout is a clone or a
git worktree. It SHALL fail when gitleaks fails, and when gitleaks does not report that it scanned at least one
commit.

#### Scenario: A credential in a worktree's history fails the scan (negative)

- **GIVEN** a worktree of a throwaway repository whose one commit contains a credential-shaped token, generated at
  test time and never stored in this repository
- **WHEN** the secret scan runs in the worktree
- **THEN** the scan exits non-zero and reports the one leak
- **AND** `scripts/check-secret-scan.sh` proves it

#### Scenario: A scan of no commits fails (negative)

- **GIVEN** a throwaway repository with no commits, from which gitleaks scans 0 commits and exits 0
- **WHEN** the secret scan runs on it
- **THEN** the scan exits non-zero and says that it scanned no commits
- **AND** `scripts/check-secret-scan.sh` proves it

#### Scenario: This repository's history is scanned

- **WHEN** `make secrets` runs in a clone or a worktree of this repository
- **THEN** gitleaks reports more than 0 commits scanned and no leaks, and the target passes
- **AND** `make secrets` proves it: in CI's `secrets` job from a clone, and in `make check` from a worktree
