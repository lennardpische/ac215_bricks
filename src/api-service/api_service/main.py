"""FastAPI app. `api-service` (or `uvicorn api_service.main:app`) serves it on $PORT (default 8000).

    GET  /                                        where things are: the docs, the health check, the frontend
    GET  /health                                 liveness, polled by the compose healthcheck and Cloud Run's probes
    GET  /metrics                                Prometheus metrics (request counts, latency histograms, errors, predictions)
    GET  /api/v1/health                          readiness detail: node, engines, modes
    GET  /api/v1/models                          programs per engine, modes this deployment serves, limits
    POST /api/v1/predict                         {building | program | name+spec, engine, mode, target} -> model summary
    POST /api/v1/jobs                            start a generation (mode=generate) in the background -> 202 + job
    GET  /api/v1/jobs/{id}                       job status and stage; the /predict body when it succeeds
    DELETE /api/v1/jobs/{id}                     cancel a queued or running job
    GET  /api/v1/limits                          generations the caller has left today, per generator (claude, qwen)
    GET  /api/buildings                           (M2, hidden from /docs) the compiler's building catalogue (key, name, city)
    POST /api/generate                            (M2, hidden from /docs) {building, target, force} -> compile, validate, export -> summary
    GET  /api/runs                                (M2, hidden from /docs) every compiled building on disk (from each run's metrics.csv)
    GET  /api/outputs/{run_id}/{building}         summary of one compiled building
    GET  /api/outputs/{run_id}/{building}/{file}  model.json, validation.json, <b>.ldr or <b>-parts.csv
"""

import os
import shutil
import subprocess
from pathlib import Path

from fastapi import Body, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import catalog, jobs, limits, observability as obs, outputs, predict as predict_mod, runner, settings
from .schemas import (STEPPED_TOWER, ErrorResponse, JobResponse, LimitExceededResponse, LimitsResponse, ModelsResponse, PredictRequest,
                      PredictResponse)

obs.configure_logging()

DESCRIPTION = """BrickedUp turns a building into a buildable LEGO model: a program (massing solids, or the Brick Studio
design language) is compiled to bricks, validated and exported as LDraw + a parts list.

**v1** (`/api/v1/*`): `POST /api/v1/predict` builds a model from a catalogue key, from program source you send, or
(when enabled) from a building name via the LLM generator. Generating takes tens of seconds, so the browser uses
`POST /api/v1/jobs` instead and polls `GET /api/v1/jobs/{id}`. The M2 routes (`/api/generate`, `/api/buildings`, ...)
still work. Full guide with curl examples: `src/api-service/docs/API.md`."""

app = FastAPI(title="BrickedUp", version="1.0.0", description=DESCRIPTION)
app.add_middleware(obs.ObservabilityMiddleware)
# The frontend is a separate service (src/frontend-app), so the browser calls this API from another origin. Only the
# origins in ALLOWED_ORIGINS may; added last so it runs first and answers preflight (OPTIONS) requests itself.
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins(), allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Content-Type", "X-Request-ID", "X-User-Id"], expose_headers=["X-Request-ID", "Retry-After"])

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


COMING_SOON = Path(__file__).parent / "static" / "coming-soon.html"


@app.get("/", include_in_schema=False, response_model=None)
def index(request: Request) -> dict | FileResponse:
    """The app is src/frontend-app. A browser gets a "work in progress" page; anything else gets pointers as JSON."""
    if "text/html" in request.headers.get("accept", ""):
        return FileResponse(COMING_SOON, media_type="text/html")
    origins = settings.allowed_origins()
    return {"service": "BrickedUp API", "docs": "/docs", "openapi": "/openapi.json", "health": "/health",
            "frontend": origins[0] if origins else None}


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
            "state": jobs.store.backend.kind,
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


USER_HEADER = Header(None, alias="X-User-Id", description="anonymous user id the frontend keeps in localStorage (8-64 characters of "
                     "A-Z a-z 0-9 _ -); the daily generation limits count against it. Without it, the client IP is used")

LIMIT_ERRORS = {
    400: {"model": ErrorResponse, "description": "malformed X-User-Id"},
    429: {"model": LimitExceededResponse, "description": "a daily generation limit is used up (header Retry-After), or the job queue is full"},
    503: {"model": ErrorResponse, "description": "the job store or the usage counters (Redis) are unreachable"},
}


def _limit_error(e: limits.LimitError) -> JSONResponse:
    return JSONResponse(e.body, status_code=e.status, headers=e.headers)


# A plain `def`: FastAPI runs it in its threadpool, so a few seconds of compiling does not block other requests.
@app.post("/api/v1/predict", tags=["v1"], response_model=PredictResponse, responses={**ERRORS, **LIMIT_ERRORS})
def predict(request: Request, req: PredictRequest = Body(openapi_examples=PREDICT_EXAMPLES), x_user_id: str | None = USER_HEADER) -> dict:
    """Build one brick model and return its summary: pieces, validator score and validity, studio's liveliness
    metrics, and URLs of model.json, validation.json, the .ldr and the parts CSV.

    Program source (mode=program, and what the generator writes) is JavaScript and is executed by the compiler's
    Node process, with a timeout, size limit, scrubbed environment and heap/CPU caps, inside this container.
    mode=generate counts against the caller's daily limit (see GET /api/v1/limits) once generate is known to be on.
    """
    try:
        if req.mode == "generate" and predict_mod.generator_status()[0] and runner.supports_engine(req.engine):
            user, _ = limits.resolve_user(request)
            limits.limiter.reserve(user, limits.generator_for(req))
    except limits.LimitError as e:
        return _limit_error(e)
    try:
        return predict_mod.predict(req)
    except predict_mod.PredictError as e:
        obs.PREDICTIONS.labels(req.engine, req.mode, e.outcome).inc()
        obs.log.warning("prediction failed", extra={"event": "prediction_failed", "engine": req.engine, "mode": req.mode, "status": e.status,
                                                    "error": e.detail if isinstance(e.detail, str) else e.detail.get("error")})
        return JSONResponse({"detail": e.detail}, status_code=e.status)
    except outputs.BadPath as e:
        raise HTTPException(400, str(e)) from e


JOB_ERRORS = {code: {"model": ErrorResponse, "description": text} for code, text in {
    404: "unknown job id (never existed, or finished more than JOBS_TTL_S ago)",
    409: "the job already finished (DELETE only)",
    422: "invalid request, or a mode other than generate",
    501: "generate is off on this deployment, the generator is not installed, or the engine is not in this build",
}.items()} | {**LIMIT_ERRORS, 429: {"model": LimitExceededResponse, "description": "a daily generation limit is used up (body as shown, "
                                    "header Retry-After), or too many jobs queued or running (JOBS_MAX_RUNNING + JOBS_MAX_QUEUED; body {detail})"}}


def _job_error(e: jobs.JobError) -> JSONResponse:
    return JSONResponse({"detail": e.detail}, status_code=e.status)


@app.post("/api/v1/jobs", tags=["v1"], status_code=202, response_model=JobResponse, responses=JOB_ERRORS)
def start_job(request: Request, req: PredictRequest = Body(openapi_examples={k: PREDICT_EXAMPLES[k] for k in ("generate", "brickspec")}),
              x_user_id: str | None = USER_HEADER):
    """Start generating a building in the background and return at once. Poll `GET /api/v1/jobs/{id}` until
    `status` is `succeeded` (then `result` is the /predict body), `failed` (then `error` is `{status, detail}`) or
    `cancelled`. Validation and the "is generate on" check happen here, so those errors come back immediately.
    An accepted job counts against the caller's daily limit for its generator (a job cancelled before it starts
    gives it back); over the limit is a 429 with Retry-After."""
    try:
        user, _ = limits.resolve_user(request)
        job = jobs.store.submit(req, user=user)
    except jobs.JobError as e:
        return _job_error(e)
    except limits.LimitError as e:
        return _limit_error(e)
    return JSONResponse(job, status_code=202, headers={"Location": f"/api/v1/jobs/{job['id']}"})


@app.get("/api/v1/jobs/{job_id}", tags=["v1"], response_model=JobResponse, responses=JOB_ERRORS)
def get_job(job_id: str):
    """A job's status (`queued`, `running`, `succeeded`, `failed`, `cancelled`), stage while running (`generating`
    or `compiling`), elapsed seconds, and the result or error once it is final."""
    try:
        return jobs.store.get(job_id)
    except jobs.JobError as e:
        return _job_error(e)


@app.delete("/api/v1/jobs/{job_id}", tags=["v1"], response_model=JobResponse, responses=JOB_ERRORS)
def cancel_job(job_id: str):
    """Cancel a queued or running job: its generator or compiler subprocess is killed and it ends `cancelled`."""
    try:
        return jobs.store.cancel(job_id)
    except jobs.JobError as e:
        return _job_error(e)


@app.get("/api/v1/limits", tags=["v1"], response_model=LimitsResponse, responses=LIMIT_ERRORS)
def get_limits(request: Request, x_user_id: str | None = USER_HEADER):
    """How many generations the caller can still start today, per generator, so the frontend can show it before
    Generate. The caller is X-User-Id, or the client IP without it. Counts reset at UTC midnight (reset_at)."""
    try:
        user, source = limits.resolve_user(request)
        return {**limits.limiter.remaining(user), "user_source": source}
    except limits.LimitError as e:
        return _limit_error(e)


# ---------------------------------------------------------------- M2 routes (unchanged behaviour)

@app.get("/api/buildings", tags=["m2"], include_in_schema=False)
def buildings() -> list[dict]:
    return list(catalog.buildings())


@app.post("/api/generate", tags=["m2"], include_in_schema=False)
def generate(req: GenerateRequest) -> dict:
    if req.building not in catalog.keys():
        raise HTTPException(404, f"unknown building {req.building!r}")
    try:
        result = runner.generate(req.building, req.target, force=req.force)
    except runner.CompileError as e:
        raise HTTPException(500, {"error": str(e), "log": e.log}) from e
    return {**outputs.summary(result.run_id, result.building), "cached": result.cached, "log": result.log}


@app.get("/api/runs", tags=["m2"], include_in_schema=False)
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
    # .ldr and .csv download as files; the JSON is fetched by the page's viewer.
    download = name.endswith((".ldr", ".csv"))
    media_type = "text/plain" if download else "application/json"
    if not path.is_file():
        # Built on another replica, or before this pod started: the shared copy in Redis, if there is one.
        text = outputs.shared_text(run_id, building, name)
        if text is None:
            raise HTTPException(404, "no such file")
        headers = {"Content-Disposition": f'attachment; filename="{name}"'} if download else None
        return Response(text, media_type=media_type, headers=headers)
    return FileResponse(path, filename=name if download else None, media_type=media_type)


def run() -> None:
    import uvicorn

    # $PORT: Cloud Run sets it (8080). Compose leaves it unset, so 8000, and API_PORT in .env only changes the host
    # side of the port mapping. log_config=None keeps uvicorn from replacing our JSON logging.
    uvicorn.run(app, host=os.environ.get("API_HOST", "0.0.0.0"), port=settings.port(), log_config=None, access_log=False,
                proxy_headers=True, forwarded_allow_ips="*")
