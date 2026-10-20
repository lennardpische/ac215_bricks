"""FastAPI app. `api-service` (or `uvicorn api_service.main:app`) serves it on :8000.

    GET /health    liveness, polled by the compose healthcheck
"""

import os

from fastapi import FastAPI

app = FastAPI(title="BrickedUp", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


def run() -> None:
    import uvicorn

    uvicorn.run(app, host=os.environ.get("API_HOST", "0.0.0.0"), port=int(os.environ.get("API_PORT", "8000")))
