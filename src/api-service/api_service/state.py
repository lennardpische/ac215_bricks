"""Shared state for jobs and usage limits: in Redis when REDIS_URL is set, in this process's memory otherwise.

Two small interfaces, each with a memory and a Redis implementation:

    JobBackend   one record per generate job (jobs.py) and the set of active (queued or running) job ids
    Counters     daily counters for the per-user and global generation limits (limits.py)

With Redis every API replica sees the same jobs and the same counters, so the API can run more than one replica.
Without it (`make up`, laptops, most tests) the memory versions behave the same within one process.

Redis keys (all under the `brickedup:` prefix):

    brickedup:job:<id>                         hash, one JSON-encoded value per field (status, stage, request, ...).
                                               Expires JOBS_TTL_S after the job finishes; a safety expiry of
                                               JOB_SAFETY_TTL_S while it is active
    brickedup:jobs:active                      sorted set of queued or running job ids, scored by creation time
    brickedup:limit:<gen>:<YYYYMMDD>:<user>    per-user count of generations that UTC day (gen = claude | qwen)
    brickedup:limit:<gen>:<YYYYMMDD>:global    all users' count that day
                                               counters expire an hour after the UTC midnight that ends their day

Any Redis failure (connection refused, timeout, ...) is raised as `Unavailable`; jobs.py and limits.py decide what
that means for a request (see their docstrings).
"""

import functools
import json
import threading
import time
from typing import Protocol

from . import settings

PREFIX = "brickedup:"
ACTIVE_KEY = PREFIX + "jobs:active"
JOB_SAFETY_TTL_S = 24 * 3600      # an active job whose replica died without anyone reaping it still goes away


class Unavailable(RuntimeError):
    """The shared store (Redis) could not be reached or answered with an error."""


class Full(RuntimeError):
    """Too many active jobs to accept another one."""

    def __init__(self, active: int):
        super().__init__(f"{active} active jobs")
        self.active = active


def clock() -> float:
    """Wall-clock epoch seconds. Not monotonic on purpose: replicas compare each other's timestamps."""
    return time.time()


# ---------------------------------------------------------------- interfaces

class JobBackend(Protocol):
    kind: str

    def create(self, job_id: str, record: dict, max_active: int) -> None:
        """Store a new active job, unless `max_active` jobs are already active (then raise Full)."""

    def get(self, job_id: str) -> dict | None:
        """The job's record, or None if it does not exist (never did, or expired)."""

    def update(self, job_id: str, fields: dict, *, expect: tuple[str, ...] | None = None, final: bool = False,
               ttl: float = 0) -> tuple[str, dict] | None:
        """Atomically: if the job exists and (no `expect`, or its status is in `expect`), merge `fields` into it and
        return (status before, record after). Otherwise None. `final=True` also drops it from the active set and
        makes it expire `ttl` seconds from now (at once when ttl <= 0)."""

    def active_ids(self) -> list[str]: ...

    def drop_active(self, job_id: str) -> None: ...


class Counters(Protocol):
    kind: str

    def incr(self, keys: list[str], expire_at: float) -> list[int]:
        """Add 1 to each key (created at 0) and return the new values; keys expire at epoch `expire_at`."""

    def decr(self, keys: list[str]) -> None: ...

    def get(self, keys: list[str]) -> list[int]: ...


# ---------------------------------------------------------------- memory

class MemoryJobBackend:
    kind = "memory"

    def __init__(self):
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._expires: dict[str, float] = {}
        self._active: set[str] = set()

    def _purge(self) -> None:
        now = clock()
        for jid in [j for j, t in self._expires.items() if t <= now]:
            self._jobs.pop(jid, None)
            self._expires.pop(jid, None)
            self._active.discard(jid)

    def create(self, job_id, record, max_active):
        with self._lock:
            self._purge()
            if len(self._active) >= max_active:
                raise Full(len(self._active))
            self._jobs[job_id] = dict(record)
            self._expires[job_id] = clock() + JOB_SAFETY_TTL_S
            self._active.add(job_id)

    def get(self, job_id):
        with self._lock:
            self._purge()
            rec = self._jobs.get(job_id)
            return dict(rec) if rec is not None else None

    def update(self, job_id, fields, *, expect=None, final=False, ttl=0):
        with self._lock:
            self._purge()
            rec = self._jobs.get(job_id)
            if rec is None or (expect is not None and rec["status"] not in expect):
                return None
            before = rec["status"]
            rec.update(fields)
            if final:
                self._active.discard(job_id)
                self._expires[job_id] = clock() + ttl
                if ttl <= 0:
                    self._jobs.pop(job_id)
                    self._expires.pop(job_id)
            return before, dict(rec)

    def active_ids(self):
        with self._lock:
            self._purge()
            return sorted(self._active)

    def drop_active(self, job_id):
        with self._lock:
            self._active.discard(job_id)


class MemoryCounters:
    kind = "memory"

    def __init__(self):
        self._lock = threading.Lock()
        self._values: dict[str, tuple[int, float]] = {}

    def _value(self, key: str) -> int:
        v = self._values.get(key)
        if v is None or v[1] <= clock():
            self._values.pop(key, None)
            return 0
        return v[0]

    def incr(self, keys, expire_at):
        with self._lock:
            out = []
            for k in keys:
                n = self._value(k) + 1
                self._values[k] = (n, expire_at)
                out.append(n)
            return out

    def decr(self, keys):
        with self._lock:
            for k in keys:
                n = self._value(k)
                if n > 0:
                    self._values[k] = (n - 1, self._values[k][1])

    def get(self, keys):
        with self._lock:
            return [self._value(k) for k in keys]


# ---------------------------------------------------------------- Redis

def _redis_errors(fn):
    """Turn any redis error into Unavailable, so callers need not import redis."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        import redis
        try:
            return fn(*args, **kwargs)
        except redis.exceptions.RedisError as e:
            raise Unavailable(f"{type(e).__name__}: {e}") from e
    return wrapper


def _encode(fields: dict) -> dict:
    return {k: json.dumps(v) for k, v in fields.items()}


def _decode(raw: dict) -> dict:
    return {k: json.loads(v) for k, v in raw.items()}


class RedisJobBackend:
    """Jobs in Redis. `client` is a redis.Redis (or fakeredis.FakeRedis) made with decode_responses=True."""

    kind = "redis"

    def __init__(self, client):
        self.r = client

    @staticmethod
    def key(job_id: str) -> str:
        return f"{PREFIX}job:{job_id}"

    @_redis_errors
    def create(self, job_id, record, max_active):
        import redis
        with self.r.pipeline() as p:
            while True:
                try:
                    p.watch(ACTIVE_KEY)            # optimistic lock: retry if another replica adds a job meanwhile
                    n = p.zcard(ACTIVE_KEY)
                    if n >= max_active:
                        p.unwatch()
                        raise Full(n)
                    p.multi()
                    p.hset(self.key(job_id), mapping=_encode(record))
                    p.expire(self.key(job_id), JOB_SAFETY_TTL_S)
                    p.zadd(ACTIVE_KEY, {job_id: clock()})
                    p.execute()
                    return
                except redis.WatchError:
                    continue

    @_redis_errors
    def get(self, job_id):
        raw = self.r.hgetall(self.key(job_id))
        return _decode(raw) if raw else None

    @_redis_errors
    def update(self, job_id, fields, *, expect=None, final=False, ttl=0):
        import redis
        key = self.key(job_id)
        with self.r.pipeline() as p:
            while True:
                try:
                    p.watch(key)
                    raw = p.hgetall(key)
                    if not raw:
                        p.unwatch()
                        return None
                    rec = _decode(raw)
                    if expect is not None and rec["status"] not in expect:
                        p.unwatch()
                        return None
                    before = rec["status"]
                    rec.update(fields)
                    p.multi()
                    p.hset(key, mapping=_encode(fields))
                    if final:
                        p.zrem(ACTIVE_KEY, job_id)
                        if ttl > 0:
                            p.pexpire(key, max(1, int(ttl * 1000)))
                        else:
                            p.delete(key)
                    p.execute()
                    return before, rec
                except redis.WatchError:
                    continue

    @_redis_errors
    def active_ids(self):
        return list(self.r.zrange(ACTIVE_KEY, 0, -1))

    @_redis_errors
    def drop_active(self, job_id):
        self.r.zrem(ACTIVE_KEY, job_id)


class RedisCounters:
    kind = "redis"

    def __init__(self, client):
        self.r = client

    @_redis_errors
    def incr(self, keys, expire_at):
        with self.r.pipeline(transaction=True) as p:
            for k in keys:
                p.incr(k)
                p.expireat(k, int(expire_at))
            res = p.execute()
        return [int(v) for v in res[0::2]]

    @_redis_errors
    def decr(self, keys):
        with self.r.pipeline(transaction=True) as p:
            for k in keys:
                p.decr(k)
            p.execute()

    @_redis_errors
    def get(self, keys):
        return [int(v or 0) for v in self.r.mget(keys)] if keys else []


# ---------------------------------------------------------------- choosing one

@functools.cache
def redis_client(url: str):
    import redis
    # Short timeouts: a request should fail fast with 503 rather than hang when Redis is down.
    return redis.Redis.from_url(url, decode_responses=True, socket_timeout=2, socket_connect_timeout=2, health_check_interval=30)


def job_backend() -> JobBackend:
    url = settings.redis_url()
    return RedisJobBackend(redis_client(url)) if url else MemoryJobBackend()


def counters() -> Counters:
    url = settings.redis_url()
    return RedisCounters(redis_client(url)) if url else MemoryCounters()
