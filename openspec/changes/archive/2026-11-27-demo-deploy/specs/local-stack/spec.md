# Spec Delta: local-stack

## MODIFIED Requirements

### Requirement: Other websites cannot drive the stack

The API SHALL refuse requests whose `Host` is outside `REPOLENS_ALLOWED_HOSTS`, and JSON bodies sent without a
JSON content type. The web app's proxy routes SHALL refuse a body that is not JSON, an `Origin` from another
site, and a `Host` outside the local names and the names listed in `WEB_ALLOWED_HOSTS`.

#### Scenario: A rebound host name reaches the API (negative)

- **WHEN** a request arrives with `Host: attacker.example:8000`
- **THEN** the API refuses it with 400, and no handler runs
- **AND** `api/tests/test_cross_site.py::test_untrusted_host_refused` proves it

#### Scenario: A body with no JSON content type (negative)

- **WHEN** `POST /repos` or `POST /ask` arrives with a JSON body sent as `text/plain`, or with no content type
- **THEN** the API answers 422, and starts neither an ingest nor a model call
- **AND** `api/tests/test_cross_site.py::test_non_json_posts_refused` proves it

#### Scenario: A cross-site page posts to the web app (negative)

- **WHEN** `POST /api/ask` or `POST /api/repos` arrives with an `Origin` from another site, a `text/plain` body,
  or a `Host` outside the local names
- **THEN** the route answers 403, 415 or 403, and forwards nothing to the API
- **AND** `web/src/app/api/guard.test.ts` ("refuses cross-site requests") proves it

#### Scenario: A host name the operator lists

- **GIVEN** `WEB_ALLOWED_HOSTS` lists `demo.example.org`
- **WHEN** a same-origin request arrives with `Host: demo.example.org`
- **THEN** the route forwards it to the API, and still refuses a `Host` that the list does not name, and the same
  host with an `Origin` from another site
- **AND** `web/src/app/api/guard.test.ts` ("serves the host names listed in WEB_ALLOWED_HOSTS") proves it
