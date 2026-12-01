# GET /healthz

Liveness and readiness in one: the process is up and the audit log directory is writable.

- Request: no body, no parameters
- 200: `{"status":"ok"}`
- 503: `{"status":"unavailable"}` only if the audit log directory cannot be created or written (a fail-open request path still reports the fault here so the Docker healthcheck notices)
- No auth, not audited, never touches `text`
- Docker `HEALTHCHECK` (devops) calls this path without extra tools beyond the Python standard library
- AC-16
