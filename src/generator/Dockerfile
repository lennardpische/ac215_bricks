# generator container: the program-writing agent, with Node and the compiler inside so it can compile every
# candidate program itself (`python -m compiler.cli pipeline --program ...`). Same shape as src/api-service/Dockerfile.
# Build by hand from the repo root (compose would supply the `compiler` build context the same way):
#   docker build --build-context compiler=src/compiler -t generator src/generator
FROM python:3.12-slim-bookworm
# uv binary, copied from its official image. Pinned so builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
# Node for the compiler (js/core.js, js/massing.js need Node 18+, no npm packages).
RUN apt-get update && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# The whole compiler context (its .dockerignore drops .venv and caches), at /compiler so pyproject's `../compiler`
# path dependency resolves from /app as it does on a laptop. Whole, not file by file: it brings studio/
# (LANGUAGE.md, programs/; workstream A and B) when that folder exists, and the build does not fail when it does not.
COPY --from=compiler . /compiler/
WORKDIR /app
# Dependencies first (this installs the compiler too), so this slow layer is cached when only agent code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
# Then the code. tests/ is included so `pytest` runs inside the same image.
COPY generator/ generator/
COPY tests/ tests/
RUN uv sync --frozen
# The venv on PATH makes `generator`, `compiler` and `pytest` plain commands. /data is bind-mounted.
# Claude: on Vertex AI with Google credentials when ANTHROPIC_VERTEX_PROJECT_ID is set (deployments), else
# ANTHROPIC_API_KEY from the environment at run time (never baked in).
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONUNBUFFERED=1
ENTRYPOINT ["generator"]
CMD ["--help"]
