import threading

import pytest

from stt_dictator.config import LLMConfig
from stt_dictator.constants import CLEANUP_PROMPT
from stt_dictator.errors import LLMError
from stt_dictator.llm import LLMCleaner


class FakeResponse:
    status_code = 200

    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeClient:
    payload = {"choices": [{"message": {"content": "Clean text."}}]}
    last_request = None

    def __init__(self, timeout):
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def post(self, endpoint, headers, json):
        type(self).last_request = (endpoint, headers, json)
        return FakeResponse(self.payload)


def test_openai_compatible_prompt_and_response(monkeypatch):
    monkeypatch.setattr("stt_dictator.llm.httpx.Client", FakeClient)
    config = LLMConfig(enabled=True, provider="local", model="local-model")
    result = LLMCleaner(config).clean("um raw text", threading.Event())

    assert result == "Clean text."
    endpoint, headers, body = FakeClient.last_request
    assert endpoint.startswith("http://127.0.0.1:")
    assert "Authorization" not in headers
    assert body["messages"][0]["content"] == CLEANUP_PROMPT
    assert body["messages"][1]["content"] == "um raw text"
    assert body["temperature"] == 0


def test_cloud_cleanup_requires_environment_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cleaner = LLMCleaner(LLMConfig(enabled=True, provider="openai"))
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        cleaner.clean("text", threading.Event())


def test_anthropic_response(monkeypatch):
    FakeClient.payload = {"content": [{"type": "text", "text": "Cleaned."}]}
    monkeypatch.setattr("stt_dictator.llm.httpx.Client", FakeClient)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    cleaner = LLMCleaner(LLMConfig(enabled=True, provider="anthropic", model="claude-test"))
    assert cleaner.clean("raw", threading.Event()) == "Cleaned."
    _, headers, body = FakeClient.last_request
    assert headers["x-api-key"] == "test-key"
    assert body["system"] == CLEANUP_PROMPT
