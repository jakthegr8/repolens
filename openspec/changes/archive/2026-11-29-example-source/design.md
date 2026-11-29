# Design: example-source

## Context

The Repository form has a box, the Index button and a line of help. The page's shell is prerendered when the image
is built, and `IngestPanel` is a client component inside it. The web app already reads `API_URL` and
`WEB_ALLOWED_HOSTS` on each request, so that one image serves any deployment.

## Goals / Non-Goals

- Goal: one press puts a working example in the box, on a deployment whose operator chose one.
- Goal: the repository names no example of its own.
- Non-goal: more than one example, or an example per visitor.

## Decisions

### 1. The example is a setting, read on each request by a route

`GET /api/example` answers `{"source": <text or null>}`: the trimmed `WEB_EXAMPLE_SOURCE`, or null when it is unset
or blank. The route passes the same guard as the proxy routes, and marks its answer `no-store`. The panel asks it
once, when it loads.

- Rejected: a prop from the page. The page's shell is prerendered at build time, when the setting is not there, so
  the prop would be frozen empty in the image.
- Rejected: a link written into the page. Every deployment would then offer the same repository, and the code would
  name one project.
- Rejected: the API serving it. The API has no use for the example, and checks the box's content anyway when Index
  is pressed.

### 2. The button fills the box and no more

The button sits under the box and shows the example itself. Pressing it sets the box's content. It goes while the
box already holds the example, and it shows again when the box changes. If the route cannot be read, or gives no
example, the form shows no button and works as before.

- Rejected: indexing on the press. A stray press would replace the index every visitor is asking.

### 3. The compose file carries the setting

`docker-compose.yml` gives the web service `WEB_EXAMPLE_SOURCE` from `REPOLENS_EXAMPLE_SOURCE`, blank by default.
The demo sets it in `deploy/demo.conf`, as the runbook says.

## Risks / Trade-offs

- **A wrong example fails only when pressed.** The form then shows the API's refusal, as for any bad source.
- **One more request on each page load.** It is small, and the page does not wait for it.
