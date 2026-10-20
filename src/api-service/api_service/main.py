"""FastAPI app. `api-service` (or `uvicorn api_service.main:app`) serves it on :8000.

    GET  /                                        the page (static/index.html; its JS calls the routes below)
    GET  /health                                 liveness, polled by the compose healthcheck
    GET  /api/buildings                           the compiler's building catalogue (key, name, city)
    POST /api/generate                            {building, target, force} -> compile, validate, export -> summary
    GET  /api/runs                                every compiled building on disk (from each run's metrics.csv)
    GET  /api/outputs/{run_id}/{building}         summary of one compiled building
    GET  /api/outputs/{run_id}/{building}/{file}  model.json, validation.json, <b>.ldr or <b>-parts.csv
"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import catalog, outputs, runner

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="BrickedUp", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class GenerateRequest(BaseModel):
    building: str
    # 60..20000 is the range massing.js clamps to; 1500 is the Milestone 1 benchmark budget.
    target: int = Field(1500, ge=60, le=20000)
    force: bool = False


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/buildings")
def buildings() -> list[dict]:
    return list(catalog.buildings())


# A plain `def`: FastAPI runs it in its threadpool, so a few seconds of compiling does not block other requests.
@app.post("/api/generate")
def generate(req: GenerateRequest) -> dict:
    if req.building not in catalog.keys():
        raise HTTPException(404, f"unknown building {req.building!r}")
    try:
        result = runner.generate(req.building, req.target, force=req.force)
    except runner.CompileError as e:
        raise HTTPException(500, {"error": str(e), "log": e.log}) from e
    return {**outputs.summary(result.run_id, result.building), "cached": result.cached, "log": result.log}


@app.get("/api/runs")
def runs() -> list[dict]:
    return outputs.runs()


@app.get("/api/outputs/{run_id}/{building}")
def output_summary(run_id: str, building: str) -> dict:
    try:
        if not outputs.is_complete(run_id, building):
            raise HTTPException(404, "no compiled output here")
        return outputs.summary(run_id, building)
    except outputs.BadPath as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/outputs/{run_id}/{building}/{name}")
def output_file(run_id: str, building: str, name: str) -> FileResponse:
    try:
        path = outputs.file_path(run_id, building, name)
    except outputs.BadPath as e:
        raise HTTPException(400, str(e)) from e
    if not path.is_file():
        raise HTTPException(404, "no such file")
    # .ldr and .csv download as files; the JSON is fetched by the page's viewer.
    download = name.endswith((".ldr", ".csv"))
    return FileResponse(path, filename=name if download else None, media_type="text/plain" if download else "application/json")


def run() -> None:
    import uvicorn

    # Always 8000 inside the container; API_PORT in .env only changes the host side of the compose port mapping.
    uvicorn.run(app, host=os.environ.get("API_HOST", "0.0.0.0"), port=8000)
