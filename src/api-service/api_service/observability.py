"""Logging, request ids and Prometheus metrics.

Logs: one JSON object per line on stdout. Cloud Run ships stdout to Cloud Logging, which turns the special
fields into a structured entry: `severity` (the log level), `message` (the summary line), `httpRequest` (the
request panel in Logs Explorer), `logging.googleapis.com/trace` and `.../spanId` (groups every line of one
request under its trace). Everything else lands in `jsonPayload`, e.g. jsonPayload.request_id, jsonPayload.route.

Request ids: every request gets one, from an incoming X-Request-ID header or a fresh uuid4, echoed back in the
response header and attached to every log line written while handling it (a contextvar, so it also reaches
the threadpool that runs the sync endpoints).

Metrics (prometheus_client, served at GET /metrics):
    brickedup_http_requests_total{method,route,status}          counter
    brickedup_http_request_duration_seconds{method,route}       histogram
    brickedup_http_errors_total{route,kind}                     counter (kind = server_error | exception | client_error | not_implemented)
    brickedup_predictions_total{engine,mode,outcome}            counter (outcome = ok | cached | invalid | error | rejected | unavailable)
    brickedup_prediction_score{engine}                          histogram of validator scores (0-100)
    brickedup_prediction_pieces{engine}                         histogram of piece counts
    brickedup_compile_duration_seconds{engine,mode}             histogram of compiler subprocess time
    brickedup_program_rejected_total{reason}                    counter (too_large | not_text | ...)
    brickedup_requests_in_progress                              gauge
    brickedup_jobs_total{engine,status}                         counter of finished generate jobs (succeeded | failed | cancelled)
    brickedup_jobs_active{status}                               gauge of jobs queued or running now
`route` is the route template (/api/outputs/{run_id}/{building}), never the raw path, so labels stay bounded.
"""

import contextvars
import json
import logging
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

from . import settings

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)
trace_var: contextvars.ContextVar[tuple[str, str | None] | None] = contextvars.ContextVar("trace", default=None)

LATENCY_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120, 300)

REQUESTS = Counter("brickedup_http_requests_total", "HTTP requests by route and status", ["method", "route", "status"])
LATENCY = Histogram("brickedup_http_request_duration_seconds", "HTTP request latency", ["method", "route"], buckets=LATENCY_BUCKETS)
ERRORS = Counter("brickedup_http_errors_total", "HTTP errors: 5xx, unhandled exceptions, 4xx", ["route", "kind"])
IN_PROGRESS = Gauge("brickedup_requests_in_progress", "Requests being handled right now")
PREDICTIONS = Counter("brickedup_predictions_total", "/api/v1/predict outcomes", ["engine", "mode", "outcome"])
SCORE = Histogram("brickedup_prediction_score", "Validator score of predicted models", ["engine"], buckets=(10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100))
PIECES = Histogram("brickedup_prediction_pieces", "Pieces in predicted models", ["engine"], buckets=(100, 250, 500, 1000, 1500, 2500, 5000, 10000, 20000))
COMPILE_SECONDS = Histogram("brickedup_compile_duration_seconds", "Compiler subprocess time", ["engine", "mode"], buckets=LATENCY_BUCKETS)
JOBS = Counter("brickedup_jobs_total", "Finished generate jobs by final status", ["engine", "status"])
LIMIT_REJECTIONS = Counter("brickedup_limit_rejections_total", "Generations refused with 429 by the daily limits", ["generator", "scope"])
JOBS_ACTIVE = Gauge("brickedup_jobs_active", "Generate jobs queued or running now", ["status"])
PROGRAM_REJECTED = Counter("brickedup_program_rejected_total", "Program sources refused before running", ["reason"])


def metrics_payload() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST


# ---------------------------------------------------------------- logging

_SEVERITY = {"DEBUG": "DEBUG", "INFO": "INFO", "WARNING": "WARNING", "ERROR": "ERROR", "CRITICAL": "CRITICAL"}
# LogRecord attributes that are not user `extra=` fields.
_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime", "taskName", "color_message"}


class CloudLoggingFormatter(logging.Formatter):
    """One JSON line per record, in the shape Cloud Logging's structured-logging agent understands."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict = {
            "severity": _SEVERITY.get(record.levelname, "DEFAULT"),
            "message": record.getMessage(),
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat().replace("+00:00", "Z"),
            "logger": record.name,
            "logging.googleapis.com/sourceLocation": {"file": record.pathname, "line": str(record.lineno), "function": record.funcName},
        }
        rid = request_id_var.get()
        if rid:
            entry["request_id"] = rid
        trace = trace_var.get()
        if trace:
            trace_id, span_id = trace
            project = settings.gcp_project()
            entry["logging.googleapis.com/trace"] = f"projects/{project}/traces/{trace_id}" if project else trace_id
            if span_id:
                entry["logging.googleapis.com/spanId"] = span_id
        for k, v in vars(record).items():
            if k not in _RESERVED and not k.startswith("_"):
                entry[k] = v
        if record.exc_info:
            # Error Reporting picks up entries whose message (or stack_trace) holds a Python traceback.
            entry["stack_trace"] = "".join(traceback.format_exception(*record.exc_info))
        return json.dumps(entry, default=str)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        rid = request_id_var.get()
        base = f"{record.levelname:<7} {record.name}: {record.getMessage()}" + (f" [{rid}]" if rid else "")
        return base + ("\n" + "".join(traceback.format_exception(*record.exc_info)) if record.exc_info else "")


def configure_logging() -> None:
    """Route the root logger and uvicorn's loggers through one stdout handler with our formatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(CloudLoggingFormatter() if settings.log_format() == "json" else TextFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(settings.log_level())
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers[:] = []
        lg.propagate = True
    # Our middleware writes the request log (with latency and trace); uvicorn's access line would duplicate it.
    logging.getLogger("uvicorn.access").disabled = True


log = logging.getLogger("brickedup.api")


# ---------------------------------------------------------------- middleware

def _parse_cloud_trace(header: str | None) -> tuple[str, str | None] | None:
    """X-Cloud-Trace-Context: TRACE_ID/SPAN_ID;o=1 (Cloud Run's front end adds it to every request)."""
    if not header:
        return None
    trace_id, _, rest = header.partition("/")
    span_id = rest.split(";")[0] or None
    return (trace_id, span_id) if trace_id else None


def _parse_traceparent(header: str | None) -> tuple[str, str | None] | None:
    """W3C traceparent: 00-<32 hex trace>-<16 hex span>-<flags>."""
    parts = (header or "").split("-")
    return (parts[1], parts[2]) if len(parts) >= 4 and len(parts[1]) == 32 else None


class ObservabilityMiddleware:
    """Pure ASGI middleware: request id, trace context, body-size limit, request log line and metrics."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        rid = headers.get("x-request-id") or uuid.uuid4().hex
        rid = rid[:128]
        rid_token = request_id_var.set(rid)
        trace_token = trace_var.set(_parse_cloud_trace(headers.get("x-cloud-trace-context")) or _parse_traceparent(headers.get("traceparent")))
        method = scope["method"]
        start = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                message.setdefault("headers", [])
                message["headers"] = list(message["headers"]) + [(b"x-request-id", rid.encode("latin-1"))]
            await send(message)

        IN_PROGRESS.inc()
        exc: BaseException | None = None
        try:
            length = headers.get("content-length")
            if length and length.isdigit() and int(length) > settings.max_body_bytes():
                await _plain(send_wrapper, 413, f"request body over {settings.max_body_bytes()} bytes")
            else:
                await self.app(scope, receive, send_wrapper)
        except BaseException as e:   # noqa: BLE001 -- re-raised below; recorded first
            exc = e
            raise
        finally:
            IN_PROGRESS.dec()
            elapsed = time.perf_counter() - start
            route = scope.get("route")
            route_path = getattr(route, "path", None) or ("/static" if scope["path"].startswith("/static/") else "unmatched")
            code = status["code"]
            if route_path != "/metrics":
                REQUESTS.labels(method, route_path, str(code)).inc()
                LATENCY.labels(method, route_path).observe(elapsed)
            if exc is not None:
                ERRORS.labels(route_path, "exception").inc()
            elif code == 501:
                ERRORS.labels(route_path, "not_implemented").inc()    # a disabled feature, not a failure: kept out of the 5xx alert
            elif code >= 500:
                ERRORS.labels(route_path, "server_error").inc()
            elif code >= 400:
                ERRORS.labels(route_path, "client_error").inc()
            query = scope.get("query_string", b"").decode("latin-1")
            http_request = {
                "requestMethod": method,
                "requestUrl": scope["path"] + (f"?{query}" if query else ""),
                "status": code,
                "latency": f"{elapsed:.6f}s",
                "userAgent": headers.get("user-agent", ""),
                "remoteIp": headers.get("x-forwarded-for", "").split(",")[0].strip() or (scope.get("client") or ("",))[0],
                "protocol": f"HTTP/{scope.get('http_version', '1.1')}",
            }
            level = logging.ERROR if (code >= 500 and code != 501) or exc else logging.WARNING if code >= 400 else logging.INFO
            if route_path not in ("/health", "/metrics") or level > logging.INFO:
                log.log(level, f"{method} {scope['path']} {code} {elapsed * 1000:.0f}ms",
                        extra={"httpRequest": http_request, "route": route_path, "latency_ms": round(elapsed * 1000, 2), "event": "request"},
                        exc_info=exc if isinstance(exc, Exception) else None)
            request_id_var.reset(rid_token)
            trace_var.reset(trace_token)


async def _plain(send, status: int, text: str) -> None:
    body = json.dumps({"detail": text}).encode()
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
