# Tasks: demo-deploy

Group 1 lands as one pull request. Group 2 is the deploy itself. Its notes land with the archive.

## 1. The overlay and the guard (PR `feat/demo-deploy`)

- [ ] 1.1 Write the failing tests first:
  - `web/src/app/api/guard.test.ts` ("serves the host names listed in WEB_ALLOWED_HOSTS");
  - `scripts/demo-smoke.sh`, run by `make demo-smoke`.

  verify: `make web-test` fails on the guard test, `make demo-smoke` fails without `compose.demo.yml`, and the
  Notes quote both failures.
- [ ] 1.2 Read `WEB_ALLOWED_HOSTS` in `web/src/app/api/guard.ts` (design decision 3). verify: `make web-lint
  web-types web-test` passes, with the coverage floors.
- [ ] 1.3 Add `compose.demo.yml`, `deploy/Caddyfile` and `deploy/cloud-init.yaml`. Make Git ignore
  `deploy/demo.conf`, and run `make demo-smoke` in CI's compose-smoke job (design decisions 4, 5, 7 and 9).
  verify: `make demo-smoke` passes.
- [ ] 1.4 Add "Deploying the demo" to RUNBOOK.md and extend its 403 row. Point the README's "Production on Azure"
  section at it, and name `make demo-smoke` where the docs list the smoke. verify: `make api-test` passes,
  including the runbook and link checks.

## 2. The live demo (no pull request)

- [ ] 2.1 Create the VM and deploy, once the maintainer has a subscription and has approved the cost. verify: the
  RUNBOOK's checks pass against the live host, and the Notes record them.
- [ ] 2.2 Ingest the demo repository and ask one question through the live page. verify: the Notes record the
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
