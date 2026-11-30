"""
Tests for AnthropicProvider — the request it sends, checked against a mocked Messages API.

No network: an httpx MockTransport records each request and answers with a streamed message.
"""

import json

import anthropic
import httpx
import pytest

from style_checker.reviewer import AnthropicProvider, ModelRefusalError

CLEAN_REVIEW = "# Review Results\n\n## Summary\nNone.\n\n## Issues Found\n0\n"


def _sse(text, stop_reason="end_turn"):
    """A streamed Messages API response carrying one text block."""
    events = [
        ("message_start", {"type": "message_start", "message": {
            "id": "msg_test", "type": "message", "role": "assistant", "model": "test",
            "content": [], "stop_reason": None, "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1}}}),
        ("content_block_start", {"type": "content_block_start", "index": 0,
                                 "content_block": {"type": "text", "text": ""}}),
        ("content_block_delta", {"type": "content_block_delta", "index": 0,
                                 "delta": {"type": "text_delta", "text": text}}),
        ("content_block_stop", {"type": "content_block_stop", "index": 0}),
        ("message_delta", {"type": "message_delta",
                           "delta": {"stop_reason": stop_reason, "stop_sequence": None},
                           "usage": {"output_tokens": 1}}),
        ("message_stop", {"type": "message_stop"}),
    ]
    return "".join(f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in events)


def _provider(text=CLEAN_REVIEW, stop_reason="end_turn", **kwargs):
    """An AnthropicProvider whose client talks to a mock; returns (provider, recorded bodies)."""
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, headers={"content-type": "text/event-stream"},
                              text=_sse(text, stop_reason))

    provider = AnthropicProvider(api_key="test-key", **kwargs)
    provider.client = anthropic.Anthropic(
        api_key="test-key", max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return provider, bodies


class TestRequestShape:
    """Current models reject `budget_tokens` and non-default sampling; the request must not send them."""

    def test_default_model_is_sonnet_5_5(self):
        provider, bodies = _provider()
        provider.check_single_rule("prompt")
        assert bodies[-1]["model"] == "claude-sonnet-5-5"

    def test_adaptive_thinking_with_explicit_effort(self):
        provider, bodies = _provider()
        provider.check_single_rule("prompt")
        body = bodies[-1]
        assert body["thinking"] == {"type": "adaptive"}
        assert body["output_config"] == {"effort": "high"}

    def test_no_sampling_or_thinking_budget_sent(self):
        provider, bodies = _provider()
        provider.check_single_rule("prompt")
        body = bodies[-1]
        assert "temperature" not in body
        assert "budget_tokens" not in json.dumps(body)

    def test_another_current_model_is_passed_through(self):
        provider, bodies = _provider(model="claude-opus-5-5")
        provider.check_single_rule("prompt")
        assert bodies[-1]["model"] == "claude-opus-5-5"
        assert "temperature" not in bodies[-1]

    def test_review_text_is_parsed(self):
        provider, _ = _provider()
        assert provider.check_single_rule("prompt")["issues_found"] == 0


class TestRefusal:
    """A refused request must count as a failed rule check, not as a clean result."""

    def test_refusal_raises(self):
        provider, _ = _provider(text="", stop_reason="refusal")
        with pytest.raises(ModelRefusalError, match="refus"):
            provider.check_single_rule("prompt")
