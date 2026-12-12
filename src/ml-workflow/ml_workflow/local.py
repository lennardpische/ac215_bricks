"""Run the pipeline without GCP: the same Steps, in DAG order, as local commands.

Two ways to run a step:
  compose  docker compose run --rm --entrypoint <cmd> <service> <args>    (the containers, /data = ./data)
  uv       uv run --directory src/<service> <cmd> <args>                  (no Docker; data_dir = <repo>/data)

Then the deploy gate runs in-process (gate.py), exactly the code the Vertex `deploy-gate` component runs.
A failing step stops the run with its exit code, like `make run`.
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, TextIO

from . import gate
from .steps import DEFAULT_PARAMS, STEPS, Step


def find_repo_root(start: Path | None = None) -> Path:
    for p in [start or Path.cwd(), *(start or Path.cwd()).parents]:
        if (p / "docker-compose.yml").exists() and (p / "src").is_dir():
            return p
    here = Path(__file__).resolve()
    return here.parents[3]  # src/ml-workflow/ml_workflow/local.py -> repo


def topo_order(steps: list[Step]) -> list[Step]:
    """Kahn's algorithm; raises on a cycle or a dangling dependency."""
    names = {s.name for s in steps}
    for s in steps:
        missing = set(s.after) - names
        if missing:
            raise ValueError(f"step {s.name} depends on unknown steps {sorted(missing)}")
    done: list[Step] = []
    left = list(steps)
    while left:
        ready = [s for s in left if all(a in {d.name for d in done} for a in s.after)]
        if not ready:
            raise ValueError(f"cycle among {[s.name for s in left]}")
        done += ready
        left = [s for s in left if s not in ready]
    return done


def step_command(step: Step, params: dict, mode: str, repo: Path) -> list[str]:
    args = [str(a) for a in step.render(params)]
    if mode == "compose":
        return ["docker", "compose", "run", "--rm", "--entrypoint", step.command[0], step.service, *step.command[1:], *args]
    if mode == "uv":
        return ["uv", "run", "--directory", str(repo / "src" / step.service), *step.command, *args]
    raise ValueError(f"unknown mode {mode!r}")


def run_local(
    params: dict | None = None,
    mode: str = "compose",
    dry_run: bool = False,
    only: list[str] | None = None,
    repo: Path | None = None,
    out: TextIO = sys.stdout,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    repo = repo or find_repo_root()
    host_data = repo / "data"
    p = dict(DEFAULT_PARAMS)
    # Inside the containers ./data is /data; with uv the tools see the host folder directly.
    p["data_dir"] = "/data" if mode == "compose" else str(host_data)
    p.update(params or {})

    def log(msg: str) -> None:
        print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", file=out, flush=True)

    order = topo_order(STEPS)
    log(f"ml-workflow local  mode={mode}  dry_run={dry_run}  repo={repo.name}/")
    log("params: " + "  ".join(f"{k}={p[k]}" for k in sorted(p)))
    log("DAG: " + " -> ".join(s.name for s in order) + " -> deploy-gate -> [passed] promote")

    for i, step in enumerate(order, 1):
        if only and step.name not in only:
            log(f"step {i}/{len(order)} {step.name}: skipped (not in --steps)")
            continue
        cmd = step_command(step, p, mode, repo)
        log(f"step {i}/{len(order)} {step.name} (after: {', '.join(step.after) or '-'})")
        log("  $ " + shlex.join(cmd))
        if dry_run:
            continue
        rc = runner(cmd, cwd=repo).returncode
        if rc != 0:
            log(f"  {step.name} failed with exit code {rc}; stopping")
            return rc
        log(f"  {step.name} ok")

    path = gate.eval_path(str(host_data), p["run_name"])
    threshold, iou_threshold = float(p["validity_threshold"]), float(p["footprint_iou_threshold"])
    log(f"deploy-gate: read <repo>/{path.relative_to(repo)}, pass if validity_rate >= {threshold}, "
        f"footprint IoU >= {iou_threshold} and not worse than models/production/")
    if dry_run:
        log("  dry run: gate not evaluated (no eval.json produced); promote runs only if it passes")
        log("done (dry run, nothing executed)")
        return 0
    passed, _, reason = gate.read_and_decide(str(host_data), p["run_name"], threshold, iou_threshold)
    log(f"  {reason}: {'PASSED' if passed else 'FAILED'}")
    if passed:
        log(f"promote: wrote {gate.promote(str(host_data), p['run_name'])}")
    else:
        log("promote: skipped (gate failed); production is unchanged")
    log("done")
    return 0
