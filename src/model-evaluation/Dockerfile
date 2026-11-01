# model-evaluation container: the benchmark harness. Node + the compiler inside, because every program is compiled
# by `compiler pipeline` (subprocess) before it is scored. Same shape as src/api-service/Dockerfile.
# Build with compose (it supplies the `compiler` build context), or by hand from the repo root:
#   docker build --build-context compiler=src/compiler -t model-evaluation src/model-evaluation
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
RUN apt-get update && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy MPLBACKEND=Agg
# The compiler at /compiler so pyproject's `../compiler` path dependency resolves from /app as on a laptop.
COPY --from=compiler pyproject.toml /compiler/pyproject.toml
COPY --from=compiler compiler/ /compiler/compiler/
COPY --from=compiler js/ /compiler/js/
COPY --from=compiler studio/ /compiler/studio/
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --extra wandb
COPY model_evaluation/ model_evaluation/
COPY specs/ specs/
COPY programs/ programs/
COPY tests/ tests/
RUN uv sync --frozen --extra wandb
# WANDB_MODE=offline: runs log locally under ./wandb with no key; `wandb sync` uploads later.
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONUNBUFFERED=1 WANDB_MODE=offline
ENTRYPOINT ["model-evaluation"]
