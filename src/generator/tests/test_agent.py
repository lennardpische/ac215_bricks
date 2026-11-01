"""End to end: the real massing compiler, a scripted FakeClient. Studio: mocked compiler runner."""

import json

from conftest import OBELISK, fake_studio_runner
from generator import agent, cli
from generator.llm import FakeClient


def events(out, key="obelisk"):
    return [json.loads(l) for l in (out / f"{key}.trace.jsonl").read_text().splitlines()]


def test_broken_then_fixed_program(tmp_path, obelisk):
    spec, (broken, short, fixed) = obelisk
    client = FakeClient([broken, fixed])
    s = agent.generate("Washington Monument", client, tmp_path, agent.Config(max_fix=3), spec_file=spec)

    assert s["compiled"] and s["valid"] and s["best_version"] == 2 and s["versions"] == 2
    assert s["stop_reason"] == "built" and s["human_review"] is False
    assert (tmp_path / "obelisk.js").read_text() == fixed
    assert json.loads((tmp_path / "obelisk.summary.json").read_text())["pieces"] == s["pieces"] > 0
    # the compiler's error went back to the model as an error tool_result, cleaned of Node internals
    fed = client.seen[1]["results"][0]
    assert fed["is_error"] and "ReferenceError: prsm is not defined" in fed["content"] and "node:internal" not in fed["content"]
    ev = events(tmp_path)
    kinds = [e["event"] for e in ev]
    assert kinds[:4] == ["start", "spec", "retrieve", "llm_request"] and kinds[-2:] == ["best", "end"]
    assert [e["result"]["ok"] for e in ev if e["event"] == "compile"] == [False, True]
    assert any(e["event"] == "tool_call" and e["program"] == broken for e in ev)
    assert (tmp_path / "obelisk.compile" / "outputs" / "v02" / "obelisk" / "obelisk.ldr").exists()
    # the first prompt had the spec sheet and the retrieved examples; the system prompt had ENCODING.md
    task = next(e for e in ev if e["event"] == "llm_request")["text"]
    assert "169.3" in task and "Example: Washington Monument" in task
    assert "Program files" in client.systems[0]


def test_critique_loop_revises_and_keeps_best(tmp_path, obelisk):
    spec, (broken, short, fixed) = obelisk
    client = FakeClient([short, fixed])
    s = agent.generate("x", client, tmp_path, agent.Config(max_critique=3), spec_file=spec)
    assert s["critique_rounds"] == 1 and s["best_version"] == 2 and s["stop_reason"] == "no_defects"
    revise = client.seen[1]["text"]
    assert "Critique round 1/3" in revise and "height is" in revise
    h = s["history"]
    assert h[1]["quality"] > h[0]["quality"]


def test_keep_best_not_last(tmp_path, obelisk):
    spec, (broken, short, fixed) = obelisk
    # good first, then a worse revision that still builds: the answer is version 1
    client = FakeClient([fixed, short, short])
    s = agent.generate("x", client, tmp_path, agent.Config(max_critique=4), spec_file=spec,
                       critic=AlwaysComplain())
    assert s["best_version"] == 1 and (tmp_path / "obelisk.js").read_text() == fixed
    assert s["stop_reason"] == "stalled" and s["human_review"] is True


class AlwaysComplain:
    def critique(self, spec, res, target):
        from generator.critique import Critique, quality
        q, parts = quality(spec, res, target)
        return Critique(defects=["make it lovelier"], quality=q, parts=parts)


def test_fix_budget_exhausted(tmp_path, obelisk):
    spec, (broken, *_ ) = obelisk
    s = agent.generate("x", FakeClient([broken] * 5), tmp_path, agent.Config(max_fix=2), spec_file=spec)
    assert s["versions"] == 3 and not s["compiled"] and s["human_review"] and s["stop_reason"] == "fix_budget_exhausted"
    assert (tmp_path / "obelisk.js").exists()     # the best of the failures, kept for a human


def test_text_reply_without_tool_call_is_nudged_then_fenced_code_used(tmp_path, obelisk):
    spec, (_, _, fixed) = obelisk
    client = FakeClient([{"text": "Let me think about the taper."}, {"text": f"Here:\n```js\n{fixed}```\n"}])
    s = agent.generate("x", client, tmp_path, agent.Config(), spec_file=spec)
    assert "did not call submit_program" in client.seen[1]["text"]
    assert s["valid"] and s["versions"] == 1


def test_no_program_at_all(tmp_path, obelisk):
    s = agent.generate("x", FakeClient([{"text": "no"}] * 3), tmp_path, agent.Config(max_fix=2), spec_file=obelisk[0])
    assert s["program"] is None and s["stop_reason"] == "no_program" and s["human_review"]
    assert not (tmp_path / "obelisk.js").exists() and (tmp_path / "obelisk.summary.json").exists()


def test_studio_path_with_mocked_compiler(tmp_path, monkeypatch):
    studio = tmp_path / "studio"
    (studio / "programs").mkdir(parents=True)
    (studio / "LANGUAGE.md").write_text("# Brick Studio design language\nB.box(x, y, z, w, h, d, colour)")
    (studio / "programs" / "lowell.js").write_text('module.exports = { key: "lowell", title: "Lowell House", design(B, Math) { B.box(0,0,0,4,4,4,"red"); } };')
    monkeypatch.setenv("GENERATOR_STUDIO_DIR", str(studio))
    calls = []
    prog = 'module.exports = { key: "lowell-house", title: "Lowell House", design(B, Math) { B.box(0,0,0,8,8,8,"red"); } };'
    client = FakeClient([prog, prog])
    s = agent.generate("Lowell House", client, tmp_path / "out", agent.Config(engine="studio", target=400),
                       runner=fake_studio_runner(pieces=410, fail_first=1, calls=calls))
    assert all(c[c.index("--engine") + 1] == "studio" for c in calls) and len(calls) == 2
    assert s["valid"] and s["pieces"] == 410 and s["key"] == "lowell-house" and s["engine"] == "studio"
    assert "Brick Studio design language" in client.systems[0]
    assert "SyntaxError" in client.seen[1]["results"][0]["content"]
    assert s["examples"] == ["lowell"]


def test_cli_fake_run(tmp_path, capsys):
    rc = cli.main(["generate", "--name", "Washington Monument", "--spec", str(OBELISK / "spec.json"), "--engine", "massing",
                   "--client", "fake", "--fake-script", str(OBELISK / "script.json"), "--max-fix", "3",
                   "--max-critique", "2", "--no-techniques", "--out", str(tmp_path)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["best_version"] == 3 and out["valid"] and out["stop_reason"] == "no_defects"
    assert {p.name for p in tmp_path.iterdir()} >= {"obelisk.js", "obelisk.trace.jsonl", "obelisk.summary.json"}


def test_cli_errors(tmp_path, capsys):
    assert cli.main(["generate", "--name", "x", "--client", "fake", "--out", str(tmp_path)]) == 2
    assert cli.main(["generate", "--name", "x", "--engine", "studio", "--client", "fake", "--fake-script",
                     str(OBELISK / "script.json"), "--language-ref", str(tmp_path / "missing.md"), "--out", str(tmp_path)]) == 2
