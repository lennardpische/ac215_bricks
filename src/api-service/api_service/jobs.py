"""Generate jobs: start a generation, then poll it (docs/milestone4/GENERATE-JOBS.md, docs/milestone5/JOBS-AND-LIMITS.md).

    POST   /api/v1/jobs        validate, check generate is on, count it against the limits, queue the job -> 202 + the job
    GET    /api/v1/jobs/{id}   status, stage, elapsed time; the /predict body when done
    DELETE /api/v1/jobs/{id}   cancel: kill the generator or compiler subprocess   -> the job (409 if already final)

A job is `queued`, then `running` with stage `generating` (the LLM agent writes the program) and then `compiling`
(the compiler builds it), and ends `succeeded`, `failed` or `cancelled`. Its `result` is exactly what POST
/api/v1/predict returns for the same request, and its `error` is {status, detail} with the status code and detail
/predict would have answered.

Where things live:
  - The job's state (status, stage, message, result, error, timestamps, request) is in a JobBackend (state.py):
    Redis when REDIS_URL is set, so a GET or DELETE on any API replica sees it; this process's memory otherwise.
  - The work runs in the replica that accepted the POST: a thread pool of JOBS_MAX_RUNNING workers, each waiting
    on a generator or compiler subprocess. Only that replica holds the Popen handle (`_local`).
  - Cancel from another replica: DELETE sets `cancel` in the job's record (and moves a still-queued job straight to
    `cancelled`). A watcher thread in the owning replica polls its jobs every JOBS_POLL_S, writes a heartbeat, sees
    the flag and kills the subprocess group. The worker also checks the flag between its two steps.
  - A replica that dies leaves its jobs active with an old heartbeat. Any replica that reads one whose heartbeat is
    older than JOBS_STALE_S marks it failed (500, "the API replica running this job stopped").
  - Capacity (429) counts active jobs across all replicas: JOBS_MAX_RUNNING + JOBS_MAX_QUEUED. JOBS_MAX_RUNNING
    is also each replica's thread-pool size.
  - Timestamps are wall-clock epoch seconds, so elapsed_s is right whichever replica answers.

Redis down: POST, GET and DELETE answer 503 ("job store unavailable"); nothing is accepted that could not be
tracked. A worker that cannot write its progress logs it and carries on; its final state is lost if Redis is
still down when it finishes.
"""

import contextvars
import logging
import subprocess
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import limits, observability as obs, predict, runner, settings, state
from .schemas import PredictRequest

log = logging.getLogger("brickedup.jobs")

FINAL = ("succeeded", "failed", "cancelled")
ACTIVE = ("queued", "running")
MESSAGES = {"generating": "Writing the program", "compiling": "Compiling and checking the model"}


class JobError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


class Cancelled(Exception):
    """Raised in the worker when a job is cancelled between or during its steps."""


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def view(rec: dict) -> dict:
    """The JSON a route returns for a job record."""
    end = rec["finished"] if rec.get("finished") is not None else state.clock()
    return {"id": rec["id"], "status": rec["status"], "stage": rec.get("stage"), "message": rec.get("message"),
            "request": rec["request"], "created_at": _iso(rec["created"]), "updated_at": _iso(rec["updated"]),
            "elapsed_s": round(max(0.0, end - rec["created"]), 1), "result": rec.get("result"), "error": rec.get("error")}


@dataclass
class Local:
    """What only the replica running a job has: the parsed request, the cancel event and the subprocess handle."""
    request: PredictRequest
    cancel: threading.Event = field(default_factory=threading.Event)
    proc: subprocess.Popen | None = None
    future: Future | None = None


def _unavailable(e: Exception) -> JobError:
    return JobError(503, f"job store unavailable ({e}); try again shortly")


class JobStore:
    def __init__(self, backend: state.JobBackend | None = None):
        self.backend = backend if backend is not None else state.job_backend()
        self._lock = threading.Lock()
        self._local: dict[str, Local] = {}
        self._pool: ThreadPoolExecutor | None = None
        self._workers = 0
        self._watcher: threading.Thread | None = None

    # ------------------------------------------------------------ public API (called by the routes)

    def check(self, req: PredictRequest) -> None:
        """The checks that come back before the 202 (and cost no quota)."""
        if req.mode != "generate":
            raise JobError(422, f"jobs only run mode=generate; use POST /api/v1/predict for mode={req.mode}")
        ok, reason = predict.generator_status()
        if not ok:
            raise JobError(501, reason)
        if not runner.supports_engine(req.engine):
            raise JobError(501, f"engine {req.engine!r} is not available in this build: {runner.unavailable_reason(req.engine)}")

    def submit(self, req: PredictRequest, user: str | None = None) -> dict:
        """Accept a job. With `user`, it is counted against that user's daily limit first (limits.LimitError if over);
        the count is given back if the job is not stored (429 full, 503)."""
        self.check(req)
        ticket = limits.limiter.reserve(user, limits.generator_for(req)) if user is not None else None
        try:
            rec = self._create(req, ticket)
        except BaseException:
            limits.limiter.release(ticket)
            raise
        local = Local(req)
        with self._lock:
            self._local[rec["id"]] = local
            # copy_context: the worker's log lines keep the POST's request id
            local.future = self._executor().submit(contextvars.copy_context().run, self._work, rec["id"], local)
            if self._watcher is None:
                self._watcher = threading.Thread(target=self._watch, name="job-watcher", daemon=True)
                self._watcher.start()
        obs.JOBS_ACTIVE.labels("queued").inc()
        log.info("job queued", extra={"event": "job_queued", "job_id": rec["id"], "engine": req.engine, "backend": self.backend.kind})
        return view(rec)

    def get(self, job_id: str) -> dict:
        try:
            return view(self._read(job_id))
        except state.Unavailable as e:
            raise _unavailable(e) from e

    def cancel(self, job_id: str) -> dict:
        try:
            rec = self._read(job_id)
            if rec["status"] in FINAL:
                raise JobError(409, f"job {job_id} already finished ({rec['status']})")
            res = self.backend.update(job_id, {"cancel": True, "updated": state.clock()}, expect=ACTIVE)
            if res is None:                                   # finished (or expired) in between
                return self.cancel(job_id)
            rec = res[1]
            if rec["status"] == "queued":                     # never started: end it now, whichever replica owns it
                rec = self._finish(job_id, "cancelled", expect=("queued",)) or self._read(job_id)
        except state.Unavailable as e:
            raise _unavailable(e) from e
        with self._lock:
            local = self._local.get(job_id)
        if local is not None:                                 # ours: stop it now rather than at the next poll
            local.cancel.set()
            if local.future is not None and local.future.cancel():    # still waiting for a worker: none will run it
                obs.JOBS_ACTIVE.labels("queued").dec()
                self._forget(job_id)
            self._kill(local)
        log.info("job cancel requested", extra={"event": "job_cancel", "job_id": job_id, "local": local is not None})
        return view(rec)

    # ------------------------------------------------------------ records

    def _create(self, req: PredictRequest, ticket: dict | None) -> dict:
        now = state.clock()
        rec = {"id": f"j-{uuid.uuid4().hex[:12]}", "status": "queued", "stage": None, "message": None,
               "request": req.model_dump(exclude_none=True, exclude={"photo"}), "engine": req.engine, "created": now, "updated": now,
               "finished": None, "heartbeat": now, "cancel": False, "result": None, "error": None, "quota": ticket}
        try:
            self._reap()
            self.backend.create(rec["id"], rec, settings.jobs_max_running() + settings.jobs_max_queued())
        except state.Full as e:
            raise JobError(429, f"{e.active} generations are already queued or running; try again in a minute") from e
        except state.Unavailable as e:
            raise _unavailable(e) from e
        return rec

    def _read(self, job_id: str) -> dict:
        """The job's record, 404 if unknown or expired; marks it failed first if its replica is gone."""
        rec = self.backend.get(job_id)
        now = state.clock()
        if rec is not None and rec["status"] in FINAL and now - rec["finished"] > settings.jobs_ttl_s():
            rec = None
        if rec is None:
            raise JobError(404, f"unknown job {job_id!r} (never existed, or finished more than JOBS_TTL_S ago)")
        if rec["status"] in ACTIVE and now - rec["heartbeat"] > settings.jobs_stale_s():
            rec = self._lost(job_id) or self.backend.get(job_id) or rec
        return rec

    def _reap(self) -> None:
        """Before counting capacity: forget active ids whose record is gone, fail the ones whose replica is gone."""
        now = state.clock()
        for jid in self.backend.active_ids():
            rec = self.backend.get(jid)
            if rec is None:
                self.backend.drop_active(jid)
            elif rec["status"] in ACTIVE and now - rec["heartbeat"] > settings.jobs_stale_s():
                self._lost(jid)
            elif rec["status"] in FINAL:
                self.backend.drop_active(jid)

    def _lost(self, job_id: str) -> dict | None:
        log.warning("job lost its replica", extra={"event": "job_lost", "job_id": job_id})
        return self._finish(job_id, "failed", expect=ACTIVE, error={
            "status": 500, "detail": f"the API replica running this job stopped (no heartbeat for {settings.jobs_stale_s():.0f} s)"})

    def _finish(self, job_id: str, status: str, *, expect: tuple[str, ...], result: dict | None = None, error: dict | None = None) -> dict | None:
        """Move the job to a final status if it is still in `expect`. Gives the generation back to the user's quota
        when the job never started running. Returns the final record, or None if someone else finished it first."""
        now = state.clock()
        res = self.backend.update(job_id, {"status": status, "stage": None, "message": None, "result": result, "error": error,
                                           "finished": now, "updated": now}, expect=expect, final=True, ttl=settings.jobs_ttl_s())
        if res is None:
            return None
        before, rec = res
        if before == "queued":
            limits.limiter.release(rec.get("quota"))
        obs.JOBS.labels(rec["engine"], status).inc()
        log.info("job finished", extra={"event": "job_finished", "job_id": job_id, "status": status,
                                        "run_id": (result or {}).get("run_id"), "error_status": (error or {}).get("status")})
        return rec

    # ------------------------------------------------------------ worker (runs in this replica's thread pool)

    def _work(self, job_id: str, local: Local) -> None:
        obs.JOBS_ACTIVE.labels("queued").dec()
        try:
            if self._start(job_id, local):
                obs.JOBS_ACTIVE.labels("running").inc()
                try:
                    self._run(job_id, local, local.request)
                finally:
                    obs.JOBS_ACTIVE.labels("running").dec()
        except state.Unavailable as e:
            log.error("job store unavailable", extra={"event": "job_store_unavailable", "job_id": job_id, "error": str(e)})
        finally:
            self._forget(job_id)

    def _start(self, job_id: str, local: Local) -> bool:
        """queued -> running, unless the job was cancelled (or reaped) while it waited, possibly on another replica."""
        if local.cancel.is_set():
            self._finish(job_id, "cancelled", expect=("queued",))
            return False
        if self.backend.update(job_id, self._stage_fields("generating", status="running"), expect=("queued",)) is None:
            return False
        log.info("job stage", extra={"event": "job_stage", "job_id": job_id, "stage": "generating"})
        return True

    def _run(self, job_id: str, local: Local, req: PredictRequest) -> None:
        try:
            with runner.on_process_start(lambda p: self._track(local, p)):
                gen = predict.run_generator(req)
                self._check(job_id, local)
                self._set_stage(job_id, "compiling")
                result, summary, source = predict.compile_generated(req, gen)
                self._check(job_id, local)
            body = predict.respond(req, result, summary, source)
            self._finish(job_id, "succeeded", expect=("running",), result=body)
        except state.Unavailable:
            raise
        except Exception as e:
            if local.cancel.is_set():
                self._finish(job_id, "cancelled", expect=("running",))
            elif isinstance(e, predict.PredictError):
                obs.PREDICTIONS.labels(req.engine, req.mode, e.outcome).inc()
                self._finish(job_id, "failed", expect=("running",), error={"status": e.status, "detail": e.detail})
            else:
                log.exception("job crashed", extra={"event": "job_crashed", "job_id": job_id})
                self._finish(job_id, "failed", expect=("running",), error={"status": 500, "detail": f"internal error: {type(e).__name__}"})

    def _stage_fields(self, stage: str, **extra) -> dict:
        return {"stage": stage, "message": MESSAGES[stage], "updated": state.clock(), "heartbeat": state.clock(), **extra}

    def _set_stage(self, job_id: str, stage: str) -> None:
        self.backend.update(job_id, self._stage_fields(stage), expect=("running",))
        log.info("job stage", extra={"event": "job_stage", "job_id": job_id, "stage": stage})

    def _track(self, local: Local, p: subprocess.Popen) -> None:
        with self._lock:
            local.proc = p
        if local.cancel.is_set():           # cancel arrived between two subprocesses
            runner.kill_group(p)

    def _check(self, job_id: str, local: Local) -> None:
        self._poll(job_id, local)
        if local.cancel.is_set():
            raise Cancelled()

    def _kill(self, local: Local) -> None:
        with self._lock:
            p = local.proc
        if p is not None and p.poll() is None:
            runner.kill_group(p)

    def _forget(self, job_id: str) -> None:
        with self._lock:
            self._local.pop(job_id, None)

    # ------------------------------------------------------------ watcher: heartbeat + cancel from other replicas

    def _poll(self, job_id: str, local: Local) -> None:
        """Write the job's heartbeat; if another replica asked to cancel it, kill its subprocess."""
        try:
            res = self.backend.update(job_id, {"heartbeat": state.clock()}, expect=ACTIVE)
        except state.Unavailable as e:
            log.warning("job heartbeat failed", extra={"event": "job_heartbeat_failed", "job_id": job_id, "error": str(e)})
            return
        if res is not None and res[1].get("cancel") and not local.cancel.is_set():
            log.info("job cancelled from another replica", extra={"event": "job_cancel_remote", "job_id": job_id})
            local.cancel.set()
            self._kill(local)

    def _watch(self) -> None:
        stop = threading.Event()
        while True:
            with self._lock:
                items = list(self._local.items())
                if not items:
                    self._watcher = None
                    return
            for job_id, local in items:
                try:
                    self._poll(job_id, local)
                except Exception:          # a dead watcher would let every job here go stale and be failed
                    log.exception("job watcher error", extra={"event": "job_watcher_error", "job_id": job_id})
            stop.wait(settings.jobs_poll_s())

    def _executor(self) -> ThreadPoolExecutor:
        n = settings.jobs_max_running()
        if self._pool is None or self._workers != n:
            self._pool, self._workers = ThreadPoolExecutor(max_workers=n, thread_name_prefix="job"), n
        return self._pool


store = JobStore()
