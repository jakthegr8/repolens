# Proposal: example-source

## Why

A first-time visitor to a deployment meets an empty Repository box and has to know a public repository to try. The
maintainer asked for an example link there, beside the Index button, that a visitor can use to try an index.

## What Changes

- **An example button in the Repository form,** shown when the operator has set an example source. Pressing it puts
  the example in the box. The visitor still presses Index.
- **The example is a setting of the deployment,** not of the code: `REPOLENS_EXAMPLE_SOURCE`, which the compose file
  gives the web app as `WEB_EXAMPLE_SOURCE`. Without it the form looks as it does today.
- **The web app serves the setting** from `GET /api/example`, read on each request, behind the guard its other
  routes use.

## Capabilities

### Modified Capabilities

- `web-ui`: the ingest form offers the operator's example source.

## Out of Scope

- An example that starts the ingest by itself. Indexing replaces the served index for every visitor, so it stays one
  deliberate press.
- Checking the example when the web app starts. The API checks the box's content when Index is pressed, as it does
  any other source.
