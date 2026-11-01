import json

import pytest

from trainer.config import DEFAULT_BASE_MODEL, parse_config


def test_defaults_resolve_paths(tmp_path):
    cfg = parse_config(["--data-dir", str(tmp_path), "--data-version", "v1"], env={})
    assert cfg.base_model == DEFAULT_BASE_MODEL
    assert cfg.train_file == str(tmp_path / "processed/train/v1/train.jsonl")
    assert cfg.val_file.endswith("v1/val.jsonl")
    assert cfg.output_dir == str(tmp_path / "models" / cfg.run_name)
    assert "q_proj" in cfg.target_modules and cfg.wandb_project == "brickedup"


def test_config_file_then_cli_override(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"lora_r": 8, "epochs": 1, "qlora": True, "run_name": "x"}))
    cfg = parse_config(["--config", str(f), "--lora-r", "4", "--target-modules", "q_proj,v_proj", "--qlora", "false"],
                       env={"DATA_DIR": str(tmp_path)})
    assert (cfg.lora_r, cfg.epochs, cfg.qlora) == (4, 1.0, False)
    assert cfg.target_modules == ["q_proj", "v_proj"]
    assert cfg.data_dir == str(tmp_path) and cfg.output_dir.endswith("models/x")


def test_latest_pointer(tmp_path):
    (tmp_path / "processed/train/v7").mkdir(parents=True)
    (tmp_path / "processed/train/LATEST").write_text("v7\n")
    cfg = parse_config(["--data-dir", str(tmp_path)], env={})
    assert "/v7/" in cfg.train_file


def test_unknown_key_rejected(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"lora_rank": 8}))
    with pytest.raises(ValueError):
        parse_config(["--config", str(f)], env={})


def test_gcs_from_vertex_env(tmp_path):
    cfg = parse_config(["--data-dir", str(tmp_path)], env={})
    assert cfg.gcs_uri is None or cfg.gcs_uri.startswith("gs://")
