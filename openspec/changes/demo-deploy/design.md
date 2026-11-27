# Design: demo-deploy

The demo is the local stack, unchanged, on one VM. Everything new sits in front of it or around it.

## Decisions

### 1. One VM running the compose stack

The demo runs `docker-compose.yml` with an overlay on one Azure VM. It is the same stack that `make smoke` checks,
with images built from the same commit.

- Rejected: Azure Container Apps, as in the README's production plan. It needs a managed database that allows the
  vector extension, a registry, a migration job and an internal API: days of work for a demo.
- Rejected: building the images on the maintainer's machine and pushing them to a registry. That machine is arm64
  and the VM is amd64, and a registry is one more service to run and pay for.

### 2. Caddy for HTTPS and the password

Caddy gets and renews the certificate itself. Its `basic_auth` asks for the password before any request reaches
the web app. The password protects the demo from its first minute, because the host name is in the public
certificate logs from the moment the certificate is issued.

- Rejected: nginx with certbot. They are two tools plus a renewal timer, for what one tool does.
- Rejected: a login inside the app. It is a day of work, and the README treats users and auth as out of scope.
- Rejected: Azure Front Door or Application Gateway. Either costs more than the VM.

### 3. The guard learns the demo's host name

Caddy passes the browser's `Host` header through unchanged, so the guard sees the public name and refuses it. The
guard now also serves the names in `WEB_ALLOWED_HOSTS`, a comma-separated list. It reads the list on each request,
as `proxy.ts` reads `API_URL`. When the variable is unset, nothing changes. The `Origin` check stays: a browser's
`Origin` carries the same public name, so a page on another site is still refused.

- Rejected: having Caddy rewrite `Host` and `Origin` to `localhost`. The guard would then judge headers that Caddy
  made up, not the ones the browser sent.
- Rejected: turning the guard off on the demo. A page on another site could then post with the visitor's
  credentials.

### 4. The overlay

`compose.demo.yml` adds to the base file and changes nothing in it. It adds:
- `restart: unless-stopped` on `db`, `api`, `web` and `caddy`, but not on `migrate`. `migrate` is a one-shot
  service, and a restart policy would run it again after every exit.
- an empty named volume at `/sources`. It replaces the base file's mount, because Compose merges volumes by their
  target path. No folder of the VM can be indexed.
- lower ingest caps, through the API's settings, and a 2 GiB memory limit. A stranger's large repository then
  fails its ingest instead of taking the VM down.
- Caddy, pinned to `caddy:2.11.9-alpine`, with its certificates in a named volume. Recreating the container
  therefore never requests a new certificate; Let's Encrypt allows 5 certificates for the same name a week.
  Caddy gets half a CPU: each wrong password costs a bcrypt check, and a flood of them must not starve the stack.
- the variables `DEMO_HTTP_PORT` and `DEMO_HTTPS_PORT`, 80 and 443 by default, so that the smoke can run beside
  another stack.

- Rejected: a second, standalone compose file. It would copy the stack and drift from it.
- Rejected: `!reset` on the `/sources` mount. A mount on the same target already replaces it.

### 5. Settings and secrets on the VM

The host name and the bcrypt hash of the password go in `deploy/demo.conf`, which Git ignores. Compose reads it
through `--env-file`. The hash must be single-quoted there, because Compose reads the `$` signs in an unquoted value
as variables. The password itself stays on the VM, in a file that only its owner can read. The Anthropic key goes
in `.env.local`, as on any machine.

- Rejected: Key Vault with a managed identity. That is a cloud identity to manage for one key, and the VM would
  then hold a token for it.
- Rejected: the hash in a tracked Caddyfile. It would tie the repository to one deploy.

### 6. The code reaches the VM through Git, over SSH

The maintainer pushes to a bare repository on the VM, then checks the commit out into a work tree.
- The VM holds no GitHub credentials.
- A checkout removes the files that a commit deleted.
- The untracked secrets stay in place.

- Rejected: cloning from GitHub on the VM. While the repository is private, that needs a token on the VM.
- Rejected: extracting `git archive` over the old tree. Files that a commit deleted would stay, and get built.

### 7. The VM

The VM is a `Standard_B2als_v2` (2 vCPU, 4 GiB) in `centralindia`, with:
- Ubuntu 24.04;
- a 64 GiB Standard SSD;
- a Standard static IP with an Azure DNS label.

The network security group allows SSH from the maintainer's address only, and TCP 80, TCP 443 and UDP 443 from
anywhere. List prices on 2026-11-27, from the Azure Retail Prices API, are parameters, not measurements:
- the VM: $0.0246 an hour, or $17.96 for 730 hours;
- the disk: $5.28 a month;
- the IP: $3.65 a month.

The first boot (`deploy/cloud-init.yaml`) installs Docker from Docker's own repository. It sets the `local` log
driver, which rotates container logs, and adds a 4 GiB swap file, because the images are built on this VM.

- Rejected: `Standard_B2s`. New subscriptions cannot deploy the B-series v1, which retires in November 2028.
- Rejected: `southindia`. The same size costs more than twice as much there.
- Rejected: the default 30 GiB disk. Images and the build cache grow with every update, and 64 GiB costs $2.64
  more a month.

Found while building (2026-11-27): a new subscription was not offered `Standard_B2als_v2` in `centralindia`;
`az vm list-skus` named the restriction `NotAvailableForSubscription`. No India region offered it a B-series
size, and `southindia` offered D-series and F-series sizes. The demo runs on `Standard_D2als_v6` (2 vCPU, 4 GiB,
not burstable) in `southindia`, at $0.113 an hour ($82.49 for 730 hours). The disk there costs $4.80 a month
and the IP $3.65, so about $91 a month in all, at list prices of 2026-11-27. The size takes only Gen2 images
and NVMe disks.

### 8. The certificate

Caddy asks Let's Encrypt for a certificate for the Azure name. `cloudapp.azure.com` is not on the Public Suffix
List, so every Azure name shares the limit for `azure.com`: 50 new certificates a week. Public certificate logs
show Let's Encrypt certificates for such names in every week of September and October 2026, but a request can
still be refused. Caddy then retries on its own.

- Rejected: buying a domain for the demo. The RUNBOOK names it as the fix if issuance keeps failing.
- Rejected: an ACME email, which would let Caddy fall back to ZeroSSL. It puts a person's address in the
  configuration. The RUNBOOK names it as a second fix.

### 9. The checks

Unit tests cover the guard's new behaviour. `scripts/demo-smoke.sh` checks the overlay end to end. It starts the
overlay on this machine under `demo.localhost`, a name that Caddy serves with its own local certificate
authority. Then it checks what a visitor sees and what the VM exposes. CI runs it after `make smoke`, in the same
job, so the images come from the build cache.

- Rejected: checking the overlay only on the VM. A broken overlay would then surface during a deploy, not in
  review.
