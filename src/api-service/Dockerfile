# syntax=docker/dockerfile:1.7
# api-service container: FastAPI + the static page, with Node and the compiler inside so predictions can run
# `compiler pipeline` itself. Same shape as src/compiler/Dockerfile. Runs the same under compose and Cloud Run.
# Build with compose (it supplies the `compiler` build context), or by hand from the repo root:
#   docker build --build-context compiler=src/compiler --build-context generator=src/generator \
#     --build-context data-processor=src/data-processor --build-context model-training=src/model-training \
#     --build-context model-evaluation=src/model-evaluation -t api-service src/api-service
# For Cloud Run (x86_64): add --platform linux/amd64. src/deployment/cloudrun/ has the scripted build + deploy.
FROM python:3.12-slim-bookworm
# uv binary, copied from its official image. Pinned so builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
# Node for the compiler (js/core.js, js/massing.js need Node 18+, no npm packages). Bookworm ships Node 18.
RUN apt-get update && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# The compiler, from the `compiler` build context (src/compiler). At /compiler, so pyproject's `../compiler`
# path dependency resolves from /app exactly as it does from src/api-service on a laptop. Only what it needs
# to run: its pyproject, the Python CLI and the JS.
COPY --from=compiler pyproject.toml /compiler/pyproject.toml
COPY --from=compiler compiler/ /compiler/compiler/
COPY --from=compiler js/ /compiler/js/
# The studio engine (workstream A: src/compiler/studio/, the `--engine studio` programs and runtime), when the
# compiler context has it. A bind mount + test rather than COPY, because COPY fails on a missing folder and this
# image must still build from a compiler without studio (the API then answers 501 for engine=studio).
RUN --mount=type=bind,from=compiler,source=.,target=/ctx \
    if [ -d /ctx/studio ]; then cp -r /ctx/studio /compiler/studio; echo "studio engine: included"; \
    else echo "studio engine: not in the compiler context (engine=studio will answer 501)"; fi
WORKDIR /app
# Dependencies first (this installs the compiler too), so this slow layer is cached when only app code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
# Then the code. tests/ and the dev group (pytest) are included so `make test` runs inside the same image.
COPY api_service/ api_service/
COPY tests/ tests/
RUN uv sync --frozen
# The generator (src/generator, the program-writing agent) so mode=generate works in this image, from the
# `generator` build context. Installed into the same venv after the lock-driven sync (uv sync would prune it):
# its own dependencies first, then the package without resolving deps, because the compiler it depends on is
# the one already installed from /compiler. Stays off until ENABLE_GENERATE=1 (api_service/settings.py).
COPY --from=generator pyproject.toml /generator/pyproject.toml
COPY --from=generator generator/ /generator/generator/
RUN uv pip install --python /app/.venv/bin/python "anthropic[vertex]>=2.3.0" "httpx>=0.28.1" \
    && uv pip install --python /app/.venv/bin/python --no-deps /generator
# Engine brickspec (the Qwen student, sampled over HTTP from src/model-deploy when QWEN_URL is set) compiles and
# scores every sample here: trainer.best_of_n (src/model-training; no torch needed for scoring) and
# model_evaluation.geometry (src/model-evaluation; numpy + matplotlib). Copied as source, not installed: both
# packages declare torch or the compiler as dependencies. BRICKEDUP_MODEL_TRAINING points the generator at the
# trainer, and the trainer finds model_evaluation beside it (/opt/model-evaluation).
COPY --from=model-training trainer/ /opt/model-training/trainer/
COPY --from=model-evaluation model_evaluation/ /opt/model-evaluation/model_evaluation/
RUN uv pip install --python /app/.venv/bin/python "numpy>=1.26" "matplotlib>=3.8"
ENV BRICKEDUP_MODEL_TRAINING=/opt/model-training
# Unprivileged user: the compiler runs user-submitted programs as code, so the process must not be root.
# /data is bind-mounted by compose; on Cloud Run it is the container's (in-memory) filesystem or a GCS volume.
RUN useradd --system --uid 10001 --home-dir /home/app --create-home app \
    && mkdir -p /data /tmp/brickedup-locks && chown -R app:app /data /tmp/brickedup-locks /app
# RAG: the generator retrieves building techniques from the LEGO-manual index (src/data-processor). The search
# code needs only chromadb and rank-bm25 (versions from data-processor's uv.lock), not the PDF/captioning stack.
# The index is built here from the committed captions, so it is the same locally, in CI and on Cloud Run, needs
# no API key and no ChromaDB server: CHROMA_PATH points the search at it (outside /data, which compose mounts).
# The embedding model (all-MiniLM-L6-v2, ONNX) is downloaded once into the app user's cache, so queries at
# runtime work offline.
COPY --from=data-processor pyproject.toml /data-processor/pyproject.toml
COPY --from=data-processor data_processor/ /data-processor/data_processor/
COPY --from=data-processor evidence/chunks-20261019-225024.jsonl /data-processor/chunks.jsonl
RUN uv pip install --python /app/.venv/bin/python "chromadb==1.5.9" "tokenizers==0.23.3" "rank-bm25==0.2.2" \
    && uv pip install --python /app/.venv/bin/python --no-deps /data-processor
# HOME pinned: Chroma looks for the embedding model under $HOME/.cache, and it is baked into /home/app.
ENV CHROMA_PATH=/app/rag/chroma HOME=/home/app
RUN HOME=/home/app /app/.venv/bin/python -c "from pathlib import Path; from data_processor import chunks, embed, store; \
n = embed.embed_records(chunks.read(Path('/data-processor/chunks.jsonl')), log=None); \
print(f'rag index: {n} chunks in {store.collection().count()} rows at {store.local_path()}')" \
    && chown -R app:app /app/rag /home/app
USER app
# The venv on PATH makes `api-service`, `compiler` and `pytest` plain commands.
# PORT: Cloud Run injects 8080; under compose it stays 8000 (the port mapping in docker-compose.yml).
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONUNBUFFERED=1 PORT=8000 LOG_FORMAT=json
EXPOSE 8000
# Docker's own healthcheck (compose defines the same). Cloud Run ignores HEALTHCHECK and uses the probes set in
# src/deployment/cloudrun/deploy.sh, on the same /health path.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.environ.get(\"PORT\", \"8000\")}/health', timeout=3)"
ENTRYPOINT ["api-service"]
