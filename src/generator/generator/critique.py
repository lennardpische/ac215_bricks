"""Stage 5 (critique) and the quality number keep-best ranks by.

Now: a metrics critic (deterministic): piece count vs target, validation score and errors, compiled size vs the
spec's height and footprint. The design note's critic is a separate VLM call that compares renders with
reference photos; `Critic` is the hook for it: anything with `critique(spec, result, target) -> Critique`.
`RenderCritic` shows the intended shape and is not implemented (renders go through studio/tools/render-queue.js,
which is outside this container).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .compile import CompileResult
from .spec import footprint_bbox


@dataclass
class Critique:
    defects: list[str]
    quality: float                     # 0..100, higher is better; what keep-best compares
    parts: dict = field(default_factory=dict)
    done: bool = False                 # nothing left worth a revision round


def quality(spec: dict, res: CompileResult, target: int) -> tuple[float, dict]:
    """0..100. Failed compile = 0. Otherwise the validator's score, scaled down by how far the piece count is from
    the target and the size from the spec, and halved if invalid. Each factor is reported so the trace explains it."""
    if not res.ok:
        return 0.0, {"compiled": False}
    parts: dict = {"validator": res.score}
    piece_err = abs(res.pieces - target) / max(target, 1)
    parts["piece_err"] = round(piece_err, 3)
    q = res.score * (1.0 - 0.5 * min(piece_err, 1.0))
    dim = dimension_errors(spec, res)
    if dim:
        worst = max(dim.values())
        parts["dim_err"] = {k: round(v, 3) for k, v in dim.items()}
        q *= 1.0 - 0.5 * min(worst, 1.0)
    if not res.valid:
        q *= 0.5
        parts["invalid_penalty"] = 0.5
    return round(q, 2), parts


def dimension_errors(spec: dict, res: CompileResult) -> dict[str, float]:
    """Relative error of the compiled model's height and plan extent vs the spec (only what both sides have)."""
    if not res.size_m:
        return {}
    out = {}
    if spec.get("height_m"):
        out["height"] = abs(res.size_m["height"] - float(spec["height_m"])) / float(spec["height_m"])
    bb = footprint_bbox(spec)
    if bb:
        # compare sorted extents so a footprint drawn rotated 90 degrees is not punished
        want, got = sorted(bb), sorted([res.size_m["width"], res.size_m["depth"]])
        out["plan"] = max(abs(g - w) / max(w, 1.0) for g, w in zip(got, want))
    return out


class Critic(Protocol):
    def critique(self, spec: dict, res: CompileResult, target: int) -> Critique: ...


class MetricsCritic:
    def __init__(self, piece_tol: float = 0.15, dim_tol: float = 0.15, score_ok: float = 90.0):
        self.piece_tol, self.dim_tol, self.score_ok = piece_tol, dim_tol, score_ok

    def critique(self, spec: dict, res: CompileResult, target: int) -> Critique:
        q, parts = quality(spec, res, target)
        defects: list[str] = []
        if not res.valid:
            defects.append("the model is INVALID: " + "; ".join(res.errors[:5]))
        for k in ("floating", "disconnected", "collisions"):
            if res.counts.get(k):
                defects.append(f"{res.counts[k]} {k} part(s): every part must connect to the ground through studs")
        if res.score < self.score_ok:
            defects.append(f"validation score {res.score:.0f}/100 is below {self.score_ok:.0f}: reduce weak joints and "
                           "unsupported overhangs")
        err = (res.pieces - target) / max(target, 1)
        if abs(err) > self.piece_tol:
            defects.append(f"{res.pieces} pieces vs a target of {target} ({err:+.0%}): "
                           + ("simplify fine detail" if err > 0 else "the shape is too coarse for the budget; add the "
                              "missing features"))
        for k, e in dimension_errors(spec, res).items():
            if e > self.dim_tol:
                want = spec["height_m"] if k == "height" else "x".join(f"{v:.0f}" for v in footprint_bbox(spec))
                got = res.size_m["height"] if k == "height" else f"{res.size_m['width']:.0f}x{res.size_m['depth']:.0f}"
                defects.append(f"{k} is {got} m but the spec says {want} m ({e:.0%} off): fix the program's dimensions "
                               "(site and solids, in metres)")
        return Critique(defects=defects, quality=q, parts=parts, done=not defects)


class RenderCritic:
    """Hook for the design note's critic: render fixed views, ask a separate VLM call (fresh context) for located
    defects tagged geometry/proportion/colour/detail/setting and a 1-10 likeness per view. Not implemented."""

    def __init__(self, renderer, vlm):
        self.renderer, self.vlm = renderer, vlm

    def critique(self, spec: dict, res: CompileResult, target: int) -> Critique:
        raise NotImplementedError("render-based critique needs the render queue (workstream C); use MetricsCritic")
