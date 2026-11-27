# Tasks: demo-deploy

Group 1 lands as one pull request. Group 2 is the deploy itself. Its notes land with the archive.

## 1. The overlay and the guard (PR `feat/demo-deploy`)

- [x] 1.1 Write the failing tests first:
  - `web/src/app/api/guard.test.ts` ("serves the host names listed in WEB_ALLOWED_HOSTS");
  - `scripts/demo-smoke.sh`, run by `make demo-smoke`.

  verify: `make web-test` fails on the guard test, `make demo-smoke` fails without `compose.demo.yml`, and the
  Notes quote both failures.
- [x] 1.2 Read `WEB_ALLOWED_HOSTS` in `web/src/app/api/guard.ts` (design decision 3). verify: `make web-lint
  web-types web-test` passes, with the coverage floors.
- [x] 1.3 Add `compose.demo.yml`, `deploy/Caddyfile` and `deploy/cloud-init.yaml`. Make Git ignore
  `deploy/demo.conf`, and run `make demo-smoke` in CI's compose-smoke job (design decisions 4, 5, 7 and 9).
  verify: `make demo-smoke` passes.
- [x] 1.4 Add "Deploying the demo" to RUNBOOK.md and extend its 403 row. Point the README's "Production on Azure"
  section at it, and name `make demo-smoke` where the docs list the smoke. verify: `make api-test` passes,
  including the runbook and link checks.

## 2. The live demo (no pull request)

- [x] 2.1 Create the VM and deploy, once the maintainer has a subscription and has approved the cost. verify: the
  RUNBOOK's checks pass against the live host, and the Notes record them.
- [x] 2.2 Ingest the demo repository and ask one question through the live page. verify: the Notes record the
  index's revision and the answer's outcome.

## Workflow follow-up

- Archive this change once the pull request is merged and group 2 is done. verify: `openspec list` no longer
  shows `demo-deploy`, and `make spec` passes.

## Notes

- 2026-11-27, drafted at the maintainer's request for a demo on a public address. The sizes, the prices and the
  certificate facts come from three sources, all read on 2026-11-27:
  - the Azure Retail Prices API;
  - Microsoft's retirement notice for the B-series v1;
  - the Public Suffix List.
- 2026-11-27, task 1.1, checked on the maintainer's Mac at `7423877`. Both tests failed as they should:
  - `make web-test`: `guard.test.ts` ("serves the host names listed in WEB_ALLOWED_HOSTS") failed with
    "AssertionError: demo.example.org: expected 403 to be 202".
  - `make demo-smoke`: "FAIL: …/compose.demo.yml does not exist".
- 2026-11-27, tasks 1.2 to 1.4, checked on the same Mac, before the review fixes below:
  - `make check` passed.
  - `make demo-smoke` passed once, keyless, in 65 s, with Docker Compose v5.5.0 under OrbStack. No model is called.
  - CI's ubuntu-24.04 runner has not run the demo smoke yet. The compose-smoke job's limit rises from 15 to 25
    minutes, a parameter, to fit the second smoke.
- 2026-11-27, review: the reviewer agent, a security review and a dry run of the RUNBOOK, each serious finding put
  to a skeptic. Fixed:
  - zsh read `"$vm:repolens.git"` as the `:r` modifier, which broke every push. It is now `"${vm}:repolens.git"`.
  - The push sends GitHub's `main`, not a local branch that a merge on GitHub leaves behind.
  - Every `docker compose` command on the VM now uses the overlay, through `COMPOSE_FILE` and
    `COMPOSE_ENV_FILES` in `~/.profile`.
  - `cloud-init status` exiting with 2, for warnings only, no longer stops step 3.
  - An update restarts Caddy, so that a changed Caddyfile is read.
  - Teardown deletes a CNAME first, so that no one can take the name over.
  - The password reaches `caddy hash-password` on stdin, not in its arguments.
  - Caddy gets half a CPU, against a flood of wrong passwords.
  - Step 6 has no inline comments, which stock zsh would pass on as arguments.
  - Step 1 checks that `deploy/cloud-init.yaml` exists before creating the VM.
- 2026-11-27, after the review fixes, Docker on the Mac stopped answering, so the demo smoke was not run again
  here. CI runs it on the pull request. `make spec` and the docs checks passed on the fixed files.
- 2026-11-27, task 2.1, checked live. The VM is a `Standard_D2als_v6` in `southindia`, created as the RUNBOOK
  shows, with `--disk-controller-type NVMe`. Its first boot finished with exit 0, with Docker 29.10.1 and Compose
  5.8.1. On the way:
  - The first image build failed at `uv sync`: PyPI's download of `tqdm` could not connect, 3 times. The second
    build passed.
  - Two `up` runs overlapped, and the later one stopped on the database container's name. The earlier one brought
    every service up healthy. Run one `up` at a time.

  From outside the VM, the RUNBOOK's step 6 checks and more:
  - plain HTTP answered 308 to HTTPS;
  - HTTPS answered 401, with HSTS, `nosniff` and `Referrer-Policy`;
  - the certificate came from Let's Encrypt, issuer YE2, valid until 2027-02-25;
  - ports 3000, 8000 and 5432 were closed.

  Signed in, with curl on the VM through Caddy:
  - the home page answered 200;
  - `GET /api/repos/current` returned the API's own 404, not the guard's 403;
  - a POST with a foreign `Origin` got 403.
- 2026-11-27, task 2.2, checked live with the demo's credentials, with curl on the VM through Caddy, not in a
  browser page. The ingest of `fastapi/full-stack-fastapi-template` at `f8c6c14` took 158 s: 223 files, 29
  skipped, 806 chunks. "How are passwords hashed?" got agent mode, outcome `answered`, 10 citations with none
  dropped, $0.0218 and 4,984 ms.
- 2026-11-27, after #52 merged: its CI passed all six jobs, and the compose-smoke job's log shows `ok: demo smoke
  passed` on ubuntu-24.04.
- 2026-11-27, task 2.2, the page half. A scripted browser asked three questions in the page itself, through the
  web app's loopback port on the VM rather than through Caddy. It was recording a demo video. Each answer
  streamed and then showed its citation chips, and "Why this answer" loaded its ledger row. Together with the curl
  check through Caddy, this covers the page and the proxy, but not both in a single request.
