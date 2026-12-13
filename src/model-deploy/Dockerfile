# model-deploy container: the Qwen student server (FastAPI on $PORT, default 8080), CUDA torch.
# Build with compose (it supplies the `model-training` build context), or by hand from the repo root:
#   docker build --build-context model-training=src/model-training -t model-deploy src/model-deploy
# For GKE (x86_64): add --platform linux/amd64, or use src/model-deploy/build.sh (Cloud Build).
# No CUDA base image: the CUDA torch wheels (pyproject.toml) bring their own CUDA libraries, and the GPU node
# provides the driver. The image is ~5 GB; on a CPU node torch falls back to the CPU. The base weights
# (~3 GB) are not baked in either: they come from Hugging Face when the pod starts, the adapter from ADAPTER_URI.
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
# Dependencies first (torch is the slow layer), cached while only server code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra model --no-install-project
COPY model_deploy/ model_deploy/
RUN uv sync --frozen --no-dev --extra model
# The training code the server reuses (trainer.infer.load_model, trainer.best_of_n.sample_completions), not a copy
# of it: from the `model-training` build context. Only trainer/; its imports at load time are stdlib + torch stack.
COPY --from=model-training trainer/ /app/model-training/trainer/
RUN useradd --system --uid 10001 --home-dir /home/app --create-home app && chown -R app:app /app
USER app
# HF_HOME and MODEL_DIR on /tmp: the base weights and the adapter are downloaded there at startup (pod ephemeral storage).
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=8080 BRICKEDUP_MODEL_TRAINING=/app/model-training \
    HF_HOME=/tmp/hf MODEL_DIR=/tmp/models
EXPOSE 8080
ENTRYPOINT ["model-deploy"]
