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

    # Always 8000 inside the container; API_PORT in .env only changes the host side of the compose port mapping.
    uvicorn.run(app, host=os.environ.get("API_HOST", "0.0.0.0"), port=8000)
