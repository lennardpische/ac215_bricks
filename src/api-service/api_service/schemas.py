"""Pydantic request and response models for /api/v1. Their examples are what /docs (OpenAPI) shows."""

import base64
import binascii
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Engine = Literal["massing", "studio", "brickspec"]
Mode = Literal["catalogue", "program", "generate"]
Generator = Literal["claude", "qwen-rag"]

# A photo the visitor attaches: the formats Claude reads, under its 5 MB limit for one image. The whole request must
# still fit MAX_BODY_BYTES (1 MB by default), so the frontend shrinks photos to 1568 px and under about 700 KB first.
PHOTO_MAX_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG\r\n\x1a\n",), "image/gif": (b"GIF87a", b"GIF89a"),
               "image/webp": (b"RIFF",)}
PHOTO_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp"}
_DATA_URL = re.compile(r"^data:(image/[a-z]+);base64,(.*)$", re.S)


def decode_photo(data_url: str) -> tuple[str, bytes]:
    """(media type, bytes) of a `data:image/...;base64,...` photo; ValueError when it is not a usable image."""
    m = _DATA_URL.match(data_url)
    if not m or m.group(1) not in PHOTO_TYPES:
        raise ValueError("`photo` must be a data URL of a JPEG, PNG, GIF or WebP image (data:image/jpeg;base64,...)")
    try:
        data = base64.b64decode(m.group(2), validate=True)
    except (binascii.Error, ValueError) as e:
        raise ValueError("`photo` is not valid base64") from e
    if len(data) > PHOTO_MAX_BYTES:
        raise ValueError(f"`photo` is {len(data) / 1e6:.1f} MB; the limit is 5 MB")
    if not data.startswith(PHOTO_TYPES[m.group(1)]) or (m.group(1) == "image/webp" and data[8:12] != b"WEBP"):
        raise ValueError(f"`photo` says {m.group(1)} but its bytes are not that kind of image")
    return m.group(1), data

STEPPED_TOWER = """module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Stepped tower", city: "Example",
    scheme: { wall: 71, trim: 72, roof: 72, base: 72, glass: 41 },
    site: { width: 40, depth: 40, height: 90 },
    facade(b, ctx) { return b.layer < 2 ? 72 : 71; },
    build() {
      return union(
        prism({ footprint: rect(0, 0, 40, 40), y0: 0, height: 20 }),
        prism({ footprint: rect(6, 6, 28, 28), y0: 20, height: 50 }),
        prism({ footprint: rect(12, 12, 16, 16), y0: 70, height: 20 })
      );
    }
  };
};
"""


class AgentOptions(BaseModel):
    """engine=brickspec only: the student agent's budget (src/generator, `generator generate --engine brickspec`)."""

    model_config = ConfigDict(extra="forbid")

    n: int = Field(4, ge=1, le=16, description="samples per student round (best-of-N)")
    repair_rounds: int = Field(2, ge=0, le=5, description="student repair rounds after round 0 (prompt + best + its defects)")
    fallback: Literal["none", "teacher"] = Field("none", description="`teacher`: escalate to the LLM teacher when the student stays below "
                                                 "the bar; accepted teacher specs go to $DATA_DIR/distill/escalations.jsonl")


class PredictRequest(BaseModel):
    """One prediction: a model built from a catalogue key, from program source, or by the LLM generator.

    `mode` may be omitted: it is `catalogue` when `building` is set, `program` when `program` is set, and
    `generate` when only `name` (and optionally `spec`) is set. Exactly one input is allowed.
    """

    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"building": "washington", "engine": "massing", "target": 1500}]})

    engine: Engine = Field("massing", description="`massing` (model 0: solids voxelised and tiled), `studio` (Brick Studio design language) or "
                           "`brickspec` (mode=generate only: the fine-tuned student agent writes BrickSpec JSON for the real footprint)")
    mode: Mode | None = Field(None, description="catalogue | program | generate; inferred from the inputs when omitted")
    building: str | None = Field(None, description="mode=catalogue: a key from GET /api/v1/models for this engine", examples=["washington"],
                                 max_length=128)
    program: str | None = Field(None, description="mode=program: program source text (massing: see compiler js/ENCODING.md; studio: a CommonJS "
                                "module exporting {key, title, design(B, Math)}). At most PROGRAM_MAX_BYTES (200 KB); it is run as code, see docs/API.md")
    name: str | None = Field(None, description="mode=generate: the building to design (e.g. 'Lowell House'); mode=program: optional key for the program",
                             max_length=200, examples=["Lowell House"])
    spec: dict[str, Any] | None = Field(None, description="mode=generate: optional building spec (the buildings-dataset record: height_m, footprint_m, ...)")
    target: int = Field(1500, ge=60, le=20000, description="piece budget; 60..20000 is the range the compiler clamps to, 1500 the benchmark budget")
    version: str = Field("0", pattern=r"^[0-9]{1,3}$", description="compiler version flag (0 = Milestone 1 baseline)")
    force: bool = Field(False, description="recompile even when this exact input is cached")
    agent: AgentOptions | None = Field(None, description="engine=brickspec: student agent options {n, repair_rounds, fallback}")
    generator: Generator | None = Field(None, description="mode=generate, optional: `claude` (the LLM generator, engine massing or "
                                        "studio) or `qwen-rag` (our fine-tuned Qwen student, i.e. engine=brickspec; engine may then be "
                                        "omitted). Each has its own daily limit, see GET /api/v1/limits")
    photo: str | None = Field(None, max_length=PHOTO_MAX_BYTES * 4 // 3 + 100,
                              description="mode=generate, engine=studio (Claude's designer), optional: the visitor's photo of the "
                              "building as a data URL (JPEG, PNG, GIF or WebP; the request must fit MAX_BODY_BYTES, 1 MB by default). The designer treats it as the main "
                              "reference. It is deleted when the job ends and never stored with the job.")

    @model_validator(mode="after")
    def _one_input(self):
        if self.generator == "qwen-rag":
            if "engine" in self.model_fields_set and self.engine != "brickspec":
                raise ValueError("generator=qwen-rag runs engine=brickspec; leave `engine` out or set it to brickspec")
            self.engine = "brickspec"
        elif self.generator == "claude" and self.engine == "brickspec":
            raise ValueError("generator=claude runs engine massing or studio, not brickspec (that is generator=qwen-rag)")
        given = [k for k in ("building", "program") if getattr(self, k) is not None]
        if len(given) > 1:
            raise ValueError("give only one of `building` or `program`")
        if self.mode is None:
            self.mode = "catalogue" if self.building is not None else "program" if self.program is not None else "generate" if self.name else None
        if self.mode is None:
            raise ValueError("give `building` (mode=catalogue), `program` (mode=program) or `name` (mode=generate)")
        need = {"catalogue": "building", "program": "program", "generate": "name"}[self.mode]
        if not getattr(self, need):
            raise ValueError(f"mode={self.mode} needs `{need}`")
        if self.mode == "generate" and (self.building is not None or self.program is not None):
            raise ValueError("mode=generate takes `name` (and optional `spec`), not `building` or `program`")
        if self.engine == "brickspec" and self.mode != "generate":
            raise ValueError("engine=brickspec is for mode=generate (the student agent); catalogue and program use massing or studio")
        if self.agent is not None and self.engine != "brickspec":
            raise ValueError("`agent` options are for engine=brickspec")
        if self.generator is not None and self.mode != "generate":
            raise ValueError("`generator` is for mode=generate")
        if self.photo is not None:
            if self.mode != "generate" or self.engine != "studio":
                raise ValueError("`photo` is for mode=generate with engine=studio (Claude's designer looks at photos; Qwen reads text only)")
            decode_photo(self.photo)
        return self


class Validation(BaseModel):
    valid: bool | None = Field(None, description="the validator's verdict")
    score: float | None = Field(None, description="0-100")
    collisions: int | None = None
    floating: int | None = None
    disconnected: int | None = None
    weak: int | None = None
    errors: list[Any] | None = None
    warnings: list[Any] | None = None


class PredictResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "run_id": "v1-massing-washington-t1500-v0", "key": "washington", "name": "Washington Monument 1:144", "engine": "massing",
        "mode": "catalogue", "cached": False, "pieces": 1455, "score": 95, "valid": True, "scale": "1:144", "colours": 2, "dropped_cells": 0,
        "target": 1500, "lively": None,
        "validation": {"valid": True, "score": 95, "collisions": 0, "floating": 0, "disconnected": 0, "weak": 0, "errors": [], "warnings": []},
        "files": {"model": "/api/outputs/v1-massing-washington-t1500-v0/washington/model.json",
                  "validation": "/api/outputs/v1-massing-washington-t1500-v0/washington/validation.json",
                  "ldr": "/api/outputs/v1-massing-washington-t1500-v0/washington/washington.ldr",
                  "parts": "/api/outputs/v1-massing-washington-t1500-v0/washington/washington-parts.csv"},
        "compile_seconds": 2.4, "request_id": "4f1c2b0e9a7d4c55b1e3f0a2d6c8e9b1"}]})

    run_id: str = Field(description="output folder under $DATA_DIR/outputs/; also the cache key")
    key: str = Field(description="the building key the compiler wrote outputs under")
    name: str
    engine: Engine
    mode: Mode
    cached: bool = Field(description="true when the files were already on disk and nothing was compiled")
    pieces: int
    score: float | None
    valid: bool | None
    scale: str | float | None = Field(None, description="model scale, e.g. \"1:2634\" for massing")
    colours: int | None = None
    dropped_cells: int | None = None
    target: int | None = None
    lively: dict[str, Any] | None = Field(None, description="studio only: the liveliness metrics from validation.json")
    validation: Validation
    files: dict[str, str] = Field(description="URLs (relative to the service) of model.json, validation.json, the .ldr and the parts CSV")
    compile_seconds: float = Field(0.0, description="compiler subprocess time; 0 when cached")
    request_id: str | None = None
    generator: dict[str, Any] | None = Field(None, description="mode=generate: the generator's summary.json")
    program_source: str | None = Field(None, description="mode=generate: the program the generator wrote (massing/studio)")
    brickspec: Any | None = Field(None, description="engine=brickspec: the winning BrickSpec object")
    agent: dict[str, Any] | None = Field(None, description="engine=brickspec: {candidates_tried, rounds, best_score, shape_iou, silhouette_error, "
                                         "winner, escalated, escalation_accepted, stop_reason, defects}")
    log: str | None = Field(None, description="compiler log, last 4000 characters")


class ProgramInfo(BaseModel):
    key: str
    name: str
    city: str = ""


class EngineInfo(BaseModel):
    available: bool = Field(description="whether this build's compiler supports the engine")
    reason: str | None = Field(None, description="why not, when unavailable")
    programs: list[ProgramInfo]


class ModelsResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "engines": {"massing": {"available": True, "reason": None, "programs": [{"key": "cctv", "name": "CCTV Headquarters", "city": "Beijing"}]},
                    "studio": {"available": False, "reason": "the installed compiler has no --engine studio", "programs": []}},
        "modes": {"catalogue": True, "program": True, "generate": False},
        "limits": {"program_max_bytes": 200000, "program_timeout_s": 60, "target_min": 60, "target_max": 20000}}]})

    engines: dict[str, EngineInfo]
    modes: dict[str, bool] = Field(description="which modes this deployment serves (generate needs ENABLE_GENERATE and the generator CLI)")
    limits: dict[str, float]


class ErrorResponse(BaseModel):
    detail: Any = Field(description="a message, or {error, log} for compiler failures")


class JobError(BaseModel):
    status: int = Field(description="the HTTP status /api/v1/predict would have answered (502 generator failed, 504 timed out, ...)")
    detail: Any = Field(description="what /api/v1/predict would have put in `detail`: a message, or {error, log}")


class JobResponse(BaseModel):
    """A generate job (POST/GET/DELETE /api/v1/jobs). docs/milestone4/GENERATE-JOBS.md has the contract."""
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "id": "j-3f9c2a71b04e", "status": "running", "stage": "generating", "message": "Writing the program",
        "request": {"mode": "generate", "name": "Lowell House", "engine": "studio"}, "created_at": "2026-11-28T15:04:05Z",
        "updated_at": "2026-11-28T15:04:06Z", "elapsed_s": 26.4, "result": None, "error": None}]})

    id: str = Field(description="j- plus 12 hex characters; the build's own run id is in result.run_id")
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]
    stage: Literal["generating", "compiling"] | None = Field(None, description="while running: the LLM writes the program, then the compiler builds it")
    message: str | None = Field(None, description="one human-readable line about progress")
    request: dict[str, Any]
    created_at: str
    updated_at: str
    elapsed_s: float
    result: PredictResponse | None = Field(None, description="when succeeded: exactly the body POST /api/v1/predict returns")
    error: JobError | None = Field(None, description="when failed")


class LimitExceededResponse(BaseModel):
    """429 from POST /api/v1/jobs or /api/v1/predict (mode=generate): a daily limit is used up. Header Retry-After has
    the same seconds as retry_after_s."""
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "detail": "You have used today's 3 Claude builds. Qwen + RAG has its own daily budget.", "limit": "claude_per_user",
        "generator": "claude", "scope": "user", "max": 3, "used": 3, "remaining": 0, "reset_at": "2026-12-11T00:00:00Z",
        "retry_after_s": 31415}]})

    detail: str = Field(description="one sentence for the user")
    limit: Literal["claude_per_user", "claude_global", "qwen_per_user"]
    generator: Literal["claude", "qwen"]
    scope: Literal["user", "global"]
    max: int = Field(description="the limit: generations per UTC day")
    used: int
    remaining: int = 0
    reset_at: str = Field(description="the next UTC midnight, when the counts start again")
    retry_after_s: int


class GlobalQuota(BaseModel):
    limit: int
    used: int
    remaining: int


class GeneratorQuota(BaseModel):
    label: str = Field(description="what the frontend calls it: Claude, Qwen + RAG")
    limit: int | None = Field(description="per-user generations per UTC day; null = unlimited")
    used: int = Field(description="this user's generations today")
    remaining: int | None = Field(description="what this user can still start today: the smaller of the per-user and global "
                                  "remainders; null = unlimited")
    global_: GlobalQuota | None = Field(None, alias="global", description="the all-users cap (claude only); null when there is none")


class LimitsResponse(BaseModel):
    """GET /api/v1/limits: the caller's remaining generations today, per generator (same user id rules as POST)."""
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "day": "2026-12-10", "reset_at": "2026-12-11T00:00:00Z", "retry_after_s": 31415, "user_source": "header",
        "generators": {"claude": {"label": "Claude", "limit": 3, "used": 1, "remaining": 2, "global": {"limit": 100, "used": 41, "remaining": 59}},
                       "qwen": {"label": "Qwen + RAG", "limit": 10, "used": 0, "remaining": 10, "global": None}}}]})

    day: str = Field(description="the UTC day the counts are for, YYYY-MM-DD")
    reset_at: str
    retry_after_s: int
    user_source: Literal["header", "ip"] = Field(description="`header`: counted by X-User-Id; `ip`: no header, counted by client IP")
    generators: dict[str, GeneratorQuota]
