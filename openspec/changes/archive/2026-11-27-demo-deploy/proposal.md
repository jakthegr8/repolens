# Proposal: demo-deploy

## Why

RepoLens runs on one machine and serves only that machine: the web app's guard answers 403 to every host name
except the local ones, and nothing asks who is calling. A reader without Docker cannot try it. The maintainer
asked for a demo on a public address. It must keep strangers out, because every answer spends from an Anthropic
key, and every ingest replaces the index that all visitors see.

## What Changes

- **The web guard also serves the host names listed in `WEB_ALLOWED_HOSTS`.** When the variable is unset, it
  serves the local names only, as it does today. The `Origin` and content-type checks are unchanged.
- **A compose overlay, `compose.demo.yml`, puts Caddy in front of the web app.** Caddy serves the app over
  automatic HTTPS and asks for a password through HTTP basic auth, for one shared user. It caps request bodies at
  2 MB and adds HSTS, `nosniff` and `Referrer-Policy`. The overlay also restarts the long-running services after
  a reboot, mounts an empty volume at `/sources`, lowers the clone and file-count caps, and limits the API's
  memory.
- **`deploy/Caddyfile` and `deploy/cloud-init.yaml`** hold the proxy's configuration and the VM's first boot. The
  first boot installs Docker from Docker's own repository, rotates container logs and adds a swap file.
- **`scripts/demo-smoke.sh` (`make demo-smoke`)** starts the overlay on this machine under `demo.localhost` and
  checks the proxy end to end. CI runs it after the compose smoke.
- **RUNBOOK.md gains a section, "Deploying the demo":** creating the VM, pushing the code, the password, the
  checks, updates and teardown.

## Capabilities

### New Capabilities

- `demo-deploy`: the local stack on one VM, behind an HTTPS proxy that asks for a password.

### Modified Capabilities

- `local-stack`: the web guard also serves the host names in `WEB_ALLOWED_HOSTS`.

## Out of Scope

- **The README's production design on Azure Container Apps.** It stays a plan.
- **A login inside the app, user accounts, or a spend cap inside the app.** On the demo, the proxy's password and
  the spend limit of the Anthropic workspace take their place.
- **Rate limits.** Core Caddy has none. The password keeps strangers out, and the spend limit caps the cost.
  Each wrong password costs a bcrypt check, so Caddy gets half a CPU, and a flood of guesses cannot starve the
  stack.
- **Infrastructure as code.** For one VM, the RUNBOOK gives the `az` commands instead.
- **Backups.** The index can be rebuilt by ingesting again, and the ledger of a short-lived demo is not kept.

## Assumptions Taken as Defaults

- **The VM:** Azure, region `southindia`, size `Standard_D2als_v6` (2 vCPU, 4 GiB), Ubuntu 24.04, a 64 GiB
  Standard SSD. The first choice, `Standard_B2als_v2` in `centralindia`, was not offered to a new subscription
  (design decision 7).
- **The host name:** the VM's Azure DNS name, with a certificate from Let's Encrypt.
- **The user:** one shared user, `demo`, with a random 32-character password made on the VM.
- **The caps:** a clone of at most 100 MB, fetched within 60 s; at most 5,000 files; and 2 GiB of memory for the
  API. These are parameters, not measurements.

## Impact

- **Dependencies:** none in the code. The overlay pulls the `caddy:2.11.9-alpine` image.
- **CI minutes:** `make demo-smoke` adds a few minutes to the compose-smoke job. It rebuilds the images from the
  job's build cache.
- **Spend:**
  - The VM costs about $91 a month at the list prices of 2026-11-27, until it is deleted. That figure is a
    parameter, not a measurement.
  - Answers spend from the demo's Anthropic workspace, within its limit.
  - Nothing in CI calls a model.
