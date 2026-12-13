"""The Qwen student over HTTP: base model + LoRA adapter, loaded once, sampled per request.

    GET  /health    {"ok": true, "base", "adapter_run", "device"} once the model is loaded; 503 while it loads
    POST /v1/spec   {"prompt", "n", "max_new_tokens"[, "temperature", "top_p"]} -> {"samples": [...], "seconds"}

The generator (src/generator, engine brickspec) builds the prompt, compiles and scores the samples, and runs the
repair rounds; this server only samples. It reuses the training code instead of copying it:
`trainer.infer.load_model` (base + adapter, device pick) and `trainer.best_of_n.sample_completions` (the chat
template the adapter was trained with), from src/model-training.

Configuration (environment variables):
    ADAPTER_URI      gs://BUCKET/.../<run>/adapter (downloaded at startup, run_card.json beside it too) or a local
                     adapter folder. Unset: the bare base model (needs BASE_MODEL)
    BASE_MODEL       Hugging Face id of the base model (default: the run card's config.base_model)
    DEVICE           auto (default: cuda, then mps, then cpu), cpu, cuda
    DTYPE            auto (default: bf16 on cuda, fp32 elsewhere), fp32, bf16, fp16 (T4: no native bf16)
    MODEL_DIR        where a gs:// adapter is downloaded (default /tmp/models)
    MAX_NEW_TOKENS   default and upper bound of max_new_tokens per request (default 384)
    TORCH_THREADS    torch's CPU threads (default: torch's own pick). Set it to the pod's CPU request: torch
                     otherwise counts the node's cores and its threads fight over the few the pod has
    PORT             default 8080
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Protocol

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

log = logging.getLogger("model_deploy")


def max_new_tokens() -> int:
    return int(os.environ.get("MAX_NEW_TOKENS", "384"))


def import_trainer():
    """(trainer.best_of_n, trainer.infer). Installed package first, then $BRICKEDUP_MODEL_TRAINING or the sibling
    src/model-training folder (the image copies it to /app/model-training)."""
    try:
        from trainer import best_of_n, infer  # type: ignore
    except ImportError:
        root = Path(os.environ.get("BRICKEDUP_MODEL_TRAINING") or Path(__file__).resolve().parents[2] / "model-training")
        sys.path.insert(0, str(root))
        from trainer import best_of_n, infer  # type: ignore
    return best_of_n, infer


def download_adapter(uri: str, dest: Path) -> Path:
    """gs://BUCKET/PREFIX/<run>/adapter -> DEST/<run>/adapter, plus <run>/run_card.json when it exists (it names
    the base model). Credentials: Workload Identity on GKE, application-default credentials on a laptop."""
    from google.cloud import storage

    bucket_name, _, prefix = uri.removeprefix("gs://").partition("/")
    prefix = prefix.rstrip("/")
    run_dir = dest / Path(prefix).parent.name
    adapter = run_dir / Path(prefix).name
    bucket = storage.Client().bucket(bucket_name)
    n = 0
    for blob in bucket.list_blobs(prefix=prefix + "/"):
        rel = blob.name[len(prefix) + 1:]
        if not rel or rel.endswith("/"):
            continue
        (adapter / rel).parent.mkdir(parents=True, exist_ok=True)
        blob.download_to_filename(str(adapter / rel))
        n += 1
    if n == 0:
        raise FileNotFoundError(f"no adapter files under {uri}")
    card = bucket.blob(f"{str(Path(prefix).parent)}/run_card.json")
    if card.exists():
        card.download_to_filename(str(run_dir / "run_card.json"))
    log.info("downloaded %d adapter files from %s to %s", n, uri, adapter)
    return adapter


def run_name(adapter: Path | None) -> str | None:
    """The training run the adapter came from: the run card's run_name, else the folder above adapter/."""
    if adapter is None:
        return None
    for p in (adapter / "run_card.json", adapter.parent / "run_card.json"):
        if p.exists():
            return json.loads(p.read_text())["config"].get("run_name") or adapter.parent.name
    return adapter.parent.name


class Model(Protocol):
    info: dict          # {"base", "adapter_run", "device"}, what /health reports
    def sample(self, prompt: str, n: int, max_new_tokens: int, temperature: float, top_p: float) -> list[str]: ...


class QwenModel:
    def __init__(self, adapter_uri: str | None = None, base: str | None = None, device: str = "auto", dtype: str = "auto"):
        import torch

        if os.environ.get("TORCH_THREADS"):
            torch.set_num_threads(int(os.environ["TORCH_THREADS"]))
        self.bon, infer = import_trainer()
        adapter = None
        if adapter_uri:
            adapter = (download_adapter(adapter_uri, Path(os.environ.get("MODEL_DIR", "/tmp/models")))
                       if adapter_uri.startswith("gs://") else Path(adapter_uri))
        t = time.monotonic()
        model, self.tok = infer.load_model(adapter, base, device, dtype)
        # Folding the LoRA weights into the base layers once makes every forward pass a plain one: on CPU the
        # separate adapter matmuls are a noticeable share of the sampling time.
        self.model = model.merge_and_unload() if hasattr(model, "merge_and_unload") else model
        self.info = {"base": self.model.config.name_or_path, "adapter_run": run_name(adapter), "device": str(self.model.device)}
        log.info("model loaded in %.0f s: %s", time.monotonic() - t, self.info)

    def sample(self, prompt: str, n: int, max_new_tokens: int, temperature: float, top_p: float) -> list[str]:
        return self.bon.sample_completions(self.model, self.tok, [prompt], n=n, temperature=temperature, top_p=top_p,
                                           max_new_tokens=max_new_tokens, batch_size=1)[0]


def load_from_env() -> Model:
    return QwenModel(os.environ.get("ADAPTER_URI") or None, os.environ.get("BASE_MODEL") or None,
                     os.environ.get("DEVICE", "auto"), os.environ.get("DTYPE", "auto"))


class SpecRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=20000, description="the student prompt, built by the generator")
    n: int = Field(4, ge=1, le=16, description="samples to return")
    max_new_tokens: int | None = Field(None, ge=16, description="per sample; default and cap MAX_NEW_TOKENS")
    temperature: float = Field(0.8, gt=0, le=2)
    top_p: float = Field(0.95, gt=0, le=1)


def make_app(loader: Callable[[], Model] = load_from_env) -> FastAPI:
    state: dict = {"model": None, "error": None}
    # One generate at a time: they would only share the same cores, and two at once can double the memory peak.
    lock = threading.Lock()

    def load():
        try:
            state["model"] = loader()
        except Exception as e:      # reported by /health, so the pod never turns ready with no model
            log.exception("model load failed")
            state["error"] = f"{type(e).__name__}: {e}"

    @asynccontextmanager
    async def lifespan(app):
        # Loading takes minutes (base weights from Hugging Face, the adapter from the bucket); in a thread, so /health
        # answers 503 meanwhile instead of the port being closed.
        threading.Thread(target=load, daemon=True).start()
        yield

    app = FastAPI(title="BrickedUp Qwen student", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    def health():
        m = state["model"]
        if m is None:
            return JSONResponse({"ok": False, "loading": state["error"] is None, "error": state["error"]}, status_code=503)
        return {"ok": True, **m.info}

    @app.post("/v1/spec")
    def spec(req: SpecRequest):
        m = state["model"]
        if m is None:
            raise HTTPException(503, state["error"] or "model is still loading")
        cap = max_new_tokens()
        with lock:
            t = time.monotonic()
            samples = m.sample(req.prompt, req.n, min(req.max_new_tokens or cap, cap), req.temperature, req.top_p)
        seconds = round(time.monotonic() - t, 2)
        log.info("sampled n=%d in %.1f s", req.n, seconds)
        return {"samples": samples, "seconds": seconds}

    return app


def run() -> None:
    import uvicorn

    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for name in ("httpx", "httpx2"):     # one line per Hugging Face file request at startup otherwise
        logging.getLogger(name).setLevel(logging.WARNING)
    uvicorn.run(make_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
