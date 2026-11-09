"""LoRA / QLoRA fine-tuning: building spec -> massing program.

    # Vertex AI / CUDA (default base Qwen/Qwen2.5-Coder-1.5B-Instruct; QLoRA optional)
    brickedup-train --data-dir /gcs/<bucket>/data --data-version v1 --qlora true --run-name qwen15-r16

    # local smoke run (Apple Silicon / CPU, W&B offline)
    WANDB_MODE=offline brickedup-train --config configs/smoke-mac.json --data-dir ./data

Writes $DATA_DIR/models/<run-name>/:
    adapter/            LoRA weights (adapter_model.safetensors, adapter_config.json) + tokenizer
    run_card.json       config, data files + sha256, metrics, environment, timing, peak memory
    RUN_CARD.md         the same, for people
    metrics.jsonl/.csv  every logged step (train loss, lr, grad norm, eval loss)
    loss.png            train + eval loss curve
    samples.jsonl       val prompts -> generated programs (+ compile results if --compile-samples)
and, if a gs:// URI is configured (--gcs-uri, $GCS_MODEL_URI or Vertex's $AIP_MODEL_DIR), uploads that folder.
W&B (project `brickedup`): config, loss curves, eval loss, a samples table, the run card.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .config import TrainConfig, parse_config
from .data import PadCollator, encode_rows, extract_program, load_jsonl


# ---------------------------------------------------------------- memory guard
def rss_gb() -> float:
    """Peak resident set size of this process in GB (ru_maxrss is bytes on macOS, KB on Linux)."""
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 1e9 if sys.platform == "darwin" else r * 1024 / 1e9


def swap_used_gb() -> float | None:
    if sys.platform != "darwin":
        return None
    try:
        out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, timeout=5).stdout
        used = out.split("used =")[1].split()[0]                    # e.g. "1234.50M"
        return float(used[:-1]) / (1024 if used.endswith("M") else 1)
    except Exception:
        return None


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- plotting
def plot_loss(records: list[dict], path: Path, title: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    tr = [(r["step"], r["loss"]) for r in records if "loss" in r]
    ev = [(r["step"], r["eval_loss"]) for r in records if "eval_loss" in r]
    surface, ink, muted, grid = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=150)
    fig.patch.set_facecolor(surface)
    ax.set_facecolor(surface)
    if tr:
        ax.plot(*zip(*tr), color="#2a78d6", lw=2, label="train loss")
        ax.annotate(f"train {tr[-1][1]:.3f}", tr[-1], xytext=(6, -9), textcoords="offset points", color=ink, fontsize=8, va="center")
    if ev:
        ax.plot(*zip(*ev), color="#eb6834", lw=2, marker="o", ms=5, mec=surface, mew=1.5, label="eval loss (val)")
        ax.annotate(f"eval {ev[-1][1]:.3f}", ev[-1], xytext=(6, 9), textcoords="offset points", color=ink, fontsize=8, va="center")
    ax.set_xlabel("optimizer step", color=muted)
    ax.set_ylabel("cross-entropy (program tokens)", color=muted)
    ax.set_title(title, color=ink, fontsize=10, loc="left")
    ax.grid(True, color=grid, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(grid)
    ax.tick_params(colors=muted, labelsize=8)
    ax.margins(x=0.12)
    ax.legend(frameon=False, fontsize=8, labelcolor=ink)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=surface)
    plt.close(fig)


# ---------------------------------------------------------------- outputs
def write_metrics(records: list[dict], out: Path) -> None:
    with (out / "metrics.jsonl").open("w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    cols = ["step", "epoch", "loss", "eval_loss", "learning_rate", "grad_norm", "rss_gb", "elapsed_s"]
    with (out / "metrics.csv").open("w") as f:
        f.write(",".join(cols) + "\n")
        for r in records:
            f.write(",".join("" if r.get(c) is None else str(r.get(c)) for c in cols) + "\n")


def write_run_card_md(card: dict, path: Path) -> None:
    c, m = card["config"], card["metrics"]
    lines = [
        f"# Run card: {c['run_name']}", "",
        f"- base model: `{c['base_model']}`; method: {'QLoRA (4-bit NF4)' if card['env']['qlora_active'] else 'LoRA'} "
        f"r={c['lora_r']} alpha={c['lora_alpha']} dropout={c['lora_dropout']} targets={c['target_modules']}",
        f"- data: train {card['data']['n_train']} / val {card['data']['n_val']} examples "
        f"(dropped over max_length {c['max_length']}: {card['data']['dropped_train']} / {card['data']['dropped_val']})",
        f"- device: {card['env']['device']}; torch {card['env']['torch']}; transformers {card['env']['transformers']}; peft {card['env']['peft']}",
        f"- steps: {m.get('global_step')}; wall time {m.get('train_seconds')} s; peak RSS {m.get('peak_rss_gb')} GB",
        f"- train loss first/last: {m.get('first_train_loss')} -> {m.get('last_train_loss')}; "
        f"eval loss first/last: {m.get('first_eval_loss')} -> {m.get('final_eval_loss')}",
        f"- trainable params: {m.get('trainable_params')} of {m.get('total_params')}",
    ]
    if card.get("samples_summary"):
        lines.append(f"- samples: {json.dumps(card['samples_summary'])}")
    if card.get("aborted"):
        lines.append(f"- ABORTED: {card['aborted']}")
    lines += ["", "W&B: project `%s`, run `%s` (%s)." % (c["wandb_project"], c["run_name"], card["env"].get("wandb_mode"))]
    path.write_text("\n".join(lines) + "\n")


def upload_gcs(local: Path, uri: str) -> list[str]:
    """Upload a folder to gs://bucket/prefix (needs google-cloud-storage, the `gcs` extra)."""
    from google.cloud import storage

    assert uri.startswith("gs://"), uri
    bucket_name, _, prefix = uri[5:].partition("/")
    bucket = storage.Client().bucket(bucket_name)
    done = []
    for p in sorted(local.rglob("*")):
        if p.is_file() and "checkpoints" not in p.parts:
            name = "/".join(x for x in (prefix.rstrip("/"), str(p.relative_to(local))) if x)
            bucket.blob(name).upload_from_filename(str(p))
            done.append(f"gs://{bucket_name}/{name}")
    return done


# ---------------------------------------------------------------- training
def train(cfg: TrainConfig) -> dict:
    import torch
    import transformers
    import peft
    from transformers import (AutoModelForCausalLM, AutoTokenizer, Trainer, TrainerCallback, TrainingArguments,
                              set_seed)
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from datasets import Dataset

    from .best_of_n import compile_candidate
    from .infer import generate_program, pick_device

    t_start = time.time()
    set_seed(cfg.seed)
    device = pick_device(cfg.device)
    out = Path(cfg.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    print(f"[train] run {cfg.run_name} -> {out} (device {device})", flush=True)

    # ---- data
    train_rows = load_jsonl(cfg.train_file, cfg.max_train_examples)
    val_rows = load_jsonl(cfg.val_file, cfg.max_val_examples)
    tok = AutoTokenizer.from_pretrained(cfg.base_model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    train_enc, dropped_tr = encode_rows(tok, train_rows, cfg.max_length)
    val_enc, dropped_va = encode_rows(tok, val_rows, cfg.max_length)
    if not train_enc:
        raise SystemExit(f"no training examples fit max_length={cfg.max_length} (dropped {dropped_tr})")
    lens = [len(e["input_ids"]) for e in train_enc]
    print(f"[train] {len(train_enc)} train / {len(val_enc)} val examples; tokens/example min {min(lens)} "
          f"mean {sum(lens) // len(lens)} max {max(lens)}; dropped {dropped_tr}/{dropped_va}", flush=True)

    # ---- model
    qlora_active = bool(cfg.qlora and device == "cuda")
    if cfg.qlora and not qlora_active:
        print("[train] --qlora needs CUDA + bitsandbytes; falling back to plain LoRA", flush=True)
    kw = {}
    if qlora_active:
        from transformers import BitsAndBytesConfig

        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                       bnb_4bit_use_double_quant=True,
                                                       bnb_4bit_compute_dtype=torch.bfloat16)
        kw["device_map"] = {"": 0}
    dtype = {"fp32": torch.float32, "bf16": torch.bfloat16}.get(cfg.dtype) or (torch.bfloat16 if device == "cuda" else torch.float32)
    model = AutoModelForCausalLM.from_pretrained(cfg.base_model, dtype=dtype, **kw)
    if qlora_active:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=cfg.gradient_checkpointing)
    elif cfg.gradient_checkpointing:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    lcfg = LoraConfig(r=cfg.lora_r, lora_alpha=cfg.lora_alpha, lora_dropout=cfg.lora_dropout,
                      target_modules=cfg.target_modules, bias="none", task_type="CAUSAL_LM")
    model = get_peft_model(model, lcfg)
    for p_ in model.parameters():          # frozen base may be bf16; trainable LoRA weights always fp32
        if p_.requires_grad and p_.dtype != torch.float32:
            p_.data = p_.data.float()
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"[train] trainable params {trainable:,} / {total:,} ({100 * trainable / total:.2f}%)", flush=True)

    # ---- W&B (HF's WandbCallback reuses this run: config, loss, eval loss, lr, grad norm)
    use_wandb = cfg.wandb and os.environ.get("WANDB_MODE") != "disabled"
    wb = None
    if use_wandb:
        import wandb

        os.environ.setdefault("WANDB_PROJECT", cfg.wandb_project)
        os.environ.setdefault("WANDB_LOG_MODEL", "false")
        wb = wandb.init(project=cfg.wandb_project, entity=cfg.wandb_entity, name=cfg.run_name, dir=str(out),
                        config={**cfg.to_dict(), "n_train": len(train_enc), "n_val": len(val_enc), "device": device,
                                "qlora_active": qlora_active, "trainable_params": trainable, "total_params": total},
                        job_type="train", tags=["lora", "massing", device])

    # ---- metrics + memory guard
    records: list[dict] = []
    swap0 = swap_used_gb()
    max_swap_growth = float(os.environ.get("MAX_SWAP_GROWTH_GB", "4"))
    aborted = {"reason": None}
    t_train0 = [None]

    class Recorder(TrainerCallback):
        def on_log(self, args, state, control, logs=None, **k):
            if not logs:
                return
            r = {"step": state.global_step, "epoch": round(state.epoch or 0, 3), "rss_gb": round(rss_gb(), 2),
                 "elapsed_s": round(time.time() - t_start, 1)}
            r.update({k2: v for k2, v in logs.items() if isinstance(v, (int, float))})
            records.append(r)
            write_metrics(records, out)
            print(f"[train] {json.dumps(r)}", flush=True)

        def _swap_exceeded(self, state) -> bool:
            if swap0 is None or aborted["reason"]:
                return False
            s = swap_used_gb()
            if s is not None and s - swap0 > max_swap_growth:
                aborted["reason"] = f"swap grew {s - swap0:.1f} GB (> {max_swap_growth}) at step {state.global_step}"
                print(f"[train] ABORT: {aborted['reason']}", flush=True)
                return True
            return False

        def on_step_end(self, args, state, control, **k):
            if self._swap_exceeded(state):
                control.should_training_stop = True
            if cfg.max_train_minutes and t_train0[0] and time.time() - t_train0[0] > 60 * cfg.max_train_minutes:
                if not aborted.get("time_cap"):
                    aborted["time_cap"] = f"stopped at step {state.global_step}: max_train_minutes={cfg.max_train_minutes}"
                    print(f"[train] {aborted['time_cap']}", flush=True)
                control.should_training_stop = True

        def on_prediction_step(self, args, state, control, **k):
            # evaluation cannot be stopped through `control`; fail fast instead of thrashing the machine
            if not aborted["reason"] and self._swap_exceeded(state):
                raise MemoryError(aborted["reason"])

    # transformers 5 removed warmup_ratio; compute the same number of warmup steps ourselves
    import math

    total_steps = cfg.max_steps if cfg.max_steps > 0 else math.ceil(
        math.ceil(len(train_enc) / cfg.batch_size) / cfg.grad_accum * cfg.epochs)
    warmup_steps = int(math.ceil(cfg.warmup_ratio * total_steps))
    targs = TrainingArguments(
        output_dir=str(out / "checkpoints"), run_name=cfg.run_name, num_train_epochs=cfg.epochs, max_steps=cfg.max_steps,
        per_device_train_batch_size=cfg.batch_size, per_device_eval_batch_size=cfg.batch_size,
        gradient_accumulation_steps=cfg.grad_accum, learning_rate=cfg.learning_rate, warmup_steps=warmup_steps,
        weight_decay=cfg.weight_decay, lr_scheduler_type=cfg.lr_scheduler, logging_steps=cfg.logging_steps,
        eval_strategy="steps" if val_enc else "no", eval_steps=cfg.eval_steps, save_strategy="no",
        bf16=device == "cuda" and torch.cuda.is_bf16_supported(), report_to=["wandb"] if use_wandb else [],
        seed=cfg.seed, dataloader_pin_memory=device == "cuda", remove_unused_columns=False,
        use_cpu=device == "cpu", optim="paged_adamw_8bit" if qlora_active else "adamw_torch",
        gradient_checkpointing=False,  # handled above (works for both LoRA and QLoRA)
    )
    trainer = Trainer(model=model, args=targs, train_dataset=Dataset.from_list(train_enc),
                      eval_dataset=Dataset.from_list(val_enc) if val_enc else None,
                      data_collator=PadCollator(tok.pad_token_id), callbacks=[Recorder()])

    first_eval = None
    if val_enc:
        first_eval = trainer.evaluate()["eval_loss"]
        records.append({"step": 0, "epoch": 0.0, "eval_loss": first_eval, "rss_gb": round(rss_gb(), 2),
                        "elapsed_s": round(time.time() - t_start, 1)})
        if wb:
            wb.log({"eval/loss": first_eval, "train/global_step": 0})
    t_train = time.time()
    t_train0[0] = t_train
    result = trainer.train()
    train_seconds = round(time.time() - t_train, 1)
    final_eval = trainer.evaluate()["eval_loss"] if val_enc else None
    if final_eval is not None and not (records and records[-1].get("eval_loss") == final_eval):
        records.append({"step": trainer.state.global_step, "eval_loss": final_eval, "rss_gb": round(rss_gb(), 2),
                        "elapsed_s": round(time.time() - t_start, 1)})

    # ---- save adapter + tokenizer
    model.save_pretrained(str(out / "adapter"))
    tok.save_pretrained(str(out / "adapter"))

    # ---- sample generations (W&B table) and optional compile check
    samples = []
    model.eval()
    for r in val_rows[: cfg.n_samples]:
        t = time.time()
        prog = extract_program(generate_program(model, tok, r["prompt"], cfg.sample_max_new_tokens))
        s = {"id": r["id"], "prompt": r["prompt"], "generated": prog, "reference": r["completion"],
             "gen_seconds": round(time.time() - t, 1)}
        if cfg.compile_samples:
            # compile_candidate routes by completion kind: BrickSpec -> --spec-input (studio engine),
            # massing program -> --program. compile_program() only ever did the latter, so every spec
            # sample crashed in run.js's massing branch and scored 0. Needs the row for row_geometry().
            with tempfile.TemporaryDirectory() as wd:
                v = compile_candidate(prog, r, r["id"], Path(wd), compiler_dir=cfg.compiler_dir)
            s.update({k: v.get(k) for k in ("kind", "compiled", "valid", "score", "pieces", "errors")})
        samples.append(s)
        print(f"[train] sample {r['id']} ({s['gen_seconds']} s) compiled={s.get('compiled')} valid={s.get('valid')}", flush=True)
    with (out / "samples.jsonl").open("w") as f:
        for s in samples:
            f.write(json.dumps(s) + "\n")
    samples_summary = None
    if samples and cfg.compile_samples:
        n = len(samples)
        samples_summary = {"n": n, "compile_rate": sum(bool(s.get("compiled")) for s in samples) / n,
                           "valid_rate": sum(bool(s.get("valid")) for s in samples) / n}

    # ---- metrics, plot, run card
    trs = [r["loss"] for r in records if "loss" in r]
    metrics = {
        "global_step": trainer.state.global_step, "train_seconds": train_seconds,
        "total_seconds": round(time.time() - t_start, 1), "train_loss_mean": round(result.training_loss, 4),
        "first_train_loss": trs[0] if trs else None, "last_train_loss": trs[-1] if trs else None,
        "first_eval_loss": first_eval, "final_eval_loss": final_eval, "peak_rss_gb": round(rss_gb(), 2),
        "trainable_params": trainable, "total_params": total,
    }
    if device == "mps":
        metrics["mps_driver_allocated_gb"] = round(torch.mps.driver_allocated_memory() / 1e9, 2)
    if device == "cuda":
        metrics["cuda_max_allocated_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 2)
    write_metrics(records, out)
    plot_loss(records, out / "loss.png", f"{cfg.run_name}: LoRA on {cfg.base_model.split('/')[-1]}")
    card = {
        "config": cfg.to_dict(), "metrics": metrics, "samples_summary": samples_summary, "aborted": aborted["reason"], "time_cap": aborted.get("time_cap"),
        "data": {"train_file": cfg.train_file, "val_file": cfg.val_file, "train_sha256": sha256(cfg.train_file),
                 "val_sha256": sha256(cfg.val_file), "n_train": len(train_enc), "n_val": len(val_enc),
                 "dropped_train": dropped_tr, "dropped_val": dropped_va,
                 "smoke_sample": any((r.get("meta") or {}).get("smoke") for r in train_rows)},
        "env": {"device": device, "qlora_active": qlora_active, "python": platform.python_version(),
                "platform": platform.platform(), "torch": torch.__version__, "transformers": transformers.__version__,
                "peft": peft.__version__, "wandb_mode": os.environ.get("WANDB_MODE", "online") if use_wandb else "disabled",
                "wandb_run_dir": getattr(wb, "dir", None) if wb else None,
                "vertex_job": os.environ.get("CLOUD_ML_JOB_ID"), "base_dtype": str(dtype)},
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (out / "run_card.json").write_text(json.dumps(card, indent=2))
    write_run_card_md(card, out / "RUN_CARD.md")

    if wb:
        import wandb

        tbl = wandb.Table(columns=["id", "prompt", "generated", "reference", "compiled", "valid", "score"])
        for s in samples:
            tbl.add_data(s["id"], s["prompt"], s["generated"], s["reference"], s.get("compiled"), s.get("valid"), s.get("score"))
        wb.log({"samples": tbl, "loss_curve": wandb.Image(str(out / "loss.png"))})
        wb.summary.update({k: v for k, v in metrics.items() if v is not None})
        if samples_summary:
            wb.summary.update({f"samples/{k}": v for k, v in samples_summary.items()})
        art = wandb.Artifact(f"run-card-{cfg.run_name}", type="run-card")
        art.add_file(str(out / "run_card.json"))
        wb.log_artifact(art)
        wb.finish()

    if cfg.gcs_uri:
        uri = cfg.gcs_uri.rstrip("/")
        if os.environ.get("AIP_MODEL_DIR") != cfg.gcs_uri:
            uri = f"{uri}/{cfg.run_name}"
        files = upload_gcs(out, uri)
        print(f"[train] uploaded {len(files)} files to {uri}", flush=True)
    print(f"[train] done: {json.dumps(metrics)}", flush=True)
    return card


def main(argv=None) -> int:
    cfg = parse_config(argv)
    train(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
