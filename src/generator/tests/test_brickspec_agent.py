"""The student agent (engine brickspec) end to end: FakeStudent / FakeClient teacher, the real BrickSpec expander and
compiler (Node), the real best-of-N scoring (trainer.best_of_n + model_evaluation.geometry)."""

import json
import shutil
import types

import pytest

from generator import brickspec_agent as ba
from generator import cli, student as studentmod
from generator.llm import FakeClient
from generator.student import FakeStudent, HFStudent

from conftest import FIX

ESB = FIX / "esb"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+")

GOOD = {"tiers": [{"top_m": 25, "inset_m": 0}, {"top_m": 90, "inset_m": 8}, {"top_m": 320, "scale": 0.45},
                  {"top_m": 381, "scale": 0.25}], "roof": {"type": "spire", "height_m": 62, "scale": 0.08}}
SQUAT = {"tiers": [{"top_m": 60, "inset_m": 0}, {"top_m": 140, "scale": 0.9}]}           # 68% too short
SLAB = {"tiers": [{"top_m": 440, "inset_m": 0}]}                                           # right height, no setbacks
UNKNOWN_FIELD = {"tiers": [{"top_m": 200}], "spire_m": 40}
BROKEN_JSON = '{"tiers": [{"top_m": 120, "inset_m": 0}, {"top_m": 90'
REF = ESB / "reference.json"


def run(tmp_path, rounds, teacher=None, ref=REF, **cfg):
    st = FakeStudent(rounds)
    cfg.setdefault("n", 3)
    c = ba.Config(escalations=tmp_path / "distill" / "escalations.jsonl", **cfg)
    s = ba.generate("Empire State Building", st, tmp_path / "out", c, spec_file=ESB / "spec.json", teacher=teacher,
                    reference_spec=ref)
    return s, st


# ---------------------------------------------------------------- prompt (no compiler)

def test_student_prompt_is_the_spec_md_format():
    spec = json.loads((ESB / "spec.json").read_text())
    p = ba.student_prompt({**spec, "height_roof_m": 381, "height_tip_m": 443})
    lines = p.splitlines()
    assert lines[0] == "Building: Empire State Building, New York (type: tower)"
    assert lines[1] == "Height: 381 m (roof), 443 m (tip)"
    assert lines[2] == "Footprint (local metres, x east, z south, simplified): [[0,0],[129,0],[129,57],[0,57]]"
    assert lines[3].startswith("Description: A 102-storey") and lines[-1] == "Write the BrickSpec JSON."
    assert ba.student_prompt(spec).splitlines()[1] == "Height: 443 m"


def test_footprint_is_simplified_to_16_points():
    import math
    circle = [[50 + 40 * math.cos(t / 50 * 2 * math.pi), 50 + 40 * math.sin(t / 50 * 2 * math.pi)] for t in range(50)]
    assert len(ba.simplify_footprint(circle)) == 16
    assert len(json.loads(ba.footprint_text(circle))) == 16


def test_missing_footprint_is_an_error(tmp_path):
    spec = tmp_path / "s.json"
    spec.write_text(json.dumps({"name": "Nowhere", "height_m": 50}))
    with pytest.raises(ValueError, match="outline and height"):
        ba.generate("Nowhere", FakeStudent([[GOOD]]), tmp_path / "out", spec_file=spec)


# ---------------------------------------------------------------- loop (real compiler)

@needs_node
def test_best_of_n_picks_the_right_one(tmp_path):
    s, st = run(tmp_path, [[SQUAT, GOOD, UNKNOWN_FIELD]], repair_rounds=0)
    assert st.calls == 1 and s["candidates_tried"] == 3 and s["usable"] == 2
    assert s["winner"] == "student" and s["best"]["id"] == "r0-c1" and s["stop_reason"] == "accepted"
    assert s["valid"] and s["best_score"] > 0.9 and s["silhouette_error"] < 0.1
    written = json.loads((tmp_path / "out" / "esb.spec.json").read_text())
    assert written["spec"] == GOOD and written["footprint_m"] == [[0, 0], [129, 0], [129, 57], [0, 57]] and written["height_m"] == 443
    events = [json.loads(l)["event"] for l in (tmp_path / "out" / "esb.trace.jsonl").read_text().splitlines()]
    assert events.count("candidate") == 3 and events[-2:] == ["best", "end"]


@needs_node
def test_repair_loop_triggers_on_a_defect_and_improves(tmp_path):
    s, st = run(tmp_path, [[SQUAT, SLAB], [GOOD]], repair_rounds=2)
    assert st.calls == 2 and s["stop_reason"] == "repaired" and s["best"]["round"] == "r1"
    h = s["history"]
    assert h[0]["best_so_far"] < h[1]["best_so_far"]
    repair = st.prompts[1]
    assert repair.startswith(st.prompts[0].rsplit("\nWrite the BrickSpec JSON.", 1)[0])
    assert "Previous attempt (score" in repair and "Problems:" in repair and repair.endswith("Write the corrected BrickSpec JSON.")
    # the round-0 best was the slab (right height, no setbacks): its silhouette defects are what the student got
    assert "silhouette: top 30% far too wide" in repair and json.dumps(SLAB) in repair


@needs_node
def test_height_defect_is_concrete(tmp_path):
    s, st = run(tmp_path, [[SQUAT], [GOOD]], n=1, ref=None)     # no reference: score + height only
    assert "height 68% too short (model 140 m vs 443 m)" in st.prompts[1]
    assert s["bar"]["reference"] is None and s["silhouette_error"] is None and s["valid"]


@needs_node
def test_schema_error_feedback_reaches_the_student(tmp_path):
    s, st = run(tmp_path, [[UNKNOWN_FIELD], [BROKEN_JSON], [GOOD]], n=1, repair_rounds=2)
    assert 'schema error: spec: unknown field "spire_m"' in st.prompts[1]
    # round 1's broken JSON is not better than round 0's schema error (both -inf); the earliest stays the best
    assert st.calls == 3 and s["valid"] and s["best"]["round"] == "r2"
    s2, st2 = run(tmp_path / "b", [[BROKEN_JSON], [GOOD]], n=1)
    assert "schema error: not valid JSON" in st2.prompts[1] and s2["valid"]


JS_PROGRAM = """module.exports = (api) => {
  const { prism, rect } = api.primitives;
  return { name: "ESB", site: { width: 130, depth: 58, height: 443 }, scheme: { wall: 71 },
           facade() { return 71; }, build() { return prism({ footprint: rect(0, 0, 129, 57), y0: 0, height: 443 }); } };
};"""


@needs_node
def test_a_js_program_is_not_accepted_as_brickspec(tmp_path):
    """A JS-trained adapter writes massing programs; best_of_n would compile them with --program. Here: schema error."""
    s, st = run(tmp_path, [[JS_PROGRAM], [GOOD]], n=1)
    assert "the reply is a JavaScript massing program, not BrickSpec" in st.prompts[1]
    assert s["history"][0]["usable"] == 0 and s["best"]["round"] == "r1" and s["valid"]


@needs_node
def test_no_escalation_above_the_bar(tmp_path):
    teacher = FakeClient([{"program": json.dumps(GOOD)}], model="fake-teacher")
    s, st = run(tmp_path, [[GOOD]], teacher=teacher, fallback="teacher")
    assert not s["escalated"] and teacher.turn == 0 and not (tmp_path / "distill" / "escalations.jsonl").exists()


@needs_node
def test_cascade_escalates_below_the_bar_and_writes_a_training_example(tmp_path):
    teacher = FakeClient([{"program": json.dumps(GOOD), "notes": "setbacks + spire"}], model="fake-teacher")
    s, st = run(tmp_path, [[SQUAT], [SLAB]], teacher=teacher, fallback="teacher", n=1, repair_rounds=1)
    assert st.calls == 2 and teacher.turn == 1
    assert s["escalated"] and s["escalation_accepted"] and s["winner"] == "teacher" and s["stop_reason"] == "escalated_accepted"
    sent = teacher.seen[0]["text"]
    assert "The student model's best attempt (score" in sent and "Its problems:" in sent and "silhouette:" in sent
    assert teacher.systems and "BrickSpec v1" in teacher.systems[0]
    rows = [json.loads(l) for l in (tmp_path / "distill" / "escalations.jsonl").read_text().splitlines()]
    assert len(rows) == 1
    r = rows[0]
    assert r["prompt"] == st.prompts[0] and json.loads(r["completion"]) == GOOD and r["id"] == s["escalation_id"]
    assert r["meta"]["source"] == "escalation" and r["meta"]["engine"] == "massing" and r["meta"]["kind"] == "brickspec"
    assert r["meta"]["valid"] and r["meta"]["meets_bar"] and r["meta"]["student_best_score"] < r["meta"]["bon_score"]
    assert r["meta"]["footprint_m"] and r["meta"]["height_m"] == 443


@needs_node
def test_teacher_gets_its_defects_back_and_fixes(tmp_path):
    teacher = FakeClient([{"program": json.dumps(UNKNOWN_FIELD)}, {"program": json.dumps(GOOD)}], model="fake-teacher")
    s, _ = run(tmp_path, [[SQUAT]], teacher=teacher, fallback="teacher", n=1, repair_rounds=0, teacher_rounds=2)
    assert teacher.turn == 2 and s["winner"] == "teacher"
    fb = teacher.seen[1]
    assert fb["role"] == "tool" and fb["results"][0]["is_error"] and 'unknown field "spire_m"' in fb["results"][0]["content"]


@needs_node
def test_fallback_none_never_escalates(tmp_path):
    s, _ = run(tmp_path, [[SQUAT], [SQUAT]], n=1, repair_rounds=1)
    assert not s["escalated"] and s["stop_reason"] == "repair_budget_exhausted" and s["below_bar"] and s["human_review"]
    assert not (tmp_path / "distill").exists()


@needs_node
def test_budgets_are_respected(tmp_path):
    rounds = [[SQUAT] * 3] * 10
    s, st = run(tmp_path, rounds, n=3, repair_rounds=5, max_samples=4)
    assert s["student_samples"] == 4 and [h["samples"] for h in s["history"]] == [3, 1]
    assert s["stop_reason"] == "sample_budget_exhausted"
    s, st = run(tmp_path / "b", rounds, n=2, repair_rounds=1)
    assert st.calls == 2 and s["rounds"] == 2 and s["candidates_tried"] == 4
    teacher = FakeClient([{"program": json.dumps(SQUAT)}] * 5, model="fake-teacher")
    s, _ = run(tmp_path / "c", rounds, teacher=teacher, fallback="teacher", n=1, repair_rounds=0, teacher_rounds=2)
    assert teacher.turn == 2 and s["escalated"] and not s["escalation_accepted"] and s["stop_reason"] == "escalated_no_improvement"
    assert sum(h["source"] == "teacher" for h in s["history"]) == 2


@needs_node
def test_cli_fake_run(tmp_path, capsys):
    rc = cli.main(["generate", "--name", "Empire State Building", "--spec", str(ESB / "spec.json"), "--engine", "brickspec",
                   "--client", "fake", "--fake-script", str(ESB / "rounds.json"), "--reference-spec", str(REF), "--n", "3",
                   "--out", str(tmp_path / "out"), "--data-dir", str(tmp_path)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["valid"] and out["winner"] == "student" and out["stop_reason"] == "repaired" and not out["escalated"]
    assert (tmp_path / "out" / "esb.spec.json").exists()


def test_cli_rejects_bad_combinations(tmp_path):
    base = ["generate", "--name", "x", "--out", str(tmp_path)]
    assert cli.main(base + ["--engine", "brickspec", "--client", "anthropic"]) == 2
    assert cli.main(base + ["--client", "student"]) == 2
    assert cli.main(base + ["--engine", "brickspec", "--n", "40", "--student-fake", str(ESB / "rounds.json")]) == 2


# ---------------------------------------------------------------- HFStudent (stubbed trainer)

def test_hf_student_loads_once_and_samples_through_the_trainer(monkeypatch):
    calls = {"load": 0, "sample": []}

    def load_model(adapter, base, device, dtype):
        calls["load"] += 1
        return "MODEL", "TOK"

    def sample_completions(model, tok, prompts, n, temperature, top_p, max_new_tokens, batch_size):
        calls["sample"].append((model, prompts, n, temperature))
        return [[f"c{i}" for i in range(n)]]

    bon = types.SimpleNamespace(sample_completions=sample_completions)
    infer = types.SimpleNamespace(load_model=load_model)
    monkeypatch.setattr(studentmod, "import_trainer", lambda: (bon, infer))
    s = HFStudent(adapter="/m/run/adapter", temperature=0.7)
    assert s.sample("P", 3) == ["c0", "c1", "c2"] and s.sample("Q", 2) == ["c0", "c1"]
    assert calls["load"] == 1 and calls["sample"][1] == ("MODEL", ["Q"], 2, 0.7)


def test_hf_student_needs_an_adapter_or_base(monkeypatch):
    monkeypatch.delenv("STUDENT_BASE", raising=False)
    monkeypatch.delenv("STUDENT_ADAPTER", raising=False)
    with pytest.raises(ValueError, match="STUDENT_ADAPTER"):
        HFStudent()


# ---------------------------------------------------------------- RemoteStudent (fake HTTP)

def test_remote_student_posts_the_prompt_and_returns_the_samples():
    import httpx

    seen = []

    def handler(request):
        body = json.loads(request.content)
        seen.append((request.url.path, body))
        return httpx.Response(200, json={"samples": [f"s{i}" for i in range(body["n"])], "seconds": 1.5})

    s = studentmod.RemoteStudent("http://qwen.test/", temperature=0.7, max_new_tokens=256,
                                 http=httpx.Client(transport=httpx.MockTransport(handler)))
    assert s.sample("P", 3) == ["s0", "s1", "s2"] and s.calls == 1
    assert seen == [("/v1/spec", {"prompt": "P", "n": 3, "temperature": 0.7, "top_p": 0.95, "max_new_tokens": 256})]
    # no max_new_tokens: the server's own default
    s = studentmod.RemoteStudent("http://qwen.test", http=httpx.Client(transport=httpx.MockTransport(handler)))
    s.sample("Q", 1)
    assert "max_new_tokens" not in seen[-1][1]


def test_remote_student_error_names_the_server_and_status():
    import httpx

    s = studentmod.RemoteStudent("http://qwen.test", http=httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(503, json={"detail": "model is still loading"}))))
    with pytest.raises(RuntimeError, match=r"http://qwen.test answered 503.*still loading"):
        s.sample("P", 2)


def test_cli_picks_the_remote_student_when_qwen_url_is_set(tmp_path, monkeypatch):
    made = {}

    class Remote:
        name, model = "student", "remote"

        def __init__(self, url, **kw):
            made.update(url=url, **kw)

        def sample(self, prompt, n):
            return []

    monkeypatch.setenv("QWEN_URL", "http://qwen.brickedup.svc.cluster.local")
    monkeypatch.setattr(cli, "RemoteStudent", Remote)
    monkeypatch.setattr(cli.brickspec_agent, "generate", lambda name, student, *a, **k: made.update(student=student) or {"valid": True})
    rc = cli.main(["generate", "--name", "Empire State Building", "--spec", str(ESB / "spec.json"), "--engine", "brickspec",
                   "--client", "student", "--out", str(tmp_path / "out")])
    assert rc == 0 and isinstance(made["student"], Remote)
    assert made["url"] == "http://qwen.brickedup.svc.cluster.local" and made["max_new_tokens"] is None


# ---------------------------------------------------------------- RAG in the student prompt

TECH = "Techniques from official LEGO manuals (retrieved):\n- Stack 1x6 plates in steps to make a setback."


def test_with_techniques_goes_before_the_final_instruction():
    base = "Building: X\nHeight: 10 m\nWrite the BrickSpec JSON."
    assert ba.with_techniques(base, TECH) == f"Building: X\nHeight: 10 m\n{TECH}\nWrite the BrickSpec JSON."
    assert ba.with_techniques(base, "") == base


@needs_node
def test_rag_puts_techniques_in_every_round_and_traces_the_query(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(ba.retrieve, "techniques", lambda q, n: (seen.append((q, n)) or TECH, {"query": q, "ids": ["m1"]}))
    s, st = run(tmp_path, [[SQUAT] * 3, [GOOD] * 3], rag=True, repair_rounds=1)
    assert len(seen) == 1 and seen[0][0].startswith("tower Empire State Building") and seen[0][1] == 3
    assert all(TECH in p for p in st.prompts) and len(st.prompts) == 2
    assert st.prompts[0].endswith(f"{TECH}\nWrite the BrickSpec JSON.")
    trace = [json.loads(l) for l in (tmp_path / "out" / f"{s['key']}.trace.jsonl").read_text().splitlines()]
    assert [t["techniques"]["ids"] for t in trace if t.get("event") == "retrieve"] == [["m1"]]


@needs_node
def test_rag_off_by_default_and_skipped_retrieval_leaves_the_prompt_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(ba.retrieve, "techniques", lambda q, n: pytest.fail("retrieval ran with rag off"))
    _, st = run(tmp_path, [[GOOD] * 3])
    assert "Techniques" not in st.prompts[0]
    monkeypatch.setattr(ba.retrieve, "techniques", lambda q, n: ("", {"skipped": "no index"}))
    _, st2 = run(tmp_path / "b", [[GOOD] * 3], rag=True)
    assert st2.prompts[0] == st.prompts[0]


def test_cli_student_rag_flag_and_env(monkeypatch):
    monkeypatch.delenv("STUDENT_RAG", raising=False)
    base = ["generate", "--name", "X", "--engine", "brickspec", "--out", "o"]
    assert cli.build_parser().parse_args(base).student_rag is False
    assert cli.build_parser().parse_args(base + ["--student-rag"]).student_rag is True
    monkeypatch.setenv("STUDENT_RAG", "1")
    assert cli.build_parser().parse_args(base).student_rag is True
    assert cli.build_parser().parse_args(base + ["--no-student-rag"]).student_rag is False
