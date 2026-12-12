"""The four container steps, defined once and used by both runners.

`pipeline.py` turns each Step into a KFP container component (Vertex AI Pipelines); `local.py` turns the same
Step into a `docker compose run` (or `uv run`) command. Change a step's command here and both change together.

ASSUMED CLIs. The step CLIs belong to other Milestone 3 workstreams (docs/milestone3/PLAN.md) and were not
finished when this was written. What each step assumes:

  collect     data-collector --data-dir D scrape --sources buildings --snapshot-id S --limit N
              (workstream E; the existing CLI plus the new `buildings` source) -> D/raw/S/buildings/buildings.jsonl
  preprocess  data-builder --data-dir D build --snapshot-id S --version V --n N
              (workstream F, model-training image) -> D/processed/train/V/{train,val,test}.jsonl
  train       trainer --data-dir D train --dataset V --run-name R --max-steps K
              (workstream G, model-training image) -> D/models/R/ (adapter, metrics)
  evaluate    model-evaluation --data-dir D evaluate --dataset V --run-name R --split test
              (workstream I) -> D/models/R/eval.json containing at least {"validity_rate": float}
              (or {"n": int, "valid": int}; see gate.py)

If a real CLI differs, edit only the `command`/`args` of that Step below, then `ml-workflow compile` again.

Tokens: an arg written "{name}" is replaced by the pipeline parameter `name` (a KFP placeholder on Vertex, a
string locally). Only whole-token substitution is used, so the compiled spec needs no string concatenation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PIPELINE_NAME = "brickedup-train"   # here, not in pipeline.py, so trigger.py can use it without importing kfp

# Pipeline parameters every step can reference, with their defaults. Kept as plain values so the CLI, the
# pipeline signature and the local runner agree.
DEFAULT_PARAMS: dict[str, object] = {
    # Vertex mounts gs://<bucket> at /gcs/<bucket> (Cloud Storage FUSE). The trailing /data matters: the
    # bucket keeps processed/ and models/ under data/, which is what vertex/submit_job.py passes and where
    # spec-v5 and the three completed training runs actually live. Without it every step builds a second
    # tree at the bucket root, ignoring the existing datasets and writing models where nothing looks.
    "data_dir": "/gcs/ac215-bricks-data/data",
    "snapshot_id": "m3-buildings",
    "scrape_limit": 50,
    # `preprocess` BUILDS this dataset, it does not read one, so this name is an output path. It must not
    # be a curated dataset name (v1, train-v1, spec-v3/4/5, distill-r1): pointing it at one makes the
    # pipeline overwrite a hand-built corpus with whatever this run scraped. That happened once --
    # dataset_version=spec-v5 and scrape_limit=5 replaced the 4280-row spec-v5 in the bucket with a
    # 5-building rebuild. The pipeline gets its own namespace.
    "dataset_version": "pipeline-v1",
    # procedural programs preprocess generates. Every one is compiled through the real compiler with a scale
    # search (~15 s each at 4 workers), so data-builder's own default of 1500 took 83 minutes on both
    # Vertex attempts. scrape_limit does not cap this. Pass a small value (e.g. 40) for a smoke run.
    "n_procedural": 1500,
    "run_name": "lora-v1",
    "max_steps": 300,
    # the config the three completed Vertex CustomJobs used. Without --config the trainer falls back to
    # TrainConfig dataclass defaults, i.e. a recipe with no evidence behind it.
    "train_config": "configs/vertex-l4-qwen1.5b.json",
    "validity_threshold": 0.8,
    # mean footprint IoU on the test split (eval.json mean_footprint_iou); docs/milestone5/THRESHOLDS.md says why 0.7
    "footprint_iou_threshold": 0.7,
}

TOKEN = re.compile(r"^\{([a-z_]+)\}$")


@dataclass(frozen=True)
class Step:
    name: str                 # KFP task name and local step name
    service: str              # docker-compose service == Artifact Registry image name
    command: list[str]        # the image's entrypoint (explicit, so Vertex does not rely on ENTRYPOINT)
    args: list[str]           # literals and "{param}" tokens
    after: list[str] = field(default_factory=list)
    gpu: bool = False         # train asks for an accelerator on Vertex
    cache: bool = True        # collect hits the network, so it is never cached

    def params(self) -> list[str]:
        return [m.group(1) for a in self.args if (m := TOKEN.match(a))]

    def render(self, values: dict[str, object]) -> list[object]:
        """Args with every "{param}" token replaced by values[param] (a str locally, a placeholder on KFP)."""
        out: list[object] = []
        for a in self.args:
            m = TOKEN.match(a)
            out.append(values[m.group(1)] if m else a)
        return out


STEPS: list[Step] = [
    # A snapshot is immutable (data-collector's own contract), so collect reuses one that is already complete
    # instead of scraping over it. That is what lets the new-data trigger (trigger.py) train on the snapshot
    # someone published: without it the first step would replace that data with a fresh scrape. To scrape
    # again, pass a new snapshot_id. Same shell-entrypoint shape as infer, args positional.
    Step(
        name="collect",
        service="data-collector",
        command=["sh", "-c",
                 'set -eu; D=$1; S=$2; N=$3; R="$D/raw/$S"; '
                 'if [ -s "$R/buildings/buildings.jsonl" ] && [ -f "$R/manifest.json" ] '
                 '&& ! grep -q \'"status": "failed"\' "$R/manifest.json"; then '
                 'echo "snapshot $S is complete: reusing it, not scraping"; '
                 'else data-collector --data-dir "$D" scrape --sources buildings --snapshot-id "$S" --limit "$N"; fi',
                 "collect"],
        args=["{data_dir}", "{snapshot_id}", "{scrape_limit}"],
        cache=False,
    ),
    Step(
        name="preprocess",
        service="model-training",
        command=["data-builder"],
        args=["--data-dir", "{data_dir}", "build", "--snapshot-id", "{snapshot_id}",
              "--version", "{dataset_version}", "--n", "{n_procedural}"],
        after=["collect"],
    ),
    Step(
        name="train",
        service="model-training",
        command=["trainer"],
        args=["--data-dir", "{data_dir}", "train", "--dataset", "{dataset_version}",
              "--run-name", "{run_name}", "--max-steps", "{max_steps}",
              "--config", "{train_config}"],
        after=["preprocess"],
        gpu=True,
    ),
    # ---- item 4: the step that gives `evaluate` something to read.
    # `trainer train` writes an adapter but no predictions; `model-evaluation evaluate` reads
    # models/<R>/predictions/<split>.jsonl and exits 3 when it is absent, so the gate cannot pass on
    # nothing. `trainer evaluate` generates exactly the right rows ({id, prompt, program, gen_seconds};
    # model-evaluation keys on `id` and accepts the program under `program`) but writes them to
    # <out-dir>/results.jsonl. The only gap is the filename, so this step runs the generation and then
    # puts the file where the contract says it lives.
    #
    # The entrypoint is overridden to a shell because that rename has to happen in the same container:
    # the args are positional ($1..$3) so every one stays an exact "{param}" token for Step.render.
    # `trainer evaluate` takes no --data-dir (cli.py routes it straight to infer.main), hence absolute
    # paths built here.
    Step(
        name="infer",
        service="model-training",
        command=["sh", "-c",
                 'set -eu; D=$1; V=$2; R=$3; P="$D/models/$R/predictions"; '
                 'trainer evaluate --adapter "$D/models/$R/adapter" '
                 '--split "$D/processed/train/$V/test.jsonl" --out-dir "$P"; '
                 'mv "$P/results.jsonl" "$P/test.jsonl"',
                 "infer"],
        args=["{data_dir}", "{dataset_version}", "{run_name}"],
        after=["train"],
        gpu=True,
    ),
    Step(
        name="evaluate",
        service="model-evaluation",
        command=["model-evaluation"],
        args=["--data-dir", "{data_dir}", "evaluate", "--dataset", "{dataset_version}",
              "--run-name", "{run_name}", "--split", "test"],
        after=["infer"],
    ),
]

STEP_BY_NAME = {s.name: s for s in STEPS}
SERVICES = sorted({s.service for s in STEPS} | {"ml-workflow"})


def image_uri(service: str, registry: str, tag: str) -> str:
    """<region>-docker.pkg.dev/<project>/<repo>/<service>:<tag> (Artifact Registry)."""
    return f"{registry.rstrip('/')}/{service}:{tag}"
