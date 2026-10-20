# api-service container: FastAPI + the static page, with Node and the compiler inside so Generate can run
# `compiler pipeline` itself. Same shape as src/compiler/Dockerfile.
# Build with compose (it supplies the `compiler` build context), or by hand from the repo root:
#   docker build --build-context compiler=src/compiler -t api-service src/api-service
FROM python:3.12-slim-bookworm
# uv binary, copied from its official image. Pinned so builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
# Node for the compiler (js/core.js, js/massing.js need Node 18+, no npm packages).
RUN apt-get update && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# The compiler, from the `compiler` build context (src/compiler). At /compiler, so pyproject's `../compiler`
# path dependency resolves from /app exactly as it does from src/api-service on a laptop. Only what it needs
# to run: its pyproject, the Python CLI and the JS.
COPY --from=compiler pyproject.toml /compiler/pyproject.toml
COPY --from=compiler compiler/ /compiler/compiler/
COPY --from=compiler js/ /compiler/js/
WORKDIR /app
# Dependencies first (this installs the compiler too), so this slow layer is cached when only app code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
# Then the code. tests/ is included so `make test` runs inside the same image.
COPY api_service/ api_service/
COPY tests/ tests/
RUN uv sync --frozen
# The venv on PATH makes `api-service`, `compiler` and `pytest` plain commands. /data is bind-mounted by compose.
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONUNBUFFERED=1
EXPOSE 8000
ENTRYPOINT ["api-service"]
