# ml-workflow container: compiles and submits the Vertex AI pipeline (`ml-workflow compile|run`), and is the base
# image of the pipeline's two small Python steps (deploy-gate, mark-candidate), which import ml_workflow.gate.
# Same shape as src/data-collector/Dockerfile.
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
COPY ml_workflow/ ml_workflow/
COPY tests/ tests/
COPY pipeline.yaml README.md ./
RUN uv sync --frozen
# .venv first on PATH: the KFP lightweight components run `python3 -m kfp.dsl.executor_main`, which must find
# kfp and ml_workflow here (they are compiled with install_kfp_package=False, so nothing is pip-installed at run time).
# GCP credentials arrive at run time (a mounted key or the pipeline's service account), never in the image.
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
ENTRYPOINT ["ml-workflow"]
CMD ["--help"]
