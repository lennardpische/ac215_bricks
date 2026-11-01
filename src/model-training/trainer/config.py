"""Training configuration: one dataclass, filled from defaults < JSON config file < CLI flags.

    brickedup-train --config configs/vertex-l4-1.5b.json --epochs 2 --run-name my-run
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BASE_MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
DEFAULT_TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


@dataclass
class TrainConfig:
    # data (training-data contract: $DATA_DIR/processed/train/<version>/{train,val}.jsonl)
    data_dir: str = "./data"
    data_version: str = "latest"
    train_file: str | None = None          # explicit paths override data_dir/data_version
    val_file: str | None = None
    max_train_examples: int | None = None
    max_val_examples: int | None = None
    # model
    base_model: str = DEFAULT_BASE_MODEL
    max_length: int = 2048                 # examples longer than this are dropped, never truncated
    # LoRA / QLoRA
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    target_modules: list[str] = field(default_factory=lambda: list(DEFAULT_TARGET_MODULES))
    qlora: bool = False                    # 4-bit NF4 base weights; CUDA + bitsandbytes only
    # optimisation
    epochs: float = 3.0
    max_steps: int = -1                    # >0 overrides epochs
    max_train_minutes: float | None = None # stop training (cleanly: eval + save) after this wall time
    learning_rate: float = 2e-4
    warmup_ratio: float = 0.03
    weight_decay: float = 0.0
    batch_size: int = 4
    grad_accum: int = 4
    lr_scheduler: str = "cosine"
    gradient_checkpointing: bool = False
    seed: int = 215
    device: str = "auto"                   # auto | cuda | mps | cpu
    dtype: str = "auto"                    # auto (bf16 on cuda, fp32 elsewhere) | fp32 | bf16 ; LoRA weights stay fp32
    # logging / eval
    logging_steps: int = 5
    eval_steps: int = 50
    n_samples: int = 4                     # val prompts to generate for the W&B samples table
    sample_max_new_tokens: int = 768
    compile_samples: bool = False          # run generated samples through the compiler (needs node)
    compiler_dir: str | None = None
    wandb_project: str = "brickedup"
    wandb_entity: str | None = None
    wandb: bool = True                     # WANDB_MODE=offline/disabled is honoured by wandb itself
    # outputs
    run_name: str | None = None
    output_dir: str | None = None          # default $DATA_DIR/models/<run-name>
    gcs_uri: str | None = None             # gs://bucket/prefix ; also $GCS_MODEL_URI or Vertex's $AIP_MODEL_DIR

    def resolve(self) -> "TrainConfig":
        if self.run_name is None:
            short = self.base_model.split("/")[-1].lower()
            self.run_name = f"{short}-lora-r{self.lora_r}-{time.strftime('%Y%m%d-%H%M%S')}"
        if self.output_dir is None:
            self.output_dir = str(Path(self.data_dir) / "models" / self.run_name)
        if self.gcs_uri is None:
            self.gcs_uri = os.environ.get("GCS_MODEL_URI") or os.environ.get("AIP_MODEL_DIR") or None
        if self.train_file is None or self.val_file is None:
            base = Path(self.data_dir) / "processed" / "train" / self.data_version
            if self.data_version == "latest" and (Path(self.data_dir) / "processed" / "train" / "LATEST").exists():
                v = (Path(self.data_dir) / "processed" / "train" / "LATEST").read_text().strip()
                base = Path(self.data_dir) / "processed" / "train" / v
            self.train_file = self.train_file or str(base / "train.jsonl")
            self.val_file = self.val_file or str(base / "val.jsonl")
        return self

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def _bool(s: str) -> bool:
    if s.lower() in ("1", "true", "yes", "y", "on"):
        return True
    if s.lower() in ("0", "false", "no", "n", "off"):
        return False
    raise argparse.ArgumentTypeError(f"not a boolean: {s}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="brickedup-train", description="LoRA fine-tune: building spec -> massing program")
    p.add_argument("--config", help="JSON file of TrainConfig fields (CLI flags override it)")
    for f in dataclasses.fields(TrainConfig):
        flag = "--" + f.name.replace("_", "-")
        if f.name == "target_modules":
            p.add_argument(flag, help="comma-separated module names, or 'all-linear'")
        elif f.type in ("bool", bool):
            p.add_argument(flag, type=_bool, metavar="BOOL")
        elif f.type in ("int", int):
            p.add_argument(flag, type=int)
        elif f.type in ("float", float):
            p.add_argument(flag, type=float)
        elif "float" in str(f.type) and "None" in str(f.type):
            p.add_argument(flag, type=float)
        elif "int" in str(f.type) and "None" in str(f.type):
            p.add_argument(flag, type=int)
        else:
            p.add_argument(flag)
    return p


def parse_config(argv=None, env=None) -> TrainConfig:
    env = os.environ if env is None else env
    args = build_parser().parse_args(argv)
    values: dict = {}
    if env.get("DATA_DIR"):
        values["data_dir"] = env["DATA_DIR"]
    if args.config:
        values.update(json.loads(Path(args.config).read_text()))
    for f in dataclasses.fields(TrainConfig):
        v = getattr(args, f.name, None)
        if v is not None:
            values[f.name] = v
    tm = values.get("target_modules")
    if isinstance(tm, str):
        values["target_modules"] = tm if tm == "all-linear" else [s.strip() for s in tm.split(",") if s.strip()]
    unknown = set(values) - {f.name for f in dataclasses.fields(TrainConfig)}
    if unknown:
        raise ValueError(f"unknown config keys: {sorted(unknown)}")
    return TrainConfig(**values).resolve()
