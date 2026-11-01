import trainer.train as train_mod
from trainer.cli import main


def test_pipeline_cli_translates_dataset(monkeypatch):
    seen = {}
    monkeypatch.setattr(train_mod, "main", lambda argv: seen.setdefault("argv", argv) and 0)
    main(["--data-dir", "/d", "train", "--dataset", "v3", "--run-name", "r", "--max-steps", "5"])
    assert seen["argv"] == ["--data-dir", "/d", "--data-version", "v3", "--run-name", "r", "--max-steps", "5"]


def test_pipeline_cli_parses_into_config():
    from trainer.config import parse_config

    cfg = parse_config(["--data-dir", "/d", "--data-version", "v3", "--run-name", "r", "--max-steps", "5"], env={})
    assert cfg.train_file == "/d/processed/train/v3/train.jsonl" and cfg.output_dir == "/d/models/r" and cfg.max_steps == 5
