"""The designer agent (generator/designer.py) with scripted model turns, the real compiler and the real renderer, plus
the Claude client (generator/claude_client.py) against a fake SDK. No network, no API key."""

import base64
import json
import shutil
from types import SimpleNamespace

import pytest

from generator import claude_client, designer, photos
from generator.llm import FakeClient, ToolResult

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="the compiler and renderer need Node")

PROGRAM = """module.exports = { key: 'tower', title: 'Tower', design(B, Math) {
  B.base(16, 16, 'green');
  B.sub('Body', () => { B.box(4, 4, 8, 8, 0, 18, 'tan'); });
  B.sub('Roof', () => { B.gable(4, 4, 8, 8, 18, 'darkred', { axis: 'x' }); });
} };
"""
BROKEN = "module.exports = { key: 'tower', title: 'Tower', design(B, Math) { B.nosuchthing(1); } };\n"
FLOATING = PROGRAM.replace("B.box(4, 4, 8, 8, 0, 18, 'tan')", "B.box(4, 4, 8, 8, 0, 18, 'tan'); B.box(0, 0, 1, 1, 30, 1, 'red')")

CFG = dict(use_techniques=False, photos=False, n_examples=0, full_examples=0)


def run(tmp_path, script, **cfg):
    client = FakeClient(script)
    s = designer.generate("Tower", client, tmp_path, designer.Config(**{**CFG, **cfg}))
    trace = [json.loads(l) for l in (tmp_path / "tower.trace.jsonl").read_text().splitlines()]
    return s, client, trace


@needs_node
def test_write_render_edit_finish(tmp_path):
    s, client, _ = run(tmp_path, [
        {"tool": "write_program", "input": {"program": PROGRAM, "notes": "first"}},
        {"tool": "render", "input": {"views": ["3/4", "front"]}},
        {"tool": "inspect", "input": {"what": "groups"}},
        {"tool": "edit_program", "input": {"old_string": "0, 18, 'tan'", "new_string": "0, 24, 'tan'"}},
        {"tool": "edit_program", "input": {"old_string": "18, 'darkred'", "new_string": "24, 'darkred'"}},
        {"tool": "render", "input": {"views": ["0.6,0.2,1.4,0.6"], "highlight": "Roof"}},
        {"tool": "finish", "input": {"summary": "a tower"}},
    ])
    assert s["finished"] and s["stop_reason"] == "finished" and s["valid"] and s["best_version"] == 3
    assert "24, 'darkred'" in (tmp_path / "tower.js").read_text()
    assert len(list((tmp_path / "tower.renders").glob("*.png"))) == 3
    # the render result carried real PNG images back to the model
    render_turn = client.seen[2]["results"][0]["content"]
    imgs = [b for b in render_turn if b["type"] == "image"]
    assert len(imgs) == 2 and base64.b64decode(imgs[0]["source"]["data"])[:4] == b"\x89PNG"
    groups = client.seen[3]["results"][0]["content"][0]["text"]
    assert "Body" in groups and "Roof" in groups


@needs_node
def test_compile_error_is_reported_and_finish_refused(tmp_path):
    s, client, _ = run(tmp_path, [
        {"tool": "write_program", "input": {"program": BROKEN, "notes": "bad"}},
        {"tool": "finish", "input": {"summary": "done?"}},
        {"tool": "write_program", "input": {"program": PROGRAM, "notes": "fixed"}},
        {"tool": "finish", "input": {"summary": "done"}},
    ])
    first = client.seen[1]["results"][0]
    assert first["is_error"] and "COMPILE FAILED" in first["content"][0]["text"]
    refused = client.seen[2]["results"][0]
    assert refused["is_error"] and "Not finished" in refused["content"][0]["text"]
    assert s["finished"] and s["best_version"] == 2


@needs_node
def test_floating_part_is_located_by_sub_build(tmp_path):
    s, client, _ = run(tmp_path, [{"tool": "write_program", "input": {"program": FLOATING, "notes": "x"}}, {"text": "stop"}])
    rep = client.seen[1]["results"][0]["content"][0]["text"]
    assert "ERRORS" in rep or "floating" in rep
    assert s["stop_reason"] == "no_tool_call"


@needs_node
def test_edit_errors_and_read(tmp_path):
    _, client, _ = run(tmp_path, [
        {"tool": "edit_program", "input": {"old_string": "x", "new_string": "y"}},
        {"tool": "write_program", "input": {"program": PROGRAM, "notes": "first"}},
        {"tool": "edit_program", "input": {"old_string": "not in the file", "new_string": "y"}},
        {"tool": "edit_program", "input": {"old_string": "B.", "new_string": "B."}},
        {"tool": "read_program", "input": {"start_line": 2, "end_line": 2}},
        {"text": "stop"},
    ])
    texts = [t["results"][0]["content"][0]["text"] for t in client.seen[1:6]]
    assert "no program yet" in texts[0]
    assert "not found" in texts[2]
    assert "appears" in texts[3]
    assert texts[4].strip().startswith("2") and "B.base" in texts[4]


@needs_node
def test_turn_budget_keeps_the_best_valid_version(tmp_path):
    script = [{"tool": "write_program", "input": {"program": PROGRAM, "notes": "good"}},
              {"tool": "write_program", "input": {"program": BROKEN, "notes": "worse"}},
              {"tool": "render", "input": {"views": ["3/4"]}}]
    s, client, _ = run(tmp_path, script, max_turns=2)
    assert s["stop_reason"] == "turn_budget" and not s["finished"]
    assert s["best_version"] == 1 and s["valid"] and s["human_review"]
    assert "budget" in (client.seen[-1].get("text") or "").lower()


@needs_node
def test_render_budget(tmp_path):
    _, client, _ = run(tmp_path, [
        {"tool": "write_program", "input": {"program": PROGRAM, "notes": "first"}},
        {"tool": "render", "input": {"views": ["3/4", "front", "top"]}},
        {"text": "stop"},
    ], max_renders=1)
    res = client.seen[2]["results"][0]["content"]
    assert sum(1 for b in res if b["type"] == "image") == 1


def test_classic_fake_scripts_still_work(tmp_path, monkeypatch):
    """submit_program is an alias of write_program, so the api-service's GENERATOR_FAKE_SCRIPT runs unchanged."""
    bench_calls = []

    class Bench(designer.Workbench):
        def compile(self, v):
            bench_calls.append(v.n)
            v.ok, v.valid, v.score, v.pieces = True, True, 90.0, 10
            return "Compiled: valid=True"

    monkeypatch.setattr(designer, "Workbench", Bench)
    s, _, _ = run(tmp_path, [PROGRAM])
    assert bench_calls == [1] and s["valid"] and s["stop_reason"] == "no_tool_call"


def test_photos_tool_with_fake_fetch(tmp_path, monkeypatch):
    jpeg = b"\xff\xd8\xff\xe0fakejpeg"

    def fetch(url, params=None):
        if params is not None:
            return json.dumps({"query": {"pages": {"1": {"index": 1, "title": "File:Tower.jpg", "imageinfo": [
                {"mime": "image/jpeg", "thumburl": "https://upload/thumb.jpg", "descriptionurl": "https://commons/File:Tower.jpg",
                 "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}}}]}}}}).encode(), "application/json"
        return jpeg, "image/jpeg"

    got = photos.find_photos("tower", 2, fetch=fetch)
    assert len(got) == 1 and got[0].licence == "CC BY-SA 4.0" and base64.b64decode(got[0].data_b64) == jpeg

    class Bench(designer.Workbench):
        def compile(self, v):
            return "ok"

    monkeypatch.setattr(designer, "Workbench", Bench)
    client = FakeClient([{"tool": "find_photos", "input": {"query": "tower"}}, {"text": "stop"}])
    designer.generate("Tower", client, tmp_path, designer.Config(**{**CFG, "photos": True}), photo_fetch=fetch)
    blocks = client.seen[1]["results"][0]["content"]
    assert any(b["type"] == "image" and b["source"]["media_type"] == "image/jpeg" for b in blocks)


# ---------------------------------------------------------------- the Claude client, against a fake SDK

class FakeStream:
    def __init__(self, sdk, kw):
        self.sdk, self.kw = sdk, kw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        self.sdk.requests.append(json.loads(json.dumps(self.kw, default=str)))
        return self.sdk.replies.pop(0)


class FakeSDK:
    def __init__(self, replies):
        self.replies, self.requests = list(replies), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: FakeStream(self, kw)))


def msg(content, stop="tool_use"):
    return SimpleNamespace(content=content, stop_reason=stop, model="claude-opus-5-5",
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=3))


def test_client_request_shape_and_image_results():
    use = SimpleNamespace(type="tool_use", id="t1", name="render", input={"views": ["3/4"]})
    sdk = FakeSDK([msg([use]), msg([SimpleNamespace(type="text", text="done")], "end_turn")])
    c = claude_client.DesignerClient(provider="anthropic", sdk=sdk)
    s = c.start("SYSTEM", designer.TOOLS + [claude_client.web_search_tool("anthropic")])
    r = s.send_user("go")
    assert r.tool_calls[0].name == "render"
    req = sdk.requests[0]
    assert req["model"] == "claude-opus-5-5" and req["thinking"] == {"type": "adaptive"}
    assert req["output_config"] == {"effort": "high"} and req["tool_choice"] == {"type": "auto"}
    assert claude_client.CONTEXT_BETA in req["betas"] and req["context_management"]["edits"][0]["type"] == "clear_tool_uses_20250919"
    assert req["fallbacks"] == "default" and claude_client.FALLBACK_BETA in req["betas"]
    assert req["system"][0]["cache_control"] == {"type": "ephemeral"}
    ws = [t for t in req["tools"] if t.get("type", "").startswith("web_search")][0]
    assert "strict" not in ws and all(t.get("strict") for t in req["tools"] if "type" not in t)
    img = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAAA"}}
    s.send_tool_results([ToolResult("t1", [{"type": "text", "text": "view"}, img])], "note")
    last_user = sdk.requests[1]["messages"][-1]
    assert last_user["content"][0]["type"] == "tool_result" and last_user["content"][0]["content"][1]["type"] == "image"
    assert last_user["content"][1] == {"type": "text", "text": "note"}


def test_client_continues_pause_turn_and_vertex_shape():
    sdk = FakeSDK([msg([SimpleNamespace(type="text", text="searching ")], "pause_turn"),
                   msg([SimpleNamespace(type="text", text="found")], "end_turn")])
    c = claude_client.DesignerClient(provider="vertex", sdk=sdk)
    r = c.start("S", designer.TOOLS).send_user("go")
    assert r.text == "searching found" and r.stop_reason == "end_turn" and len(sdk.requests) == 2
    assert "fallbacks" not in sdk.requests[0]                     # Vertex: client-side middleware, not the server field
    assert claude_client.web_search_tool("vertex")["type"] == "web_search_20250305"


def test_provider_from_env(monkeypatch):
    for k in ("CLAUDE_PROVIDER", "ANTHROPIC_API_KEY", "VERTEX_PROJECT_ID", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    assert claude_client.provider_from_env() == "anthropic"
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "ac215-bricks")
    assert claude_client.provider_from_env() == "vertex"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert claude_client.provider_from_env() == "anthropic"
    monkeypatch.setenv("CLAUDE_PROVIDER", "vertex")
    assert claude_client.provider_from_env() == "vertex"


# ---------------------------------------------------------------- a photo the user attached

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def test_user_photo_goes_first_in_the_task_message(tmp_path, monkeypatch):
    class Bench(designer.Workbench):
        def compile(self, v):
            return "ok"

    monkeypatch.setattr(designer, "Workbench", Bench)
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(JPEG)
    client = FakeClient([{"text": "stop"}])
    designer.generate("Tower", client, tmp_path / "out", designer.Config(**CFG), user_photos=[photo])
    task = client.seen[0]
    assert [i["source"]["media_type"] for i in task["images"]] == ["image/jpeg"]
    assert base64.b64decode(task["images"][0]["source"]["data"]) == JPEG
    assert "visitor's photo" in task["text"] and "Start with the visitor's photo" in task["text"]


def test_no_photo_keeps_the_task_text_only(tmp_path, monkeypatch):
    class Bench(designer.Workbench):
        def compile(self, v):
            return "ok"

    monkeypatch.setattr(designer, "Workbench", Bench)
    client = FakeClient([{"text": "stop"}])
    designer.generate("Tower", client, tmp_path, designer.Config(**CFG))
    assert client.seen[0]["images"] == [] and "visitor" not in client.seen[0]["text"]


def test_load_photo_checks_the_type_and_the_size(tmp_path):
    good, bad, big = tmp_path / "a.jpg", tmp_path / "b.txt", tmp_path / "c.png"
    good.write_bytes(JPEG)
    bad.write_bytes(b"hello, not an image")
    big.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * photos.MAX_PHOTO_BYTES)
    assert photos.load_photo(good)[0] == "image/jpeg"
    assert photos.media_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    with pytest.raises(ValueError, match="not a JPEG"):
        photos.load_photo(bad)
    with pytest.raises(ValueError, match="5 MB"):
        photos.load_photo(big)


def test_client_sends_the_photo_before_the_text():
    sdk = FakeSDK([msg([SimpleNamespace(type="text", text="ok")], "end_turn")])
    img = {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAAA"}}
    claude_client.DesignerClient(provider="anthropic", sdk=sdk).start("S", designer.TOOLS).send_user("go", [img])
    assert sdk.requests[0]["messages"][0]["content"] == [img, {"type": "text", "text": "go"}]


def test_cli_photo_needs_the_designer(tmp_path, capsys):
    from generator import cli
    photo = tmp_path / "p.jpg"
    photo.write_bytes(JPEG)
    assert cli.main(["generate", "--name", "X", "--engine", "massing", "--photo", str(photo), "--out", str(tmp_path)]) == 2
    assert "--photo needs --engine studio" in capsys.readouterr().err
