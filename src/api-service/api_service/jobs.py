"""Generate jobs: start a generation, then poll it (docs/milestone4/GENERATE-JOBS.md).

    POST   /api/v1/jobs        validate, check generate is on, queue the job        -> 202 + the job
    GET    /api/v1/jobs/{id}   status, stage, elapsed time; the /predict body when done
    DELETE /api/v1/jobs/{id}   cancel: kill the generator or compiler subprocess   -> the job (409 if already final)

A job is `queued`, then `running` with stage `generating` (the LLM agent writes the program) and then `compiling`
(the compiler builds it), and ends `succeeded`, `failed` or `cancelled`. Its `result` is exactly what POST
/api/v1/predict returns for the same request, and its `error` is {status, detail} with the status code and detail
/predict would have answered.

Jobs run in this process: a thread pool of JOBS_MAX_RUNNING workers and a dict behind a lock. The work itself is in
subprocesses (generator, compiler), so threads are enough, and no queue or database is needed. The price: jobs live
in one process's memory, so a restart forgets them (GET then answers 404) and on Cloud Run a GET can reach a
different instance from the POST. Fine for one process (`make up`, one uvicorn worker); see the M5 note in the doc.
"""

import contextvars
import logging
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import observability as obs, predict, runner, settings
from .schemas import PredictRequest

log = logging.getLogger("brickedup.jobs")

FINAL = ("succeeded", "failed", "cancelled")
MESSAGES = {"generating": "Writing the program", "compiling": "Compiling and checking the model"}


class JobError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


class Cancelled(Exception):
    """Raised in the worker when a job is cancelled between or during its steps."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Job:
    id: str
    request: PredictRequest
    status: str = "queued"
    stage: str | None = None
    message: str | None = None
    result: dict | None = None
    error: dict | None = None
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    started: float = field(default_factory=time.monotonic)
    finished: float | None = None
    cancel: threading.Event = field(default_factory=threading.Event)
    proc: subprocess.Popen | None = None
    future: object = None

    def view(self) -> dict:
        end = self.finished if self.finished is not None else time.monotonic()
        return {"id": self.id, "status": self.status, "stage": self.stage, "message": self.message,
                "request": self.request.model_dump(exclude_none=True), "created_at": self.created_at, "updated_at": self.updated_at,
                "elapsed_s": round(end - self.started, 1), "result": self.result, "error": self.error}


class JobStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._pool: ThreadPoolExecutor | None = None
        self._workers = 0

    # ------------------------------------------------------------ public API (called by the routes)

    def submit(self, req: PredictRequest) -> dict:
        if req.mode != "generate":
            raise JobError(422, f"jobs only run mode=generate; use POST /api/v1/predict for mode={req.mode}")
        ok, reason = predict.generator_status()
        if not ok:
            raise JobError(501, reason)
        if not runner.supports_engine(req.engine):
            raise JobError(501, f"engine {req.engine!r} is not available in this build: the installed compiler has no `--engine {req.engine}`")
        with self._lock:
            self._purge()
            active = [j for j in self._jobs.values() if j.status in ("queued", "running")]
            if len(active) >= settings.jobs_max_running() + settings.jobs_max_queued():
                raise JobError(429, f"{len(active)} generations are already queued or running; try again in a minute")
            job = Job(id=f"j-{uuid.uuid4().hex[:12]}", request=req)
            self._jobs[job.id] = job
            # copy_context: the worker's log lines keep the POST's request id
            job.future = self._executor().submit(contextvars.copy_context().run, self._work, job)
            obs.JOBS_ACTIVE.labels("queued").inc()
            view = job.view()
        log.info("job queued", extra={"event": "job_queued", "job_id": job.id, "engine": req.engine})
        return view

    def get(self, job_id: str) -> dict:
        with self._lock:
            self._purge()
            job = self._jobs.get(job_id)
            if job is None:
                raise JobError(404, f"unknown job {job_id!r} (never existed, or finished more than JOBS_TTL_S ago)")
            return job.view()

    def cancel(self, job_id: str) -> dict:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise JobError(404, f"unknown job {job_id!r}")
            if job.status in FINAL:
                raise JobError(409, f"job {job_id} already finished ({job.status})")
            job.cancel.set()
            if job.status == "queued" and job.future.cancel():
                self._finish(job, "cancelled")        # never started: no worker will report it
            elif job.proc is not None and job.proc.poll() is None:
                runner.kill_group(job.proc)
            view = job.view()
        log.info("job cancel requested", extra={"event": "job_cancel", "job_id": job_id})
        return view

    # ------------------------------------------------------------ worker

    def _work(self, job: Job) -> None:
        req = job.request
        with self._lock:
            if job.cancel.is_set():          # cancelled while the worker was picking it up
                if job.status not in FINAL:
                    self._finish(job, "cancelled")
                return
            obs.JOBS_ACTIVE.labels("queued").dec()
            obs.JOBS_ACTIVE.labels("running").inc()
            job.status = "running"
            self._stage(job, "generating")
        try:
            with runner.on_process_start(lambda p: self._track(job, p)):
                gen = predict.run_generator(req)
                self._check(job)
                with self._lock:
                    self._stage(job, "compiling")
                result, summary, source = predict.compile_generated(req, gen)
                self._check(job)
            body = predict.respond(req, result, summary, source)
            with self._lock:
                job.result = body
                self._finish(job, "succeeded")
        except Exception as e:
            with self._lock:
                if job.cancel.is_set():
                    self._finish(job, "cancelled")
                elif isinstance(e, predict.PredictError):
                    obs.PREDICTIONS.labels(req.engine, req.mode, e.outcome).inc()
                    job.error = {"status": e.status, "detail": e.detail}
                    self._finish(job, "failed")
                else:
                    log.exception("job crashed", extra={"event": "job_crashed", "job_id": job.id})
                    job.error = {"status": 500, "detail": f"internal error: {type(e).__name__}"}
                    self._finish(job, "failed")

    def _track(self, job: Job, p: subprocess.Popen) -> None:
        with self._lock:
            job.proc = p
            cancelled = job.cancel.is_set()
        if cancelled:                       # cancel arrived between two subprocesses
            runner.kill_group(p)

    def _check(self, job: Job) -> None:
        if job.cancel.is_set():
            raise Cancelled()

    # ------------------------------------------------------------ helpers (call with the lock held)

    def _stage(self, job: Job, stage: str) -> None:
        job.stage, job.message, job.updated_at = stage, MESSAGES[stage], _now()
        log.info("job stage", extra={"event": "job_stage", "job_id": job.id, "stage": stage})

    def _finish(self, job: Job, status: str) -> None:
        obs.JOBS_ACTIVE.labels("running" if job.status == "running" else "queued").dec()
        job.status, job.stage, job.message, job.proc = status, None, None, None
        job.finished, job.updated_at = time.monotonic(), _now()
        obs.JOBS.labels(job.request.engine, status).inc()
        log.info("job finished", extra={"event": "job_finished", "job_id": job.id, "status": status,
                                        "run_id": (job.result or {}).get("run_id"), "error_status": (job.error or {}).get("status")})

    def _purge(self) -> None:
        cutoff = time.monotonic() - settings.jobs_ttl_s()
        for jid in [j.id for j in self._jobs.values() if j.finished is not None and j.finished < cutoff]:
            del self._jobs[jid]

    def _executor(self) -> ThreadPoolExecutor:
        n = settings.jobs_max_running()
        if self._pool is None or self._workers != n:
            self._pool, self._workers = ThreadPoolExecutor(max_workers=n, thread_name_prefix="job"), n
        return self._pool


store = JobStore()
