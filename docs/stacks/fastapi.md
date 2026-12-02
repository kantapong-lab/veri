## FastAPI (Python 3.11, uv, pytest)

Source: https://fastapi.tiangolo.com/release-notes/, version 0.165.0, 2026-12-01 (version from search snippet of the official page; page fetch blocked, rules below marked [verify] unless noted)
- Version: latest seen 0.165.0 (2026-11-18); pin the exact version in `uv.lock` and bump deliberately. [verify]
- Versioning: FastAPI is still 0.x, so minor releases may include breaking changes; patch releases are fixes only. Source: https://fastapi.tiangolo.com/deployment/versions/ (search snippet)
- Pydantic: FastAPI 0.128.0 dropped `pydantic.v1`; use Pydantic v2 models for request and response bodies. Source: https://fastapi.tiangolo.com/how-to/migrate-from-pydantic-v1-to-pydantic-v2/ (search snippet)
- Structure: keep detectors as plain stdlib `re` modules with no FastAPI imports; path operations only validate, call the detector and shape the response. [verify]
- Models: type request bodies with a Pydantic `BaseModel`; missing, wrong-typed or extra-invalid fields return 422 by default. [verify]
- Errors: raise `HTTPException(status_code=...)` for explicit status codes; register custom ones with `@app.exception_handler(...)`. [verify]
- Body size limit: FastAPI adds no body size cap; enforce the 413 limit yourself in the handler or middleware before parsing. [verify]
- Sync vs async: a plain `def` path operation runs in a threadpool; use `async def` only when every call inside it is non-blocking. [verify]
- CPU work: keep regex scans out of the event loop path that does I/O; do not block inside `async def`. [verify]
- Audit I/O: write the audit line from the handler with a file append; do not hold the file open across requests. [verify]
- Health: `GET /healthz` as a plain path operation returning the JSON body from contract. [verify]
- Build: `uv sync --frozen` installs from `uv.lock`. [verify]
- Run: `uv run uvicorn <module>:app --host 0.0.0.0 --port 8000`. [verify]
- Lint: none set in the contract; do not add one without a decision. [verify]
- Test (scoped): `uv run pytest tests/<file>.py -k <expr>`. [verify]
- Whole-suite: `uv run pytest` (runs every test; the one-command verify in AC-22 also runs the benchmark script). [verify]
- Python: `requires-python = ">=3.11"` in `pyproject.toml`; uv selects the interpreter. [verify]

Gaps: fetch tool blocked (WebFetch hook, ctx_fetch_and_index unavailable); only the search snippet and the release-notes version were confirmed. Re-run the stack note with a working fetch to clear the [verify] tags.
