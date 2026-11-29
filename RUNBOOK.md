# Runbook

What to do when RepoLens reports a failure. Each row gives what you see, where to look, and the fix. Two things
help everywhere:
- Every API response carries `X-Request-ID`, and the web app's `/api/` routes pass it on. It equals the
  `trace_id` on the API's JSON log lines, which `docker compose logs api` shows.
- Every answer is written to the ledger, failed ones included. `GET /answers/{id}` returns its row, with the
  error code, the stop reason and the trace id. The id arrives as `answer_id` at the end of the answer's stream.

## Answer errors

`POST /ask` ends with an `error` event, carrying one of these codes, when an answer cannot finish.

| Symptom | Where to look | Fix |
|---|---|---|
| `upstream`: "The model's API could not be reached." | The API's `model call failed` log lines at the trace id, which give the reason, such as an HTTP status. The ledger row's `error` holds only the code. The API retries a timeout, a 408, a 429, a 5xx and a dropped connection before it gives up, unless the response asks it to wait more than 10 s. A failed embedding call during the question reports the same code, and so does a request that Anthropic refuses, such as one for a model name it does not know. | Ask again in a minute. If it keeps failing, check that the API container can reach the internet, and check the provider's status. |
| `auth`: "The Anthropic API key was rejected." | `GET /health` shows `"answers": "enabled"`, so a key is set, but Anthropic answered 401 or 403. | Put a valid `ANTHROPIC_API_KEY` in `.env.local`, then recreate the API container: `docker compose up --wait --force-recreate api`. A restart alone keeps the old key. |
| `spend_limit`: "…has reached its monthly spend limit, so answers are paused…" | Anthropic answered 429 with the error code `enforced_spend_limit_reached`. RepoLens does not retry it, and the chat shows a banner that answers are paused. With `REPOLENS_SPEND_LIMIT_USD` set, the header's spend also reads "limit reached", from RepoLens's own estimate. | Raise the spend limit in the Anthropic console, or wait for it to reset, then ask again. |
| `billing`: "…has a billing problem, such as no credit left, so answers are paused…" | Anthropic answered 402 `billing_error`: a billing or payment problem, such as no credit left. RepoLens does not retry it, and the chat shows a banner that answers are paused. | Add credit or fix the payment method in the Anthropic console, then ask again. |
| `internal`: "the answer failed" | The API's `answer failed` or `ask failed` log line at the trace id, which names the error's type. | This is a bug in RepoLens. Ask again, and if it repeats, report it with the trace id. The log holds ids and shapes, never the question or the code. |

## HTTP statuses

The API answers on port 8000. The web app's routes under `/api/` on port 3000 pass the API's statuses through
and add four of their own. An error body is JSON, with a `detail` that says what went wrong, except for two
plain-text ones from the framework: "Invalid host header" and "Internal Server Error".

| Symptom | Where to look | Fix |
|---|---|---|
| HTTP 400 from `POST /repos` | The `detail` says why the source was refused. The check runs before any network call. | Give `https://github.com/<owner>/<repo>`, or the name of a folder inside the sources root: `REPOLENS_SOURCES` on the host, mounted at `/sources`. |
| HTTP 400 "Invalid host header", from any API route | The request's host name is not in `REPOLENS_ALLOWED_HOSTS`, which defaults to `localhost,127.0.0.1,api`. | Call the API as `localhost` or `127.0.0.1`, or add the name to `REPOLENS_ALLOWED_HOSTS` in `.env.local` and recreate the API container: `docker compose up --wait --force-recreate api`. |
| HTTP 400 "an answer id is digits only", from the web app's `/api/answers/{id}` | The id in the path. | Use the `answer_id` that the answer's stream gave. |
| HTTP 400 "an answer id and a chunk position are digits only", from the web app's `/api/answers/{id}/chunks/{position}` | The id and the position in the path. | Use the `answer_id` that the answer's stream gave, and a position from 0. |
| HTTP 403 "this host name is not served", from the web app | The address in the browser. The web app's routes serve `localhost`, `127.0.0.1` and `[::1]`, and the names in `WEB_ALLOWED_HOSTS`, a comma-separated list. The demo sets it to its own host name. | Open http://localhost:3000. On the demo, check that `REPOLENS_DOMAIN` in `deploy/demo.conf` is the host name in the browser, then rebuild as "Deploying the demo" shows for an update. |
| HTTP 403 "requests from other sites are refused", from the web app | The request's `Origin`: another site sent it. | Use the app's own pages. This refusal is deliberate. |
| HTTP 404 "no repository has been ingested" or "no repository is indexed" | `GET /repos/current`. | Ingest a repository with `POST /repos` or the ingest panel, and wait until it is `ready`. |
| HTTP 404 "no answer has the id …" | The id, and whether the database volume was removed. `docker compose down -v` removes it. | Use an id from this database. |
| HTTP 404 "answer … has no retrieved chunk …" | The answer id, which may name no answer, and the position, which counts the answer's retrieved chunks from 0. | Use an id from this database, and a position below the number of chunks `GET /answers/{id}` lists. |
| HTTP 404 "Not Found" | The path. The API serves `GET /health`, `GET /spend`, `POST /repos`, `GET /repos/current`, `POST /search`, `POST /ask`, `GET /answers/{id}` and `GET /answers/{id}/chunks/{position}`. | Fix the path. |
| HTTP 409 "an ingest is already running" | `GET /repos/current` shows the running ingest and its phase. | Wait for it to finish. If its phase stops moving, see the row for an ingest that stays `indexing`, below. |
| HTTP 409 "the index was built with …, but … is configured; re-ingest to …" | `REPOLENS_EMBEDDER` changed after the index was built. | Ingest the repository again, or set the embedder back. |
| HTTP 415 "the body must be JSON, sent as application/json", from the web app | The request's `Content-Type`. | Send JSON, with `Content-Type: application/json`. |
| HTTP 422 | The `detail` lists each field that failed validation, such as an empty question, one over 2,000 characters, or a field that `POST /ask` does not know. `POST /search` takes `q`, `mode` and `k`. | Fix the request body. |
| HTTP 429 "3 questions are already being answered: ask again shortly" | The API answers at most 3 questions at once. That is a parameter, not a measured limit. | Ask again when an answer finishes. |
| HTTP 500 "Internal Server Error" | `docker compose logs api`, at the request's `X-Request-ID`. | This is a bug in RepoLens. Report it with the request id. |
| HTTP 502 "the API could not be reached", from the web app | `docker compose ps`, then `curl -fsS localhost:8000/health`. The web app calls the API at `API_URL`, which compose sets to `http://api:8000`. | Start the API with `docker compose up --wait api`. If it does not become healthy, read `docker compose logs api`. |
| HTTP 410 "the index answer … used was replaced, and its chunks with it", or "These lines are no longer in the index" in the Why this answer drawer | The answer came from an index that a later ingest replaced. `GET /repos/current` shows the newer one. | Nothing is broken: the old index's lines went with it. Ask the question again to read the new index's chunks. |
| HTTP 503 "the database is unavailable", or `GET /health` reporting `"db": "unavailable"` | `docker compose ps db`, then `docker compose logs db`. | Start the database with `docker compose up --wait db`. |
| HTTP 503 from `POST /search`, `POST /ask` or `GET /answers/{id}/chunks/{position}`, naming the embedder | The `detail`. `voyage-code-4` needs `VOYAGE_API_KEY`, or `REPOLENS_EMBEDDER` may name a model the API does not know. On `POST /search` and the chunk lines, Voyage may also have failed after 3 attempts; `POST /ask` reports that as `upstream`. | Set `VOYAGE_API_KEY` in `.env.local`, or set `REPOLENS_EMBEDDER` back to `BAAI/bge-small-en-v1.5` and ingest again. Either way, recreate the API container: `docker compose up --wait --force-recreate api`. If Voyage failed, see the row for a Voyage 429, below. |

## Other failures

| Symptom | Where to look | Fix |
|---|---|---|
| A Voyage 429: an ingest with `voyage-code-4` ends `failed`, with an error that ends "after 3 attempts" | `GET /repos/current`, which also shows that the previous index is still served. Voyage limits an account without a payment method to 3 requests and 10,000 tokens a minute. | Wait a minute and ingest again, or add a payment method at Voyage. To go back to the local embedder instead, remove `REPOLENS_EMBEDDER` from `.env.local`, recreate the API container, and ingest again. |
| An ingest stays `indexing`: `GET /repos/current` shows a phase that no longer moves, and `POST /repos` answers with a 409 | The phase, and `docker compose logs api` for an `ingest failed` line. A large repository can spend minutes in the `embed` phase. | If nothing moves, run `docker compose restart api`. At startup, the API marks every attempt still in `indexing` as `failed`, with the reason `interrupted`. Then ingest again. |
| `make eval-report` fails with "does not match its results" | The table or README section that the message names. | Run `cd api && uv run --locked python -m repolens.evals report`, and commit what it rewrites. Never edit a results table or section by hand. |
| `make eval-report` fails with "was measured against golden set …" | The golden set or a fixture changed after the run. | Measure again with the target that writes the file it names: `make eval-retrieval`, `make eval-chunking`, or `make eval-answers`, which spends money and prints its estimate first. |
| `make eval-report` fails, naming a README marker | `README.md`: a `<!-- results:… -->` marker is missing, appears twice, or has no `<!-- /results -->` after it. | Restore the marker pair, then run the report. |
| `make smoke` prints `FAIL: …` | The FAIL line names the step, and the last 40 log lines of each service follow it. The smoke runs its own compose project, `repolens-smoke`, and removes it with its volumes. | Fix the step it names. "the stack did not become healthy" is often a port in use: stop the main stack with `docker compose down`, or run `API_PORT=8001 WEB_PORT=3001 make smoke`. |
| `make demo-smoke` prints `FAIL: …` | The FAIL line names the step, and the last 40 log lines of each service follow it. The demo smoke runs its own compose project, `repolens-demo-smoke`, on ports 18080, 18443, 18000 and 13000, and removes it with its volumes. | Fix the step it names. If a port is in use, set `DEMO_HTTP_PORT`, `DEMO_HTTPS_PORT`, `API_PORT` or `WEB_PORT` to a free one. |

## Deploying the demo

The demo runs this stack on one Azure VM, behind Caddy, which serves it over HTTPS and asks for a password.
`compose.demo.yml` adds Caddy to the stack, restarts the services after a reboot, mounts an empty `/sources`,
lowers the ingest caps, and lets the web app serve the demo's host name. `make demo-smoke` checks all of it on
this machine.

At list prices of 2026-11-27, a `Standard_D2als_v6` VM in `southindia`, with a 64 GiB Standard SSD and a static
IP, costs about $91 a month, plus Anthropic usage. These figures are parameters, not measurements. A new
subscription is not offered every size in every region: `az vm list-skus -l <region> --size <size> --all -o table`
must show `None` under Restrictions.

You need:
- an Azure subscription, signed in with `az login`;
- a key from an Anthropic workspace that has a monthly spend limit;
- a DNS label for the VM, unused in the region. The host name becomes `<label>.southindia.cloudapp.azure.com`.

1. Create a key for SSH, then the VM. Run this from the repository's root, which holds `deploy/cloud-init.yaml`.
   The size takes only Gen2 images and NVMe disks.

   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/repolens_demo -C repolens-demo
   az group create -n repolens-demo -l southindia
   test -f deploy/cloud-init.yaml && az vm create -g repolens-demo -n repolens-demo --image Canonical:ubuntu-24_04-lts:server:latest \
     --size Standard_D2als_v6 --disk-controller-type NVMe \
     --admin-username azureuser --ssh-key-values ~/.ssh/repolens_demo.pub --custom-data deploy/cloud-init.yaml \
     --public-ip-sku Standard --public-ip-address-dns-name <label> --nsg-rule NONE \
     --os-disk-size-gb 64 --storage-sku StandardSSD_LRS
   ```

2. Open SSH to your own address only, and the web ports to everyone.

   ```bash
   rule() { az network nsg rule create -g repolens-demo --nsg-name repolens-demoNSG "$@" -o none; }
   rule -n ssh --priority 100 --protocol Tcp --source-address-prefixes <your IP>/32 --destination-port-ranges 22
   rule -n http --priority 110 --protocol Tcp --destination-port-ranges 80
   rule -n https --priority 120 --protocol Tcp --destination-port-ranges 443
   rule -n quic --priority 130 --protocol Udp --destination-port-ranges 443
   ```

3. Wait for the first boot to install Docker, then push the code. The VM keeps a bare repository and a work
   tree. It holds no GitHub credentials, and a checkout removes the files that a commit deleted. The push sends
   GitHub's `main`, not your local branch. `cloud-init status` exits with 2 when the boot finished with warnings
   only, which is fine, and with 1 when it failed.

   ```bash
   vm=azureuser@<label>.southindia.cloudapp.azure.com
   export GIT_SSH_COMMAND="ssh -i $HOME/.ssh/repolens_demo -o IdentitiesOnly=yes"
   on_vm() { ssh -i "$HOME/.ssh/repolens_demo" -o IdentitiesOnly=yes "$vm" "$@"; }
   on_vm 'cloud-init status --wait || [ $? -eq 2 ] && git init -q --bare repolens.git && mkdir -p repolens'
   git fetch origin && git push "${vm}:repolens.git" origin/main:refs/heads/main
   on_vm 'git --git-dir=repolens.git --work-tree=repolens checkout -f main'
   ```

4. On the VM, make the password and the settings file. `on_vm`, with no command, opens a shell there. The
   password stays in `~/demo-password`, and Caddy gets only its bcrypt hash. The hash must stay in single quotes,
   or Compose reads its `$` signs as variables.

   ```bash
   cd ~/repolens && umask 077
   openssl rand -base64 24 > ~/demo-password
   hash="$(docker run --rm -i caddy:2.11.9-alpine caddy hash-password < ~/demo-password)"
   printf "REPOLENS_DOMAIN=%s\nREPOLENS_DEMO_HASH='%s'\n" <label>.southindia.cloudapp.azure.com "$hash" > deploy/demo.conf
   ```

   To show this month's spend against a limit in the header, add the monthly limit set in Anthropic's console
   for the demo's key, such as `REPOLENS_SPEND_LIMIT_USD=20`, as a line of `deploy/demo.conf`.

   To offer visitors an example to index, add a public repository as another line, such as
   `REPOLENS_EXAMPLE_SOURCE=https://github.com/<owner>/<repo>`. The form then shows it under the box, and one press
   puts it there.

5. Still in `~/repolens` on the VM, store the Anthropic key without echoing it or keeping it in the shell's
   history. Then make every `docker compose` command on the VM use the overlay and the settings file, as the rest
   of this runbook assumes, and start the stack. The first build takes several minutes.

   ```bash
   read -rs -p 'Anthropic key: ' key && printf 'ANTHROPIC_API_KEY=%s\n' "$key" > .env.local && unset key
   echo 'export COMPOSE_FILE=docker-compose.yml:compose.demo.yml COMPOSE_ENV_FILES=deploy/demo.conf' >> ~/.profile
   . ~/.profile && docker compose up --build --wait
   ```

6. From your own machine, check what a visitor sees. The first command should print a 308 to https, and the
   second a 401. The third asks for the password, then prints the API's JSON, not "this host name is not served".
   Then ingest the demo repository, from the page or with the last command.

   ```bash
   host=<label>.southindia.cloudapp.azure.com
   curl -sI http://$host/ | head -1
   curl -sI https://$host/ | head -1
   curl -su demo https://$host/api/repos/current
   curl -su demo -X POST https://$host/api/repos -H 'content-type: application/json' \
     -d '{"source": "https://github.com/fastapi/full-stack-fastapi-template"}'
   ```

7. Send the address and the password separately. `on_vm cat demo-password` shows the password.

To update the demo, push again and rebuild, in a shell where step 3 set `vm`, `GIT_SSH_COMMAND` and `on_vm`.
The `+` makes the VM's copy equal GitHub's `main`, and drops any commit that only the VM's copy held. Without
it, Git refuses the push as a non-fast-forward whenever the VM holds such commits, as it does after a branch
deployed there is rebase-merged, which gives its commits new ids. Restarting Caddy makes it read a changed
`deploy/Caddyfile`; the certificate stays in its volume. To roll back, give the last good commit of GitHub's
`main` in place of `main` in the second command.

```bash
git fetch origin && git push "${vm}:repolens.git" +origin/main:refs/heads/main
on_vm 'cd repolens && . ~/.profile && git --git-dir=../repolens.git --work-tree=. checkout -f main &&
  docker compose up --build --wait && docker compose restart caddy && docker image prune -f'
```

If an image fails to build, the second command stops with an error. By then the push and the checkout have
succeeded, so the VM's work tree shows the new commit while the old containers keep serving. Judge an update by the
containers, not by the commit: `docker compose ps` on the VM shows each service whose image changed as started
moments ago.

To take it down, first delete any CNAME you pointed at the VM: once the resource group is gone, anyone can claim
the Azure name it points to. Then delete the resource group, and revoke the key in the Anthropic console.

```bash
az group delete -n repolens-demo --yes
```

| Symptom | Where to look | Fix |
|---|---|---|
| The browser warns about the certificate, or Caddy logs "too many certificates" | `docker compose logs caddy` on the VM. `cloudapp.azure.com` is not on the Public Suffix List, so every Azure name shares one Let's Encrypt limit, for `azure.com`. | Leave Caddy to retry. If it keeps failing, point a domain you own at the VM with a CNAME, and set it as `REPOLENS_DOMAIN`. Or add a global `email` to `deploy/Caddyfile`, which lets Caddy fall back to ZeroSSL. |
| 401 with the right password | `deploy/demo.conf`. Unquoted, the hash's `$` signs are read as variables. | Run the `hash=` and `printf` lines of step 4 again, which reuse `~/demo-password`, then rebuild as for an update. |
| SSH times out | Your address changed, so the SSH rule no longer matches it. | `az network nsg rule update -g repolens-demo --nsg-name repolens-demoNSG -n ssh --source-address-prefixes <new IP>/32`. If the Azure CLI's sign-in is refused, change the `ssh` rule's source in the Azure portal: `repolens-demoNSG`, Inbound security rules. |
| The `api` image fails to build on the VM: `uv sync` ends with `operation timed out` on a package download | `on_vm 'cd repolens && . ~/.profile && docker compose build --progress=plain api'` names the download that failed. It happened once, on 29 November 2026: several builds in a row failed over about ten minutes, while the VM itself reached the package host. The cause was not found, and later that day a build's container reached that host normally. | Run the update's second command again. If the build keeps failing, `on_vm 'cd repolens && docker build --network host -t repolens-api ./api'` builds on the VM's own network, which worked that day. Then run the update's second command again: Compose reuses those layers for `api` and `migrate`. |
| An ingest of a large repository ends `failed`, or the API restarts during one | `docker compose logs api` on the VM. The demo caps a clone at 100 MB and 60 s, and at 5,000 files, and the API at 2 GiB of memory. | Index a smaller repository. The previous index stays in place. The caps bound size, not time: to end a long ingest sooner, run `docker compose restart api`, which marks it `interrupted` and keeps the served index. |

## Rolling back a bad deploy

Compose builds the images from the checkout as `repolens-api` and `repolens-web`, and replaces them on each
build, so the previous image is the previous commit, built again.

1. Find the last good commit with `git log --oneline`.
2. Check it out with `git switch --detach <commit>`.
3. Rebuild and start the stack with `docker compose up --build --wait`.
4. Check that `curl -fsS localhost:8000/health` reports `"status":"ok"`.
5. To check it end to end, stop the stack with `docker compose down` and run `make smoke`, which uses the same
   ports. Then start the stack again.

The database volume stays. So far every migration only adds to the schema, and none is edited once it is on
`main`. The migration runner applies only the files it has, so older code runs on the newer database. A deploy
that pushes images to a registry would redeploy the previous image tag instead.

## Rolling back a bad index

An ingest replaces the index in one transaction, and only when it succeeds, so a failed ingest leaves the
previous index in place. To go back to an earlier index, ingest its source again with `POST /repos`.
`GET /repos/current` reports the `revision` of the index it serves.

A GitHub source is cloned at the latest commit of its default branch. To index an earlier commit, clone the
repository into the sources root, check that commit out, and index the folder. The stack must run with the
same `REPOLENS_SOURCES`, as the README's quickstart shows. An index built from a local folder records a content
hash as its `revision`, not the commit, and its citations carry no GitHub links.

```bash
git clone https://github.com/<owner>/<repo> "$REPOLENS_SOURCES/<repo>"
git -C "$REPOLENS_SOURCES/<repo>" checkout <commit>
curl -X POST localhost:8000/repos -H 'content-type: application/json' -d '{"source": "<repo>"}'
```
