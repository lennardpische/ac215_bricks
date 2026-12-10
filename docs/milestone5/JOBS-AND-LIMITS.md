# Generate jobs on Redis, and daily generation limits

> **Status: implemented in `src/api-service` (Gianfranco, 10 Dec).** Code: `api_service/state.py`, `jobs.py`,
> `limits.py`. Tests: `tests/test_jobs_redis.py`, `tests/test_limits.py`. The jobs contract in
> [../milestone4/GENERATE-JOBS.md](../milestone4/GENERATE-JOBS.md) is unchanged; this adds a header, one endpoint
> and a 429 body.

## Why

In M5 the API runs as a Kubernetes Deployment with more than one replica behind one Ingress. In M4 a job lived in
one process's memory, so a `GET /api/v1/jobs/{id}` that reached another replica answered 404. And the app is now
public: anyone with the booth QR code can start Claude generations, which cost money per call.

## Jobs: shared state, local work

| What | Where |
|---|---|
| Job state: status, stage, message, request, result, error, timestamps, cancel flag, heartbeat | Redis hash `brickedup:job:<id>` (any replica reads it) |
| Active (queued or running) job ids | Redis sorted set `brickedup:jobs:active`, scored by creation time |
| The work: generator and compiler subprocesses, the `Popen` handle | The replica that accepted the `POST`, in its thread pool, as in M4 |

- **GET** on any replica reads the hash. `elapsed_s` is computed from wall-clock epoch seconds stored in it, so it is
  right whichever replica answers.
- **DELETE** on any replica sets `cancel` in the hash. A queued job is moved straight to `cancelled` (an atomic
  compare-and-set on its status, so the owner's worker will not start it). A running job keeps running until its
  owner notices: every replica runs one watcher thread that, every `JOBS_POLL_S` (1 s), writes a heartbeat for each
  of its jobs and checks the flag; when it is set, it kills the subprocess group. The worker also checks between the
  generating and compiling steps. On the owning replica, DELETE kills the subprocess at once, as before.
- **Capacity.** `POST` answers 429 when `JOBS_MAX_RUNNING + JOBS_MAX_QUEUED` jobs are active across all replicas
  (counted on the sorted set inside a `WATCH`/`MULTI` transaction, so two replicas cannot both take the last slot).
  `JOBS_MAX_RUNNING` is also each replica's thread-pool size.
- **Expiry.** When a job finishes, its hash gets a TTL of `JOBS_TTL_S` (3600 s), then `GET` answers 404. While it is
  active it has a 24 h safety TTL, so nothing stays in Redis forever.
- **A replica that dies** leaves its jobs active with a heartbeat that stops moving. Any replica that reads such a
  job (a `GET`, or the capacity check on `POST`) and finds the heartbeat older than `JOBS_STALE_S` (30 s) marks it
  `failed` with `error = {status: 500, detail: "the API replica running this job stopped ..."}`. The browser stops
  polling and shows the error instead of spinning.

All state changes are compare-and-set on `status` (a Redis `WATCH` on the job's hash), so a cancel, a finish and a
stale-reap racing each other end in exactly one final status.

Without `REDIS_URL` the same code uses an in-memory backend with the same interface (`MemoryJobBackend`). That is
what a laptop, `uv run pytest` and a single-replica deploy get; it is the M4 behaviour.

## Daily limits

No accounts. The user is the anonymous id the frontend keeps in `localStorage` and sends as **`X-User-Id`**
(8 to 64 characters of `A-Z a-z 0-9 _ -`; anything else is 400). Without the header, the user is the client IP: the
first address in `X-Forwarded-For` when present (the Ingress adds it), else the peer address.

| Generator | Engines | Per user per UTC day | All users per UTC day |
|---|---|---|---|
| `claude` | `massing`, `studio` (the LLM generator) | `LIMIT_CLAUDE_PER_DAY` = 3 | `LIMIT_CLAUDE_GLOBAL_PER_DAY` = 100 |
| `qwen` | `brickspec` (the Qwen student; `generator: "qwen-rag"` in the request) | `LIMIT_QWEN_PER_DAY` = 10 | none |

`0` means unlimited. The day is the UTC day; counts start again at 00:00 UTC.

**What counts.** A generation is counted when it is accepted: `POST /api/v1/jobs` once the body is valid, generate is
on and the job is stored, and `POST /api/v1/predict` with `mode=generate` just before the generator runs.
Refused requests cost nothing: 400, 422, 501, a full queue (429 from capacity), Redis down (503). A job cancelled
while still `queued`, or reaped before it ever started, gets its count back. A job that started counts even if it
later fails or is cancelled: by then the LLM or the GPU has done the work, and refunding a cancelled run would let a
script start and cancel Claude runs without limit.

**Counting.** One `INCR` per key in a `MULTI`, with `EXPIREAT` one hour after the UTC midnight that ends the day:

```
brickedup:limit:claude:20261210:u:<X-User-Id>      this user's Claude generations on 10 Dec
brickedup:limit:claude:20261210:ip:203.0.113.7     the same, for a caller without X-User-Id
brickedup:limit:claude:20261210:global             everyone's Claude generations on 10 Dec
brickedup:limit:qwen:20261210:u:<X-User-Id>        this user's Qwen generations
```

If an increment goes over a limit it is decremented again and the request refused. Two requests at the same moment
can both increment; one is then refused, so a limit is never exceeded, though a refusal can be spurious by one.

**Over a limit** (`POST /api/v1/jobs` or `/predict`): `429`, header `Retry-After: <seconds to the next UTC midnight>`,
and this body (`detail` is a sentence the frontend can show as is):

```json
{
  "detail": "You have used today's 3 Claude builds. Qwen + RAG has its own daily budget.",
  "limit": "claude_per_user",
  "generator": "claude",
  "scope": "user",
  "max": 3,
  "used": 3,
  "remaining": 0,
  "reset_at": "2026-12-11T00:00:00Z",
  "retry_after_s": 31415
}
```

`limit` is one of `claude_per_user`, `claude_global`, `qwen_per_user`. A 429 from a full job queue is still
`{"detail": "..."}` with no `limit` field, which is how the frontend tells the two apart.

**`GET /api/v1/limits`** (same `X-User-Id` / IP rules) tells the frontend what to show before Generate:

```json
{
  "day": "2026-12-10",
  "reset_at": "2026-12-11T00:00:00Z",
  "retry_after_s": 31415,
  "user_source": "header",
  "generators": {
    "claude": {"label": "Claude", "limit": 3, "used": 1, "remaining": 2,
               "global": {"limit": 100, "used": 41, "remaining": 59}},
    "qwen": {"label": "Qwen + RAG", "limit": 10, "used": 0, "remaining": 10, "global": null}
  }
}
```

`remaining` is the smaller of the per-user and global remainders; `limit` and `remaining` are `null` when unlimited.

**The `generator` request field.** Optional, `mode=generate` only: `"claude"` (engine `massing` or `studio`, as
given) or `"qwen-rag"` (sets engine `brickspec`; an explicit other engine is a 422). Requests without it work as
before; the engine alone decides the budget. Retrieval in the student prompt (the "RAG" half) is separate work.

## When Redis is down

Decided per purpose, not one rule for everything:

| What | Behaviour | Why |
|---|---|---|
| `POST`/`GET`/`DELETE /api/v1/jobs` | `503 {"detail": "job store unavailable (...)"}` | A job that cannot be tracked should not start: the browser could never see its result |
| A worker mid-job | Logs the failed write and carries on; its final state is lost if Redis is still down when it ends | The subprocess is already paid for; killing it helps nobody |
| Claude limits | **Fail closed**: `503`, nothing runs | Without counters nothing bounds the bill |
| Qwen limits | **Fail open**: runs uncounted, warning logged | It costs GPU time on our own pool, not money per call |
| `GET /api/v1/limits` | `503` | |

Since jobs need Redis too, `POST /api/v1/jobs` is 503 for both generators when Redis is down; the Qwen fail-open
only matters for the blocking `/predict` path. Redis calls time out after 2 s, so a request fails fast rather than
hanging.

## Known limits

- The user id and `X-Forwarded-For` are set by the client, so a script can reset its own per-user count. That is
  accepted: the per-user limit keeps honest users from using up the day, and the global Claude cap bounds the cost.
- Work is not handed over: if a replica dies mid-job, the job fails (after `JOBS_STALE_S`) instead of being retried
  elsewhere. A real queue (a Redis list with workers, or Cloud Tasks) would fix that; not needed for the showcase.
- The running-at-once limit is per replica (thread-pool size); only the queued + running total is global.

## Configuration

| Variable | Default | |
|---|---|---|
| `REDIS_URL` | unset (memory) | e.g. `redis://redis:6379/0`; compose sets it |
| `JOBS_MAX_RUNNING` / `JOBS_MAX_QUEUED` / `JOBS_TTL_S` | `2` / `10` / `3600` | as in M4; the 429 cap now counts every replica |
| `JOBS_POLL_S` | `1` | watcher: heartbeat and remote-cancel check interval |
| `JOBS_STALE_S` | `30` | a job without a heartbeat this long is marked failed |
| `LIMIT_CLAUDE_PER_DAY` | `3` | per user |
| `LIMIT_QWEN_PER_DAY` | `10` | per user |
| `LIMIT_CLAUDE_GLOBAL_PER_DAY` | `100` | all users together |

Metric: `brickedup_limit_rejections_total{generator, scope}` counts 429s from the limits.

## Tests

`cd src/api-service && uv run pytest -q -m "not integration"`. `tests/test_limits.py`: under and over the limit
(429, `Retry-After`, body), reset at UTC midnight (the clock is patched), separate Claude and Qwen budgets, the
global cap, IP fallback and `X-Forwarded-For`, malformed ids, what does and does not cost quota, counters on
fakeredis shared by two limiters, Redis down. `tests/test_jobs_redis.py`: two `JobStore`s on one fakeredis server
stand for two replicas: GET and cancel from the other replica (running and queued), capacity across both, TTL
expiry, a dead replica's job marked failed, Redis down (503).
