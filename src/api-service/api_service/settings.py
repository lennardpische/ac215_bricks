"""Configuration, all from environment variables (compose loads .env; Cloud Run sets them with --set-env-vars).

DATA_DIR            root of the shared data folder: /data in the container, ./data on a laptop
LOCK_DIR            where the per-run lock files go (default $DATA_DIR/outputs/.locks). Set it to local disk
                    (e.g. /tmp/brickedup-locks) when DATA_DIR is a gcsfuse / Cloud Storage volume: flock does not work there
PORT                port uvicorn listens on (Cloud Run sets it; default 8000, which compose maps)
COMPILER_TIMEOUT    seconds one `compiler pipeline` run may take before it is killed (default 120)
PROGRAM_TIMEOUT     seconds for a run of user-submitted program source (default 60; it is untrusted code)
PROGRAM_MAX_BYTES   largest program source /api/v1/predict accepts, in bytes (default 200000 = 200 KB)
MAX_BODY_BYTES      largest request body any route accepts (default 1000000); bigger gives 413
NODE_MAX_OLD_SPACE  MB of V8 heap the compiler's Node may use on untrusted programs (default 512)
ENABLE_GENERATE     "1"/"true" turns on mode=generate (the LLM generator; costs money). Default off -> 501
GENERATOR_CMD       the generator command (default `generator`, workstream D's CLI)
GENERATOR_MODEL     passed as --model when set
GENERATOR_TIMEOUT   seconds one generator run may take (default 900)
GENERATOR_FAKE_SCRIPT  path to a scripted-model file: the generator runs with --client fake (or --student-fake for
                    brickspec) instead of calling the LLM. For tests and CI only; still needs ENABLE_GENERATE=1
QWEN_URL            the Qwen student server (src/model-deploy). Set: engine brickspec samples from it (the generator
                    reads the same variable) and health reports brickspec available. Unset: brickspec needs torch here
JOBS_MAX_RUNNING    generate jobs (POST /api/v1/jobs) that run at once (default 2); the rest wait as `queued`
JOBS_MAX_QUEUED     queued jobs allowed on top of the running ones before POST answers 429 (default 10)
JOBS_TTL_S          seconds a finished job is kept for GET before it is forgotten (default 3600)
JOBS_POLL_S         how often (seconds) the replica running a job writes its heartbeat and checks for a cancel
                    requested on another replica (default 1)
JOBS_STALE_S        an active job whose heartbeat is older than this many seconds is marked failed: the replica
                    running it is gone (default 30)
REDIS_URL           e.g. redis://redis:6379/0. When set, jobs and usage counters live in Redis and every API replica
                    shares them. Unset: both stay in this process's memory (one replica only). See state.py
LIMIT_CLAUDE_PER_DAY         Claude generations per user per UTC day (default 3; 0 = unlimited)
LIMIT_QWEN_PER_DAY           Qwen (engine=brickspec) generations per user per UTC day (default 10; 0 = unlimited)
LIMIT_CLAUDE_GLOBAL_PER_DAY  Claude generations per UTC day for all users together (default 100; 0 = unlimited).
                    Limits are counted on POST /api/v1/jobs and on POST /api/v1/predict with mode=generate; see limits.py
LOG_FORMAT          json (default; Cloud Logging structured logs) or text (for reading on a laptop)
LOG_LEVEL           INFO (default), DEBUG, WARNING, ...
GOOGLE_CLOUD_PROJECT  when set, trace ids are written in Cloud Logging's projects/<p>/traces/<id> form
ALLOWED_ORIGINS     comma-separated browser origins allowed to call the API (CORS): the frontend's address, e.g.
                    http://localhost:3000 locally, its Cloud Run URL in the cloud. Default http://localhost:3000
"""

import os
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", "./data"))


def outputs_dir() -> Path:
    return data_dir() / "outputs"


def lock_dir() -> Path:
    return Path(os.environ["LOCK_DIR"]) if os.environ.get("LOCK_DIR") else outputs_dir() / ".locks"


def port() -> int:
    return int(os.environ.get("PORT", "8000"))


def compiler_timeout() -> float:
    return float(os.environ.get("COMPILER_TIMEOUT", "120"))


def program_timeout() -> float:
    return float(os.environ.get("PROGRAM_TIMEOUT", "60"))


def program_max_bytes() -> int:
    return int(os.environ.get("PROGRAM_MAX_BYTES", "200000"))


def max_body_bytes() -> int:
    return int(os.environ.get("MAX_BODY_BYTES", "1000000"))


def node_max_old_space() -> int:
    return int(os.environ.get("NODE_MAX_OLD_SPACE", "512"))


def generate_enabled() -> bool:
    return os.environ.get("ENABLE_GENERATE", "").strip().lower() in ("1", "true", "yes", "on")


def generator_cmd() -> str:
    return os.environ.get("GENERATOR_CMD", "generator")


def generator_model() -> str | None:
    return os.environ.get("GENERATOR_MODEL") or None


def generator_lookup() -> str | None:
    """GENERATOR_LOOKUP: where the generator finds a building's spec (dataset | online | none); unset = its default."""
    return os.environ.get("GENERATOR_LOOKUP") or None


def generator_timeout() -> float:
    return float(os.environ.get("GENERATOR_TIMEOUT", "900"))


def log_format() -> str:
    return os.environ.get("LOG_FORMAT", "json").lower()


def log_level() -> str:
    return os.environ.get("LOG_LEVEL", "INFO").upper()


def allowed_origins() -> list[str]:
    raw = os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000")
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


def gcp_project() -> str | None:
    return os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("GCP_PROJECT_ID") or None


def qwen_url() -> str | None:
    return os.environ.get("QWEN_URL") or None


def generator_fake_script() -> str | None:
    return os.environ.get("GENERATOR_FAKE_SCRIPT") or None


def jobs_max_running() -> int:
    return max(1, int(os.environ.get("JOBS_MAX_RUNNING", "2")))


def jobs_max_queued() -> int:
    return max(0, int(os.environ.get("JOBS_MAX_QUEUED", "10")))


def jobs_ttl_s() -> float:
    return float(os.environ.get("JOBS_TTL_S", "3600"))


def jobs_poll_s() -> float:
    return max(0.05, float(os.environ.get("JOBS_POLL_S", "1")))


def jobs_stale_s() -> float:
    return float(os.environ.get("JOBS_STALE_S", "30"))


def redis_url() -> str | None:
    return os.environ.get("REDIS_URL", "").strip() or None


def _limit(name: str, default: int) -> int:
    return max(0, int(os.environ.get(name, str(default))))


def limit_claude_per_day() -> int:
    return _limit("LIMIT_CLAUDE_PER_DAY", 3)


def limit_qwen_per_day() -> int:
    return _limit("LIMIT_QWEN_PER_DAY", 10)


def limit_claude_global_per_day() -> int:
    return _limit("LIMIT_CLAUDE_GLOBAL_PER_DAY", 100)
