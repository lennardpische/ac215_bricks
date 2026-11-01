# BrickedUp trainer image for Vertex AI custom training (workstream G). Written, NOT built on this machine.
#
#   Build for x86_64 (Vertex GPUs are linux/amd64; this Mac is arm64), from the repo's src/ folder so the
#   compiler JS can be copied in for --compile-samples:
#     gcloud builds submit src --config src/model-training/vertex/cloudbuild.yaml
#   or: docker buildx build --platform linux/amd64 -f src/model-training/Dockerfile -t $IMAGE --push src
#
# Base: NVIDIA CUDA 12.4 runtime (Ubuntu 22.04). torch's PyPI wheels for Linux bundle their own CUDA 12 libraries
# (nvidia-* wheels in uv.lock), so the base only has to provide glibc + a driver-compatible CUDA runtime; Vertex
# supplies the driver. bitsandbytes (QLoRA) comes from the `cuda` extra.
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_INSTALL_DIR=/opt/python \
    HF_HOME=/tmp/hf \
    DATA_DIR=/gcs/brickedup-data/data \
    COMPILER_DIR=/app/compiler

# node: only for --compile-samples (generated programs are compiled + validated by the real compiler)
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.10.0 /uv /uvx /usr/local/bin/

WORKDIR /app/model-training
# dependency layer first (cached unless the lock changes)
COPY model-training/pyproject.toml model-training/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --extra cuda --extra gcs
COPY model-training/trainer ./trainer
COPY model-training/configs ./configs
# workstream F: when data_builder/ joins [tool.hatch] packages, add: COPY model-training/data_builder ./data_builder
RUN uv sync --frozen --no-dev --extra cuda --extra gcs
COPY compiler/js /app/compiler/js

ENV PATH="/app/model-training/.venv/bin:$PATH"
# Vertex / the pipeline pass args after the entrypoint, e.g.
#   train --dataset v1 --run-name qwen15-r16-v1 --config configs/vertex-l4-qwen1.5b.json
ENTRYPOINT ["trainer"]
CMD ["--help"]
