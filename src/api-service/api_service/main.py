"""FastAPI app. `api-service` (or `uvicorn api_service.main:app`) serves it on $PORT (default 8000).

    GET  /                                        the page (static/index.html; its JS calls the routes below)
    GET  /health                                 liveness, polled by the compose healthcheck and Cloud Run's probes
    GET  /metrics                                Prometheus metrics (request counts, latency histograms, errors, predictions)
    GET  /api/v1/health                          readiness detail: node, engines, modes
    GET  /api/v1/models                          programs per engine, modes this deployment serves, limits
    POST /api/v1/predict                         {building | program | name+spec, engine, mode, target} -> model summary
    GET  /api/buildings                           (M2) the compiler's building catalogue (key, name, city)
    POST /api/generate                            (M2) {building, target, force} -> compile, validate, export -> summary
    GET  /api/runs                                every compiled building on disk (from each run's metrics.csv)
    GET  /api/outputs/{run_id}/{building}         summary of one compiled building
    GET  /api/outputs/{run_id}/{building}/{file}  model.json, validation.json, <b>.ldr or <b>-parts.csv
"""

import os
import shutil
import subprocess
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import catalog, observability as obs, outputs, predict as predict_mod, runner, settings
from .schemas import STEPPED_TOWER, ErrorResponse, ModelsResponse, PredictRequest, PredictResponse

STATIC = Path(__file__).parent / "static"

obs.configure_logging()

DESCRIPTION = """BrickedUp turns a building into a buildable LEGO model: a program (massing solids, or the Brick Studio
design language) is compiled to bricks, validated and exported as LDraw + a parts list.

**v1** (`/api/v1/*`) is the Milestone 3 API: `POST /api/v1/predict` builds a model from a catalogue key, from
program source you send, or (when enabled) from a building name via the LLM generator. The M2 routes
(`/api/generate`, `/api/buildings`, ...) still work and back the web page. Full guide with curl examples:
`src/api-service/docs/API.md`."""

app = FastAPI(title="BrickedUp", version="1.0.0", description=DESCRIPTION)
app.add_middleware(obs.ObservabilityMiddleware)
# The frontend is a separate service (src/frontend-app), so the browser calls this API from another origin. Only the
# origins in ALLOWED_ORIGINS may; added last so it runs first and answers preflight (OPTIONS) requests itself.
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins(), allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "X-Request-ID"], expose_headers=["X-Request-ID"])
app.mount("/static", StaticFiles(directory=STATIC), name="static")

ERRORS = {code: {"model": ErrorResponse, "description": text} for code, text in {
    404: "unknown building key for this engine",
    413: "program source over PROGRAM_MAX_BYTES (or body over MAX_BODY_BYTES)",
    422: "invalid request, or the submitted program failed to compile (detail.log has the compiler output)",
    500: "a catalogue building failed to compile (a server bug)",
    501: "engine or mode not available in this build (studio engine not installed, generator disabled or missing)",
    502: "the generator failed or wrote a program that does not compile",
    504: "compiler or generator timed out",
}.items()}


class GenerateRequest(BaseModel):
    building: str
    # 60..20000 is the range massing.js clamps to; 1500 is the Milestone 1 benchmark budget.
    target: int = Field(1500, ge=60, le=20000)
    force: bool = False


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health", tags=["ops"])
def health() -> dict:
    return {"status": "ok"}


@app.get("/metrics", tags=["ops"], response_class=Response, responses={200: {"content": {"text/plain": {}}, "description": "Prometheus text format"}})
def metrics() -> Response:
    body, content_type = obs.metrics_payload()
    return Response(body, media_type=content_type)


@app.get("/api/v1/health", tags=["ops"])
def health_detail() -> dict:
    node = shutil.which("node")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10).stdout.strip() if node else None
    gen_ok, gen_reason = predict_mod.generator_status()
    return {"status": "ok" if node else "degraded", "node": version, "data_dir": str(settings.data_dir()),
            "engines": {e: runner.supports_engine(e) for e in ("massing", "studio", "brickspec")}, "generate": gen_ok, "generate_reason": gen_reason,
            "revision": os.environ.get("K_REVISION"), "service": os.environ.get("K_SERVICE")}


@app.get("/api/v1/models", tags=["v1"], response_model=ModelsResponse)
def models() -> dict:
    """Every program each engine can build by key (mode=catalogue), and which modes this deployment serves."""
    engines = {}
    for engine in ("massing", "studio"):
        ok = runner.supports_engine(engine)
        engines[engine] = {"available": ok, "reason": None if ok else f"the installed compiler has no --engine {engine}",
                           "programs": list(catalog.programs(engine)) if ok else []}
    gen_ok, _ = predict_mod.generator_status()
    return {"engines": engines, "modes": {"catalogue": True, "program": True, "generate": gen_ok},
            "limits": {"program_max_bytes": settings.program_max_bytes(), "program_timeout_s": settings.program_timeout(),
                       "target_min": 60, "target_max": 20000}}


PREDICT_EXAMPLES = {
    "catalogue": {"summary": "A catalogue building (massing engine)", "value": {"building": "washington", "engine": "massing", "target": 1500}},
    "studio": {"summary": "A catalogue building (studio engine)", "value": {"building": "lowell", "engine": "studio", "target": 3000}},
    "program": {"summary": "Your own massing program", "value": {"mode": "program", "engine": "massing", "name": "stepped-tower",
                                                                  "program": STEPPED_TOWER, "target": 600}},
    "generate": {"summary": "LLM generator (needs ENABLE_GENERATE=1)", "value": {"mode": "generate", "engine": "studio", "name": "Lowell House",
                                                                                 "spec": {"city": "Cambridge", "height_m": 45}}},
    "brickspec": {"summary": "Student agent: BrickSpec best-of-N + repair (+ teacher) (needs ENABLE_GENERATE=1)",
                  "value": {"mode": "generate", "engine": "brickspec", "name": "Empire State Building", "target": 600,
                            "spec": {"city": "New York", "height_m": 443, "footprint_m": [[0, 0], [129, 0], [129, 57], [0, 57]]},
                            "agent": {"n": 8, "repair_rounds": 2, "fallback": "none"}}},
}


# A plain `def`: FastAPI runs it in its threadpool, so a few seconds of compiling does not block other requests.
@app.post("/api/v1/predict", tags=["v1"], response_model=PredictResponse, responses=ERRORS)
def predict(req: PredictRequest = Body(openapi_examples=PREDICT_EXAMPLES)) -> dict:
    """Build one brick model and return its summary: pieces, validator score and validity, studio's liveliness
    metrics, and URLs of model.json, validation.json, the .ldr and the parts CSV.

    Program source (mode=program, and what the generator writes) is JavaScript and is executed by the compiler's
    Node process, with a timeout, size limit, scrubbed environment and heap/CPU caps, inside this container.
    """
    try:
        return predict_mod.predict(req)
    except predict_mod.PredictError as e:
        obs.PREDICTIONS.labels(req.engine, req.mode, e.outcome).inc()
        obs.log.warning("prediction failed", extra={"event": "prediction_failed", "engine": req.engine, "mode": req.mode, "status": e.status,
                                                    "error": e.detail if isinstance(e.detail, str) else e.detail.get("error")})
        return JSONResponse({"detail": e.detail}, status_code=e.status)
    except outputs.BadPath as e:
        raise HTTPException(400, str(e)) from e


# ---------------------------------------------------------------- M2 routes (unchanged behaviour)

@app.get("/api/buildings", tags=["m2"])
def buildings() -> list[dict]:
    return list(catalog.buildings())


@app.post("/api/generate", tags=["m2"])
def generate(req: GenerateRequest) -> dict:
    if req.building not in catalog.keys():
        raise HTTPException(404, f"unknown building {req.building!r}")
    try:
        result = runner.generate(req.building, req.target, force=req.force)
    except runner.CompileError as e:
        raise HTTPException(500, {"error": str(e), "log": e.log}) from e
    return {**outputs.summary(result.run_id, result.building), "cached": result.cached, "log": result.log}


@app.get("/api/runs", tags=["m2"])
def runs() -> list[dict]:
    return outputs.runs()


@app.get("/api/outputs/{run_id}/{building}", tags=["outputs"])
def output_summary(run_id: str, building: str) -> dict:
    try:
        if not outputs.is_complete(run_id, building):
            raise HTTPException(404, "no compiled output here")
        return outputs.summary(run_id, building)
    except outputs.BadPath as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/outputs/{run_id}/{building}/{name}", tags=["outputs"])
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

    # $PORT: Cloud Run sets it (8080). Compose leaves it unset, so 8000, and API_PORT in .env only changes the host
    # side of the port mapping. log_config=None keeps uvicorn from replacing our JSON logging.
    uvicorn.run(app, host=os.environ.get("API_HOST", "0.0.0.0"), port=settings.port(), log_config=None, access_log=False,
                proxy_headers=True, forwarded_allow_ips="*")
