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


def test_pipeline_cli_dispatch(monkeypatch, capsys):
    import trainer.infer as infer_mod
    import trainer.smoke_data as smoke_mod

    seen = []
    monkeypatch.setattr(train_mod, "main", lambda argv: seen.append(("train", argv)) or 0)
    monkeypatch.setattr(infer_mod, "main", lambda argv: seen.append(("infer", argv)) or 0)
    monkeypatch.setattr(smoke_mod, "main", lambda argv: seen.append(("smoke", argv)) or 0)
    monkeypatch.setenv("DATA_DIR", "/env")
    assert main(["train", "--dataset=v5", "--help-train"]) == 0
    assert main(["--data-dir=/x", "train", "--dataset=v5"]) == 0
    assert main(["generate", "--adapter", "a"]) == 0
    assert main(["smoke-data", "--n", "6"]) == 0
    assert seen == [("train", ["--help"]), ("train", ["--data-dir", "/x", "--data-version", "v5"]),
                    ("infer", ["generate", "--adapter", "a"]), ("smoke", ["--data-dir", "/env", "--n", "6"])]
    assert main([]) == 0 and "trainer --data-dir" in capsys.readouterr().out
    assert main(["nope"]) == 2 and "unknown command 'nope'" in capsys.readouterr().err
