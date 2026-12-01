# VERI Phase 1 guard service: CPU-only, non-root, deps pinned by uv.lock.
#
# Build:  docker build -t veri-guard .
# Run:    docker run --rm -p 8000:8000 -v veri-audit:/data veri-guard
# Try:    curl -s localhost:8000/healthz
#         curl -s localhost:8000/v1/guard/input -H "content-type: application/json" \
#           -d '{"text":"call 081-234-5678","profile":"strict_pdpa"}'
# Audit log (no raw text) is /data/audit.jsonl inside the volume.

FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    VERI_AUDIT_LOG_PATH=/data/audit.jsonl

WORKDIR /app

# Dependencies first (cached layer), production group only.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev

RUN useradd --system --uid 10001 --no-create-home veri \
    && mkdir -p /data \
    && chown veri:veri /data
USER veri
VOLUME ["/data"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"]

CMD ["uvicorn", "veri.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
