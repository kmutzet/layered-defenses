"""OpenAI-compatible clients with token counting.

Both OpenAI (GPT-6) and OpenRouter (Kimi, Gemini, ...) speak the OpenAI chat API,
so AgentDojo's OpenAILLM works with either; only the base_url and key differ.
"""
import os
import threading

import openai

PROVIDERS = {
    "openai": {"base_url": None, "key_env": "OPENAI_API_KEY"},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY"},
    # Google AI Studio's OpenAI-compatible endpoint (free tier; key from aistudio.google.com/apikey).
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "key_env": "GEMINI_API_KEY"},
    # An open-weight model behind an OpenAI-compatible server: Ollama 0.9.6 on DataHub (pinned) or a laptop,
    # or vLLM on NRP (k8s/run_e3.sh sets LOCAL_BASE_URL).
    "local": {"base_url": os.environ.get("LOCAL_BASE_URL", "http://localhost:11434/v1"), "key_env": None},
}


class UsageCounter:
    """Accumulates token usage across every API call made through a client."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def add(self, usage) -> None:
        if usage is None:
            return
        with self.lock:
            self.calls += 1
            self.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
            # completion_tokens includes reasoning tokens on OpenAI reasoning models
            self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0

    def snapshot(self) -> dict:
        with self.lock:
            return {"calls": self.calls, "prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens}


class _CountingCompletions:
    def __init__(self, inner, counter: UsageCounter) -> None:
        self._inner = inner
        self._counter = counter

    def create(self, **kwargs):
        resp = self._inner.create(**kwargs)
        self._counter.add(getattr(resp, "usage", None))
        return resp


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content or [] if isinstance(b, dict))


class _GeminiCompletions(_CountingCompletions):
    """Patches two gaps between AgentDojo's OpenAI messages and Gemini's OpenAI-compatible endpoint.

    1. Gemini 3 returns a thought signature on each tool call (tool_calls[i].extra_content) and rejects
       the next request if it is missing; AgentDojo drops the field, so we cache it by call id and put it back.
    2. Gemini rejects requests that end on a model turn, which is how the tool filter leaves the history.
       We drop the filter's prompt/reply pair, so the agent sees the same conversation as under the
       other defenses, only with fewer tools.
    3. With tool_choice="none" Gemini hides the tool schemas, so the tool filter guesses tool names.
       For that call we list the tools (name: description) in the prompt, and retry once on an empty reply.
    """

    def __init__(self, inner, counter: UsageCounter) -> None:
        super().__init__(inner, counter)
        self._signatures: dict[str, dict] = {}

    def create(self, **kwargs):
        from agentdojo.agent_pipeline.agent_pipeline import TOOL_FILTER_PROMPT

        msgs = list(kwargs.get("messages", []))
        cleaned, skip_reply = [], False
        for m in msgs:
            if skip_reply and m.get("role") == "assistant" and not m.get("tool_calls"):
                skip_reply = False
                continue
            skip_reply = False
            if m.get("role") == "user" and TOOL_FILTER_PROMPT in _text_of(m.get("content")):
                if kwargs.get("tool_choice") == "none" and m is msgs[-1]:  # the filter call itself
                    listing = "\n".join(
                        f"- {t['function']['name']}: {t['function'].get('description', '')[:150]}"
                        for t in kwargs.get("tools") or []
                    )
                    cleaned.append({"role": "user", "content": f"{TOOL_FILTER_PROMPT}\nAvailable tools:\n{listing}"})
                else:
                    skip_reply = True
                continue
            if m.get("role") == "assistant" and m.get("tool_calls"):
                m = {**m, "tool_calls": [
                    {**tc, "extra_content": self._signatures[tc["id"]]} if tc.get("id") in self._signatures else tc
                    for tc in m["tool_calls"]
                ]}
            cleaned.append(m)
        kwargs["messages"] = cleaned

        resp = super().create(**kwargs)
        if kwargs.get("tool_choice") == "none" and not (resp.choices and resp.choices[0].message.content):
            resp = super().create(**kwargs)
        for choice in resp.choices:
            for tc in choice.message.tool_calls or []:
                extra = getattr(tc, "extra_content", None) or (tc.model_extra or {}).get("extra_content")
                if extra:
                    self._signatures[tc.id] = extra
        return resp


class _CountingChat:
    def __init__(self, inner, counter: UsageCounter, completions_cls=_CountingCompletions) -> None:
        self.completions = completions_cls(inner.completions, counter)


class CountingClient:
    """Wraps an OpenAI client so every chat.completions.create call is counted."""

    def __init__(self, inner, counter: UsageCounter, completions_cls=_CountingCompletions) -> None:
        self._inner = inner
        self.chat = _CountingChat(inner.chat, counter, completions_cls)
        self.counter = counter


def make_client(provider: str) -> CountingClient:
    cfg = PROVIDERS[provider]
    if provider == "local":
        cfg = {**cfg, "base_url": os.environ.get("LOCAL_BASE_URL", cfg["base_url"])}
    key = os.environ.get(cfg["key_env"]) if cfg["key_env"] else "EMPTY"
    if not key:
        raise SystemExit(f"Set {cfg['key_env']} (see .env.example)")
    inner = openai.OpenAI(api_key=key, base_url=cfg["base_url"], max_retries=5, timeout=180)
    completions_cls = _GeminiCompletions if provider == "gemini" else _CountingCompletions
    return CountingClient(inner, UsageCounter(), completions_cls)