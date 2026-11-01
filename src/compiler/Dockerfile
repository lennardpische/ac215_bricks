# Compiler container: a uv-managed Python shell around the Node compiler in js/.
# Every line explained in M2_PLAN_LENNY_EXPLAINED.md 4.1.
FROM python:3.12-slim-bookworm
# uv binary, copied from its official image. Pinned so builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
# Node for the compiler (js/core.js, js/massing.js need Node 18+, no npm packages). Package cache removed to keep the image small.
RUN apt-get update && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# Dependencies first, so this slow layer is cached when only code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
# Then the code. tests/ is included so `make test` runs inside the same image.
COPY compiler/ compiler/
COPY js/ js/
# Engine 2 (--engine studio): the vendored Brick Studio engine, its programs and language reference.
COPY studio/ studio/
COPY tests/ tests/
RUN uv sync --frozen
# The venv on PATH makes `compiler` and `pytest` plain commands. /data is bind-mounted by compose.
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data
ENTRYPOINT ["compiler"]
CMD ["--help"]
