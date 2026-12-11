"""Per-user and global daily limits on generations (notes/M5_PLAN.md, "Per-user request limits").

There are no accounts. The user is the anonymous id the frontend keeps in localStorage and sends as `X-User-Id`
(8-64 characters of A-Z a-z 0-9 _ -; anything else is a 400). Without the header the user is the client IP: the
first address in X-Forwarded-For when present (the load balancer adds it), else the socket's peer address. Both
are easy to change from a script, so the per-user limits keep honest users from using up the day; the global Claude
cap is what bounds the bill.

Each generation is counted against a generator, with its own budget per user per UTC day:

    claude   every generate engine except brickspec    LIMIT_CLAUDE_PER_DAY (3), plus LIMIT_CLAUDE_GLOBAL_PER_DAY (100)
    qwen     engine=brickspec (generator=qwen-rag)       LIMIT_QWEN_PER_DAY (10)

0 means unlimited. A generation is counted when the request is accepted: POST /api/v1/jobs once validation and
the "is generate on" checks pass and the job is stored, and POST /api/v1/predict with mode=generate just before the
generator runs. A request refused before that (422, 501, a full job queue) costs nothing. A job cancelled while
still queued, or that never started for another reason, gets its count back. A job that started counts even if it
later fails or is cancelled: by then the LLM or the GPU has done the work.

Over a limit: 429 with `Retry-After` (seconds to the next UTC midnight) and a body naming the limit, see
`LimitError.over`. Counting is INCR on a key that expires after the day; two requests at the same moment can both
increment and one is then refused and decremented, so a limit is never exceeded but a refusal can be spurious by one.

When Redis is unreachable (REDIS_URL set but down), deliberately:
  - claude fails closed: 503, no Claude generation runs, because nothing would bound the spend;
  - qwen fails open: it runs uncounted (it costs GPU time on our own pool, not money per call), with a warning log.
GET /api/v1/limits answers 503 in that case. (Jobs need Redis too, so POST /api/v1/jobs is 503 for both
generators then; the qwen fail-open matters for the blocking /predict path.)
"""

import ipaddress
import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import Request

from . import observability as obs, settings, state
from .schemas import PredictRequest

log = logging.getLogger("brickedup.limits")

USER_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
GENERATORS = ("claude", "qwen")
LABELS = {"claude": "Claude", "qwen": "Qwen + RAG"}


class LimitError(Exception):
    """A request the limits refuse: status 400 (bad user id), 429 (over a limit) or 503 (limits unavailable)."""

    def __init__(self, status: int, body: dict, headers: dict | None = None):
        super().__init__(body.get("detail"))
        self.status, self.body, self.headers = status, body, headers or {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def day_window(now: datetime | None = None) -> tuple[str, datetime, int]:
    """(day as YYYYMMDD, the UTC midnight that ends it, whole seconds until then, at least 1)."""
    now = now or _now()
    reset = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return now.strftime("%Y%m%d"), reset, max(1, int((reset - now).total_seconds() + 0.999))


def generator_for(req: PredictRequest) -> str:
    """The budget a generate request counts against: brickspec is the Qwen student, every other engine is Claude."""
    return "qwen" if req.engine == "brickspec" else "claude"


def resolve_user(request: Request) -> tuple[str, str]:
    """(user key, source) where source is `header` or `ip`. Raises LimitError(400) for a malformed X-User-Id."""
    raw = (request.headers.get("x-user-id") or "").strip()
    if raw:
        if not USER_ID.fullmatch(raw):
            raise LimitError(400, {"detail": "X-User-Id must be 8 to 64 characters of A-Z, a-z, 0-9, _ or -"})
        return f"u:{raw}", "header"
    candidates = [(request.headers.get("x-forwarded-for") or "").split(",")[0].strip(), request.client.host if request.client else ""]
    for c in candidates:
        try:
            return f"ip:{ipaddress.ip_address(c)}", "ip"
        except ValueError:
            continue
    # No usable address (a test client, a unix socket): one shared bucket.
    return "ip:unknown", "ip"


def _per_user(generator: str) -> int:
    return settings.limit_claude_per_day() if generator == "claude" else settings.limit_qwen_per_day()


def _global(generator: str) -> int:
    return settings.limit_claude_global_per_day() if generator == "claude" else 0


def _keys(user: str, generator: str, day: str) -> list[str]:
    return [f"{state.PREFIX}limit:{generator}:{day}:{user}", f"{state.PREFIX}limit:{generator}:{day}:global"]


def _over(generator: str, scope: str, limit: int, used: int, reset: datetime, retry: int) -> LimitError:
    other = [LABELS[g] for g in GENERATORS if g != generator]
    if scope == "user":
        detail = f"You have used today's {limit} {LABELS[generator]} builds."
    else:
        detail = f"Today's {limit} {LABELS[generator]} builds for everyone are used up."
    detail += f" {other[0]} has its own daily budget." if generator == "claude" and scope == "user" else " Try again tomorrow."
    obs.LIMIT_REJECTIONS.labels(generator, scope).inc()
    return LimitError(429, {"detail": detail, "limit": f"{generator}_{'per_user' if scope == 'user' else 'global'}",
                            "generator": generator, "scope": scope, "max": limit, "used": used, "remaining": 0,
                            "reset_at": _iso(reset), "retry_after_s": retry}, {"Retry-After": str(retry)})


def _unavailable(e: Exception) -> LimitError:
    return LimitError(503, {"detail": f"usage limits are unavailable right now ({e}); Claude builds are paused, try again shortly"},
                      {"Retry-After": "30"})


class Limiter:
    def __init__(self, counters: state.Counters):
        self.counters = counters

    def reserve(self, user: str, generator: str) -> dict | None:
        """Count one generation for `user` today, or raise LimitError (429 over a limit, 503 Redis down for claude).
        Returns a ticket for `release`, or None when nothing was counted (qwen with Redis down)."""
        day, reset, retry = day_window()
        keys = _keys(user, generator, day)
        try:
            used_user, used_all = self.counters.incr(keys, (reset + timedelta(hours=1)).timestamp())
        except state.Unavailable as e:
            if generator == "claude":
                log.error("limits unavailable, refusing a claude generation", extra={"event": "limits_unavailable", "error": str(e)})
                raise _unavailable(e) from e
            log.warning("limits unavailable, letting a qwen generation through uncounted", extra={"event": "limits_unavailable", "error": str(e)})
            return None
        per, glob = _per_user(generator), _global(generator)
        if (per and used_user > per) or (glob and used_all > glob):
            try:
                self.counters.decr(keys)
            except state.Unavailable:
                pass
            if per and used_user > per:
                raise _over(generator, "user", per, used_user - 1, reset, retry)
            raise _over(generator, "global", glob, used_all - 1, reset, retry)
        return {"user": user, "generator": generator, "day": day}

    def release(self, ticket: dict | None) -> None:
        """Give back a reserved generation that never ran. Only on the same UTC day: after midnight it no longer counts."""
        if not ticket or ticket["day"] != day_window()[0]:
            return
        try:
            self.counters.decr(_keys(ticket["user"], ticket["generator"], ticket["day"]))
        except state.Unavailable as e:
            log.warning("could not give back a generation", extra={"event": "limits_release_failed", "error": str(e)})

    def remaining(self, user: str) -> dict:
        """What GET /api/v1/limits answers. Raises LimitError(503) when the counters cannot be read."""
        day, reset, retry = day_window()
        keys = [k for g in GENERATORS for k in _keys(user, g, day)]
        try:
            values = self.counters.get(keys)
        except state.Unavailable as e:
            raise _unavailable(e) from e
        out = {}
        for i, g in enumerate(GENERATORS):
            used_user, used_all = values[2 * i], values[2 * i + 1]
            per, glob = _per_user(g), _global(g)
            left = [n for n in ((per - used_user) if per else None, (glob - used_all) if glob else None) if n is not None]
            out[g] = {"label": LABELS[g], "limit": per or None, "used": used_user,
                      "remaining": max(0, min(left)) if left else None,
                      "global": {"limit": glob, "used": used_all, "remaining": max(0, glob - used_all)} if glob else None}
        return {"day": f"{day[:4]}-{day[4:6]}-{day[6:]}", "reset_at": _iso(reset), "retry_after_s": retry, "generators": out}


limiter = Limiter(state.counters())
