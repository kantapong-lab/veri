FROM python:3.11-slim AS guard

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    VERI_AUDIT_LOG_PATH=/data/audit.jsonl

WORKDIR /app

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

# The named person_name_model context contains only the frozen IR and tokenizer.
FROM guard AS person-name
USER root
RUN uv pip install --python /app/.venv/bin/python \
    openvino==2026.5.1 numpy==2.4.6 tokenizers==0.22.2
COPY --from=person_name_model /teacher-int8.xml /teacher-int8.bin /tokenizer.json /app/person-name/
ENV VERI_PERSON_NAME_MODEL_DIR=/app/person-name
USER veri

FROM guard AS default
