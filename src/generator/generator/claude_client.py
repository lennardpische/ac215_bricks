"""Claude for the designer agent: a multi-tool session (generator/designer.py) on the Claude API or on Vertex AI.

    client = make_designer_client()                   # provider from the environment (see `provider_from_env`)
    session = client.start(system=SYSTEM, tools=TOOLS)
    turn = session.send_user("Build ...")
    turn = session.send_tool_results([ToolResult(id, [text block, image block, ...])])

What it adds over llm.AnthropicClient (the classic one-tool agent, unchanged):
  - tool results may be lists of content blocks (text and base64 PNG/JPEG images: the agent looks at its renders
    and at reference photos);
  - server tools pass through untouched (web search; on Vertex only the basic `web_search_20250305` exists);
  - context editing (beta `context-management-2025-06-27`, `clear_tool_uses_20250919`): old tool results, the
    heavy images above all, are cleared server-side once the conversation grows, so a 40-turn run stays affordable;
    the history this client keeps is never edited (append-only: Claude Opus 5.5 ties thinking to the conversation);
  - streaming (programs are long), and `pause_turn` from server tools is continued automatically;
  - refusals: on the Claude API the server-side fallback (`fallbacks="default"`); on Vertex the SDK's client-side
    BetaRefusalFallbackMiddleware with one BetaFallbackState per conversation.

Providers:
  anthropic  anthropic.Anthropic(): ANTHROPIC_API_KEY, or another credential the SDK finds
  vertex     anthropic.AnthropicVertex(project_id, region): Google ADC / the pod's service account, no key.
             VERTEX_PROJECT_ID or GOOGLE_CLOUD_PROJECT, VERTEX_REGION (default "global")
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

from .llm import DEFAULT_MODEL, Reply, ToolCall, ToolResult

CONTEXT_BETA = "context-management-2025-06-27"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODEL = "claude-opus-4-8"


def provider_from_env() -> str:
    """`CLAUDE_PROVIDER` wins (anthropic | vertex); else anthropic when ANTHROPIC_API_KEY is set; else vertex when a
    GCP project is configured; else anthropic (the SDK may still find a credential, e.g. `ant auth login`)."""
    p = (os.environ.get("CLAUDE_PROVIDER") or "").strip().lower()
    if p in ("anthropic", "vertex"):
        return p
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("VERTEX_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT"):
        return "vertex"
    return "anthropic"


def web_search_tool(provider: str, max_uses: int = 5) -> dict:
    # dynamic-filtering web search is Claude API only; Vertex has the basic variant
    t = "web_search_20260318" if provider == "anthropic" else "web_search_20250305"
    return {"type": t, "name": "web_search", "max_uses": max_uses}


@dataclass
class DesignerClient:
    provider: str
    model: str = DEFAULT_MODEL
    effort: str = "high"
    max_tokens: int = 64000
    context_editing: bool = True
    sdk: Any = None
    name: str = field(init=False)

    def __post_init__(self):
        self.name = self.provider
        if self.sdk is None:
            self.sdk = _make_sdk(self.provider)

    def start(self, system: str, tools: list[dict]) -> "DesignerSession":
        return DesignerSession(self, system, tools)


def _make_sdk(provider: str):
    import anthropic
    if provider == "vertex":
        project = os.environ.get("VERTEX_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")
        region = os.environ.get("VERTEX_REGION", "global")
        mw = [anthropic.BetaRefusalFallbackMiddleware([{"model": FALLBACK_MODEL}])] if hasattr(anthropic, "BetaRefusalFallbackMiddleware") else []
        kw = {"middleware": mw} if mw else {}
        return anthropic.AnthropicVertex(project_id=project, region=region, **kw)
    return anthropic.Anthropic()


class DesignerSession:
    def __init__(self, client: DesignerClient, system: str, tools: list[dict]):
        self.c = client
        self.system = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        # client tools get strict schemas; server tools (they have a `type`) go as they are
        self.tools = [t if "type" in t else {**t, "strict": True} for t in tools]
        self.messages: list[dict] = []
        self.state = None
        if client.provider == "vertex":
            try:
                import anthropic
                self.state = anthropic.BetaFallbackState()
            except (ImportError, AttributeError):
                self.state = None

    def _kwargs(self) -> dict:
        betas: list[str] = []
        kw: dict[str, Any] = dict(model=self.c.model, max_tokens=self.c.max_tokens, system=self.system, tools=self.tools,
                                  tool_choice={"type": "auto"}, thinking={"type": "adaptive"},
                                  output_config={"effort": self.c.effort}, messages=self.messages)
        if self.c.context_editing:
            betas.append(CONTEXT_BETA)
            kw["context_management"] = {"edits": [{"type": "clear_tool_uses_20250919"}]}
        if self.c.provider == "anthropic":
            betas.append(FALLBACK_BETA)
            kw["fallbacks"] = "default"
        if betas:
            kw["betas"] = betas
        return kw

    def _once(self):
        kw = self._kwargs()
        if self.state is not None:
            with self.state:
                with self.c.sdk.beta.messages.stream(**kw) as s:
                    return s.get_final_message()
        with self.c.sdk.beta.messages.stream(**kw) as s:
            return s.get_final_message()

    def _call(self) -> Reply:
        usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0}
        texts: list[str] = []
        calls: list[ToolCall] = []
        for _ in range(6):                     # pause_turn: a server tool paused a long turn; continue it
            resp = self._once()
            self.messages.append({"role": "assistant", "content": resp.content})     # exactly as sent
            u = resp.usage
            usage["input_tokens"] += int(getattr(u, "input_tokens", 0) or 0)
            usage["output_tokens"] += int(getattr(u, "output_tokens", 0) or 0)
            usage["cache_read_input_tokens"] += int(getattr(u, "cache_read_input_tokens", 0) or 0)
            for b in resp.content:
                t = getattr(b, "type", None)
                if t == "text":
                    texts.append(b.text)
                elif t == "tool_use":
                    calls.append(ToolCall(b.id, b.name, dict(b.input)))
            if resp.stop_reason != "pause_turn":
                break
        return Reply(text="".join(texts), tool_calls=calls, stop_reason=resp.stop_reason or "", model=resp.model, usage=usage)

    def send_user(self, text: str, images: list[dict] | None = None) -> Reply:
        self.messages.append({"role": "user", "content": [*(images or []), {"type": "text", "text": text}]})
        return self._call()

    def send_tool_results(self, results: list[ToolResult], text: str | None = None) -> Reply:
        content: list[dict] = []
        for r in results:
            body = r.content if isinstance(r.content, list) else [{"type": "text", "text": str(r.content)}]
            content.append({"type": "tool_result", "tool_use_id": r.tool_call_id, "content": body, "is_error": r.is_error})
        if text:
            content.append({"type": "text", "text": text})
        self.messages.append({"role": "user", "content": content})
        return self._call()


def make_designer_client(provider: str | None = None, model: str | None = None, effort: str = "high",
                         context_editing: bool = True) -> DesignerClient:
    return DesignerClient(provider=provider or provider_from_env(), model=model or DEFAULT_MODEL, effort=effort,
                          context_editing=context_editing)
