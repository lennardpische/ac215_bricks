# Data-processor container: uv-managed Python that renders LEGO manual pages, captions the
# build steps with Claude, and embeds them into ChromaDB.
# Same shape as src/data-collector/Dockerfile.
FROM python:3.12-slim-bookworm
# uv binary, copied from its official image. Pinned so builds are reproducible.
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# Dependencies first, so this slow layer is cached when only code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
# Bake the embedding model into the image. Chroma downloads all-MiniLM-L6-v2 (90 MB of ONNX)
# on first use and caches it under $HOME; containers run with --rm, so without this every
# `make embed` would download it again. Writing one throwaway document is what triggers it.
RUN /app/.venv/bin/python -c "import chromadb; c = chromadb.EphemeralClient(); \
    c.create_collection('warmup').add(ids=['1'], documents=['warm the embedding model'])"
# Then the code. tests/ is included so `make test` runs inside the same image.
COPY data_processor/ data_processor/
COPY tests/ tests/
RUN uv sync --frozen
# /data is bind-mounted by compose. The Anthropic key arrives at runtime via env_file, never
# in the image. CHROMA_HOST is set by compose, which switches store.py to the HTTP client.
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data PYTHONUNBUFFERED=1
ENTRYPOINT ["data-processor"]
CMD ["--help"]
