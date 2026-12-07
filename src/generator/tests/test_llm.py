import json
from types import SimpleNamespace as NS

import httpx

from generator.llm import (SUBMIT_PROGRAM, AnthropicClient, FakeClient, OpenAICompatClient, ToolResult, default_claude_client,
                           make_client, vertex_sdk)


def test_fake_client_scripts_tool_calls_and_text():
    c = FakeClient(["prog A", {"text": "thinking out loud"}, {"program": "prog B", "notes": "fixed"}])
    s = c.start("sys", [SUBMIT_PROGRAM])
    r1 = s.send_user("go")
    assert r1.tool_calls[0].name == "submit_program" and r1.tool_calls[0].input["program"] == "prog A"
    r2 = s.send_tool_results([ToolResult(r1.tool_calls[0].id, "error", True)])
    assert r2.tool_calls == [] and r2.text == "thinking out loud"
    r3 = s.send_user("call the tool")
    assert r3.tool_calls[0].input == {"program": "prog B", "notes": "fixed"}
    assert s.send_user("more").text.startswith("(fake client: script exhausted)")
    assert c.seen[1]["results"][0]["is_error"] is True


class FakeSDK:
    """Records create() kwargs and returns canned Message-like objects (shape of anthropic 2.x BetaMessage)."""

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []
        self.beta = NS(messages=NS(create=self._create))
        self.messages = NS(create=self._create)

    def _create(self, **kw):
        # snapshot: the session appends to the same list after the call
        self.calls.append({**kw, "messages": list(kw["messages"])})
        return self.replies.pop(0)


def msg(*blocks, stop="tool_use"):
    return NS(content=list(blocks), stop_reason=stop, model="claude-opus-5-5",
              usage=NS(input_tokens=100, output_tokens=50, cache_read_input_tokens=0))


def test_anthropic_session_request_shape_and_append_only_history():
    tool = NS(type="tool_use", id="toolu_1", name="submit_program", input={"program": "x", "notes": "n"})
    think = NS(type="thinking", thinking="", signature="sig")
    sdk = FakeSDK([msg(think, NS(type="text", text="Here it is."), tool), msg(NS(type="text", text="done"), stop="end_turn")])
    s = AnthropicClient(sdk_client=sdk).start("SYSTEM", [SUBMIT_PROGRAM])
    r = s.send_user("build it")
    assert r.text == "Here it is." and r.tool_calls[0].id == "toolu_1" and r.usage["input_tokens"] == 100
    s.send_tool_results([ToolResult("toolu_1", "compiled", False)], text="revise")

    first, second = sdk.calls
    assert first["model"] == "claude-opus-5-5"
    assert first["tool_choice"] == {"type": "auto"}                   # forced tool_choice is a 400 on Opus 5.5
    assert first["thinking"] == {"type": "adaptive"}
    assert first["output_config"] == {"effort": "high"}
    assert first["betas"] == ["server-side-fallback-2026-07-01"] and first["fallbacks"] == "default"
    assert first["tools"][0]["strict"] is True and first["tools"][0]["name"] == "submit_program"
    assert first["system"][0]["cache_control"] == {"type": "ephemeral"}
    # second request = first request's messages + the assistant reply as sent (thinking block kept) + one user turn
    assert second["messages"][0] == first["messages"][0]
    assert second["messages"][1]["content"][0] is think
    user = second["messages"][2]["content"]
    assert user[0] == {"type": "tool_result", "tool_use_id": "toolu_1", "content": "compiled", "is_error": False}
    assert user[1] == {"type": "text", "text": "revise"}


def test_anthropic_without_fallbacks_uses_plain_messages_api():
    sdk = FakeSDK([msg(NS(type="text", text="hi"), stop="end_turn")])
    AnthropicClient(sdk_client=sdk, fallbacks=False, effort="xhigh").start("S", [SUBMIT_PROGRAM]).send_user("x")
    assert "betas" not in sdk.calls[0] and sdk.calls[0]["output_config"] == {"effort": "xhigh"}


def test_openai_compat_round_trip_with_mock_transport():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        if len(seen) == 1:
            return httpx.Response(200, json={"model": "brickedup", "usage": {"prompt_tokens": 9, "completion_tokens": 3},
                "choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant", "content": None,
                    "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "submit_program",
                        "arguments": json.dumps({"program": "P", "notes": ""})}}]}}]})
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}]})

    c = OpenAICompatClient("brickedup", base_url="http://test/v1", http=httpx.Client(transport=httpx.MockTransport(handler)))
    s = c.start("SYS", [SUBMIT_PROGRAM])
    r = s.send_user("go")
    assert r.tool_calls[0].input["program"] == "P" and r.usage["input_tokens"] == 9
    assert seen[0]["tools"][0]["function"]["parameters"] == SUBMIT_PROGRAM["input_schema"]
    s.send_tool_results([ToolResult("c1", "compiled")])
    assert seen[1]["messages"][-1] == {"role": "tool", "tool_call_id": "c1", "content": "compiled"}
    assert seen[1]["messages"][0] == {"role": "system", "content": "SYS"}


# ---------------------------------------------------------------- Claude on Vertex AI

def test_vertex_client_turns_off_server_side_fallbacks():
    tool = NS(type="tool_use", id="toolu_1", name="submit_program", input={"program": "x", "notes": "n"})
    sdk = FakeSDK([msg(tool)])
    c = make_client("vertex", sdk_client=sdk, effort="medium")
    c.start("SYSTEM", [SUBMIT_PROGRAM]).send_user("build it")
    (call,) = sdk.calls
    assert "fallbacks" not in call and "betas" not in call           # Vertex rejects the Claude-API-only beta
    assert call["model"] == "claude-opus-5-5" and call["output_config"] == {"effort": "medium"}
    assert call["tools"][0]["strict"] is True and call["system"][0]["cache_control"] == {"type": "ephemeral"}


def test_vertex_sdk_reads_project_and_region_from_env(monkeypatch):
    monkeypatch.delenv("CLOUD_ML_REGION", raising=False)
    monkeypatch.delenv("ANTHROPIC_VERTEX_PROJECT_ID", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "proj-a")
    sdk = vertex_sdk()
    assert sdk.project_id == "proj-a" and sdk.region == "global"
    monkeypatch.setenv("ANTHROPIC_VERTEX_PROJECT_ID", "proj-b")
    monkeypatch.setenv("CLOUD_ML_REGION", "us-east5")
    sdk = vertex_sdk()
    assert sdk.project_id == "proj-b" and sdk.region == "us-east5"


def test_vertex_sdk_without_a_project_is_a_clear_error(monkeypatch):
    for k in ("ANTHROPIC_VERTEX_PROJECT_ID", "GOOGLE_CLOUD_PROJECT"):
        monkeypatch.delenv(k, raising=False)
    try:
        vertex_sdk()
    except ValueError as e:
        assert "ANTHROPIC_VERTEX_PROJECT_ID" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_default_claude_client_follows_the_vertex_project(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_VERTEX_PROJECT_ID", raising=False)
    assert default_claude_client() == "anthropic"
    monkeypatch.setenv("ANTHROPIC_VERTEX_PROJECT_ID", "ac215-bricks")
    assert default_claude_client() == "vertex"
