# Data-collector container: uv-managed Python that scrapes sources into /data/raw/<snapshot-id>/.
# Same shape as src/compiler/Dockerfile, minus Node.
FROM python:3.12-slim-bookworm
# uv binary, copied from its official image. Pinned so builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# Dependencies first, so this slow layer is cached when only code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
# Then the code. seeds/ holds the committed OMR index; tests/ is included so `make test-collector` runs here.
COPY data_collector/ data_collector/
COPY seeds/ seeds/
COPY tests/ tests/
RUN uv sync --frozen
# /data is bind-mounted by compose; GCP credentials arrive at runtime (/secrets mount or the VM's service
# account), never in the image.
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONUNBUFFERED=1
ENTRYPOINT ["data-collector"]
CMD ["--help"]
