# File ownership

One owner per path. No FE in this task (no UI). The only table is below.

| Pattern | Owner |
|---|---|
| `src/**` | BE |
| `tests/**` | BE |
| `scripts/**` | BE |
| `data/**` | BE |
| `docs/taxonomy.md` | BE |
| `docs/annotation-guideline.md` | BE |
| `pyproject.toml` | BE |
| `uv.lock` | BE |
| `.python-version` | BE |
| `README.md` | BE |
| `Dockerfile` | devops |
| `.dockerignore` | devops |
| `docker/**` | devops |
| `.gitignore` | devops |
| `.gitattributes` | devops |

Notes:
- `pyproject.toml` and `uv.lock` are BE's. Devops needs a dependency, a dev-group change or a console script: ask through the hand-off, never edit the file
- `README.md` (BE) holds the quick start and the one command; devops adds Docker steps by hand-off to BE
- Not in this table, owned by their roles under the Orchestrator: `.team/**`, `docs/adr/**`, `docs/plan/**`, `docs/strategy.md`, `docs/architecture/**`, `docs/stacks/**`
- The Docker image is a single runtime stage (production dependencies only) with no `data/`; there is no verify stage and no `docker/` folder yet. `veri-latency --url` runs outside the container
