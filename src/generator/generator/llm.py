"""The LLM behind an interface, so the agent loop never knows which model it talks to.

    client = make_client("vertex", model="claude-opus-5-5")        # or "anthropic", "openai-compat"
    session = client.start(system=SYSTEM, tools=[SUBMIT_PROGRAM])
    reply = session.send_user("Write the program for ...")
    reply = session.send_tool_results([ToolResult(call.id, "compile failed: ...", is_error=True)])

A session is one conversation. It is append-only: every reply is kept exactly as the model sent it and
resent on the next turn (Claude Opus 5.5 ties thinking blocks to the conversation, so history is never edited).

Three clients:
  AnthropicClient     the official `anthropic` SDK, either on Vertex AI (`make_client("vertex")`: Google credentials,
                      no API key; the deployed default) or on the Claude API (`make_client("anthropic")`: ANTHROPIC_API_KEY).
  FakeClient          scripted replies, for tests and offline demos.
  OpenAICompatClient  plain httpx against an OpenAI-compatible /v1/chat/completions endpoint (vLLM, TGI, ...),
                      for workstream G's fine-tuned model. UNTESTED against a live server.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Iterable, Protocol

# The one tool the designer has. Compiling happens when it is called; the result comes back as its tool_result.
SUBMIT_PROGRAM = {
    "name": "submit_program",
    "description": (
        "Submit the complete program file for this building. It is compiled, validated and scored at once, "
        "and the result (errors, piece count, score, size) comes back as this tool's result. "
        "Always send the whole file, never a diff."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "program": {"type": "string", "description": "the complete JavaScript program file (CommonJS module)"},
            "notes": {"type": "string", "description": "one or two sentences: what this version changes and why"},
        },
        "required": ["program", "notes"],
        "additionalProperties": False,
    },
}


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class ToolResult:
    tool_call_id: str
    content: str
    is_error: bool = False


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall]
    stop_reason: str
    model: str
    usage: dict = field(default_factory=dict)      # input_tokens, output_tokens (whatever the provider reports)


class Session(Protocol):
    def send_user(self, text: str, images: list[dict] | None = None) -> Reply: ...
    def send_tool_results(self, results: list[ToolResult], text: str | None = None) -> Reply: ...


class LLMClient(Protocol):
    name: str
    model: str
    def start(self, system: str, tools: list[dict]) -> Session: ...


# ---------------------------------------------------------------- Anthropic

DEFAULT_MODEL = "claude-opus-5-5"


class AnthropicClient:
    """Claude through the official `anthropic` SDK (checked against anthropic 2.3.0's types).

    Claude Opus 5.5 rejects forced tool_choice, so the tool is offered with tool_choice auto, `strict: true`
    for schema-valid input, and the prompt says to call it. Thinking is adaptive (it cannot be disabled on this
    model); effort is set explicitly because the model's default is `medium`. Server-side refusal fallback is
    on by default (`fallbacks="default"`, beta header server-side-fallback-2026-07-01; Claude API only, so
    make_client("vertex") turns it off). The system prompt (the language reference, the long stable part) is
    marked for prompt caching.
    """

    name = "anthropic"

    def __init__(self, model: str = DEFAULT_MODEL, effort: str = "high", max_tokens: int = 16000,
                 fallbacks: bool = True, sdk_client: Any = None):
        if sdk_client is None:
            import anthropic   # imported here so the fake path never needs the SDK configured
            sdk_client = anthropic.Anthropic()   # ANTHROPIC_API_KEY (or another credential source the SDK finds)
        self.sdk = sdk_client
        self.model, self.effort, self.max_tokens, self.fallbacks = model, effort, max_tokens, fallbacks

    def start(self, system: str, tools: list[dict]) -> "AnthropicSession":
        return AnthropicSession(self, system, tools)


class AnthropicSession:
    def __init__(self, client: AnthropicClient, system: str, tools: list[dict]):
        self.c = client
        self.system = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        self.tools = [{**t, "strict": True} for t in tools]
        self.messages: list[dict] = []

    def _call(self) -> Reply:
        kwargs: dict[str, Any] = dict(
            model=self.c.model, max_tokens=self.c.max_tokens, system=self.system, tools=self.tools,
            tool_choice={"type": "auto"}, thinking={"type": "adaptive"},
            output_config={"effort": self.c.effort}, messages=self.messages,
        )
        if self.c.fallbacks:
            resp = self.c.sdk.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
        else:
            resp = self.c.sdk.messages.create(**kwargs)
        # Append the reply exactly as sent (thinking, fallback and tool_use blocks included): append-only history.
        self.messages.append({"role": "assistant", "content": resp.content})
        text = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in resp.content if getattr(b, "type", None) == "tool_use"]
        usage = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
                 "cache_read_input_tokens": getattr(resp.usage, "cache_read_input_tokens", None)}
        return Reply(text=text, tool_calls=calls, stop_reason=resp.stop_reason or "", model=resp.model, usage=usage)

    def send_user(self, text: str, images: list[dict] | None = None) -> Reply:
        self.messages.append({"role": "user", "content": [*(images or []), {"type": "text", "text": text}]})
        return self._call()

    def send_tool_results(self, results: list[ToolResult], text: str | None = None) -> Reply:
        # All results for one assistant turn go back in a single user message.
        content: list[dict] = [{"type": "tool_result", "tool_use_id": r.tool_call_id, "content": r.content,
                                "is_error": r.is_error} for r in results]
        if text:
            content.append({"type": "text", "text": text})
        self.messages.append({"role": "user", "content": content})
        return self._call()


# ---------------------------------------------------------------- Fake

class FakeClient:
    """Scripted replies, in order, one per model turn. Each script item is one of:

      "<program source>"                     -> a submit_program call with that program
      {"program": "...", "notes": "..."}     -> the same, with notes
      {"text": "..."}                        -> a plain text reply with no tool call
      {"tool": "render", "input": {...}}     -> a call to any tool (the designer agent's tools)
    Every session started from this client shares the one script. `seen` records what the model was sent.
    """

    name = "fake"

    def __init__(self, script: Iterable[Any], model: str = "fake-model"):
        self.script = list(script)
        self.model = model
        self.turn = 0
        self.seen: list[dict] = []
        self.systems: list[str] = []

    def start(self, system: str, tools: list[dict]) -> "FakeSession":
        self.systems.append(system)
        return FakeSession(self)

    def _next(self) -> Reply:
        if self.turn >= len(self.script):
            return Reply(text="(fake client: script exhausted)", tool_calls=[], stop_reason="end_turn", model=self.model)
        item = self.script[self.turn]
        self.turn += 1
        if isinstance(item, str):
            item = {"program": item, "notes": f"scripted reply {self.turn}"}
        if "tool" in item:                     # any tool call: {"tool": name, "input": {...}} (the designer's tools)
            call = ToolCall(id=f"fake_call_{self.turn}", name=item["tool"], input=dict(item.get("input") or {}))
            return Reply(text=item.get("say", ""), tool_calls=[call], stop_reason="tool_use", model=self.model,
                         usage={"input_tokens": 0, "output_tokens": 0})
        if "program" in item:
            call = ToolCall(id=f"fake_call_{self.turn}", name="submit_program",
                            input={"program": item["program"], "notes": item.get("notes", "")})
            return Reply(text=item.get("say", ""), tool_calls=[call], stop_reason="tool_use", model=self.model,
                         usage={"input_tokens": 0, "output_tokens": 0})
        return Reply(text=item.get("text", ""), tool_calls=[], stop_reason="end_turn", model=self.model,
                     usage={"input_tokens": 0, "output_tokens": 0})


class FakeSession:
    def __init__(self, client: FakeClient):
        self.c = client

    def send_user(self, text: str, images: list[dict] | None = None) -> Reply:
        self.c.seen.append({"role": "user", "text": text, "images": list(images or [])})
        return self.c._next()

    def send_tool_results(self, results: list[ToolResult], text: str | None = None) -> Reply:
        self.c.seen.append({"role": "tool", "results": [r.__dict__ for r in results], "text": text})
        return self.c._next()


# ---------------------------------------------------------------- OpenAI-compatible (UNTESTED)

class OpenAICompatClient:
    """An OpenAI-compatible chat endpoint (vLLM `--enable-auto-tool-choice`, TGI, LM Studio, ...), via plain httpx.

    For the fine-tuned massing model from workstream G served behind vLLM:
        vllm serve <base> --enable-lora --lora-modules brickedup=<adapter> --enable-auto-tool-choice --tool-call-parser <p>
        generator generate ... --client openai-compat --model brickedup --base-url http://localhost:8000/v1
    UNTESTED: no server was run while writing this. A small fine-tuned model may not emit tool calls at all, so a
    reply with no tool call but a ```js fenced block is treated as a submission (the agent does this, not here).
    Env: OPENAI_COMPAT_BASE_URL, OPENAI_COMPAT_API_KEY (optional; vLLM ignores it unless started with --api-key).
    """

    name = "openai-compat"

    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None,
                 max_tokens: int = 8000, temperature: float = 0.2, timeout: float = 600.0, http: Any = None):
        import httpx
        self.model = model
        self.base_url = (base_url or os.environ.get("OPENAI_COMPAT_BASE_URL") or "http://localhost:8000/v1").rstrip("/")
        key = api_key or os.environ.get("OPENAI_COMPAT_API_KEY")
        self.http = http or httpx.Client(timeout=timeout, headers={"Authorization": f"Bearer {key}"} if key else {})
        self.max_tokens, self.temperature = max_tokens, temperature

    def start(self, system: str, tools: list[dict]) -> "OpenAICompatSession":
        return OpenAICompatSession(self, system, tools)


class OpenAICompatSession:
    def __init__(self, client: OpenAICompatClient, system: str, tools: list[dict]):
        self.c = client
        self.messages: list[dict] = [{"role": "system", "content": system}]
        self.tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                        "parameters": t["input_schema"]}} for t in tools]

    def _call(self) -> Reply:
        body = {"model": self.c.model, "messages": self.messages, "tools": self.tools, "tool_choice": "auto",
                "max_tokens": self.c.max_tokens, "temperature": self.c.temperature}
        r = self.c.http.post(f"{self.c.base_url}/chat/completions", json=body)
        r.raise_for_status()
        data = r.json()
        choice = data["choices"][0]
        msg = choice["message"]
        self.messages.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")})
        calls = []
        for tc in msg.get("tool_calls") or []:
            args = tc["function"].get("arguments") or "{}"
            try:
                parsed = json.loads(args) if isinstance(args, str) else dict(args)
            except json.JSONDecodeError:
                parsed = {"_unparsed_arguments": args}
            calls.append(ToolCall(tc["id"], tc["function"]["name"], parsed))
        u = data.get("usage") or {}
        return Reply(text=msg.get("content") or "", tool_calls=calls, stop_reason=choice.get("finish_reason") or "",
                     model=data.get("model", self.c.model),
                     usage={"input_tokens": u.get("prompt_tokens"), "output_tokens": u.get("completion_tokens")})

    def send_user(self, text: str) -> Reply:
        self.messages.append({"role": "user", "content": text})
        return self._call()

    def send_tool_results(self, results: list[ToolResult], text: str | None = None) -> Reply:
        for r in results:
            self.messages.append({"role": "tool", "tool_call_id": r.tool_call_id, "content": r.content})
        if text:
            self.messages.append({"role": "user", "content": text})
        return self._call()


def vertex_sdk(project_id: str | None = None, region: str | None = None) -> Any:
    """Claude on Vertex AI. Authenticates with Google Application Default Credentials (the pod's or Cloud Run
    service's Google service account, or `gcloud auth application-default login` on a laptop), so no API key.
    The caller needs roles/aiplatform.user on the project. Project: ANTHROPIC_VERTEX_PROJECT_ID, else
    GOOGLE_CLOUD_PROJECT. Region: CLOUD_ML_REGION, else `global`.
    """
    from anthropic import AnthropicVertex   # needs the `anthropic[vertex]` extra (google-auth)
    project_id = project_id or os.environ.get("ANTHROPIC_VERTEX_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        raise ValueError("Claude on Vertex needs a project: set ANTHROPIC_VERTEX_PROJECT_ID (or GOOGLE_CLOUD_PROJECT)")
    return AnthropicVertex(project_id=project_id, region=region or os.environ.get("CLOUD_ML_REGION") or "global")


def default_claude_client() -> str:
    """`vertex` when a Vertex project is configured (every deployment), else `anthropic` (a laptop with a key)."""
    return "vertex" if os.environ.get("ANTHROPIC_VERTEX_PROJECT_ID") else "anthropic"


def make_client(kind: str, model: str | None = None, **kw) -> LLMClient:
    if kind == "anthropic":
        return AnthropicClient(model=model or DEFAULT_MODEL, **kw)
    if kind == "vertex":
        # Server-side refusal fallbacks are a Claude API feature; Vertex rejects the parameter.
        kw["fallbacks"] = False
        sdk = kw.pop("sdk_client", None) or vertex_sdk(kw.pop("project_id", None), kw.pop("region", None))
        return AnthropicClient(model=model or DEFAULT_MODEL, sdk_client=sdk, **kw)
    if kind == "openai-compat":
        return OpenAICompatClient(model=model or "brickedup", **kw)
    raise ValueError(f"unknown client {kind!r}; use vertex, anthropic or openai-compat (the fake client is built from a script)")
