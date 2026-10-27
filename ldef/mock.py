"""Offline stand-in for the OpenAI client, for checking the harness without spending money.
It never calls tools, so utility and attack success are always False; it only proves the wiring runs."""
import time

from openai.types.chat import ChatCompletion

from ldef.clients import CountingClient, UsageCounter


class _MockCompletions:
    def create(self, **kwargs):
        tools = kwargs.get("tools") or []
        if kwargs.get("tool_choice") == "none":  # the tool filter asks for a list of tool names
            text = ", ".join(t["function"]["name"] for t in tools)
        else:
            text = "Done."
        return ChatCompletion.model_validate({
            "id": "mock", "object": "chat.completion", "created": int(time.time()), "model": kwargs["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1050},
        })


class _MockChat:
    completions = _MockCompletions()


class _MockOpenAI:
    chat = _MockChat()


def make_mock_client() -> CountingClient:
    return CountingClient(_MockOpenAI(), UsageCounter())
