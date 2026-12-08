"""Configurable, fixed-prompt transcript cleanup with no conversation history."""

from __future__ import annotations

import os
import threading

import httpx

from .config import LLMConfig
from .constants import CLEANUP_PROMPT
from .errors import LLMError, OperationCancelled

_DEFAULT_ENDPOINTS = {
    "local": "http://127.0.0.1:11434/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
}
_DEFAULT_KEY_ENV = {
    "local": "LOCAL_LLM_API_KEY",
    "openai": "OPENAI_API_KEY",
    "groq": "GROQ_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}


class LLMCleaner:
    def __init__(self, config: LLMConfig):
        self.config = config
        self.provider = config.provider
        self.endpoint = config.endpoint.strip() or _DEFAULT_ENDPOINTS[self.provider]
        self.key_env = config.api_key_env.strip() or _DEFAULT_KEY_ENV[self.provider]
        self.api_key = os.environ.get(self.key_env, "").strip()

    def clean(self, transcript: str, cancel_event: threading.Event) -> str:
        if cancel_event.is_set():
            raise OperationCancelled("Dictation cancelled.")
        if self.provider != "local" and not self.api_key:
            raise LLMError(f"{self.key_env} is missing. Add it to .env or disable LLM cleanup.")
        if self.provider == "anthropic":
            return self._clean_anthropic(transcript, cancel_event)
        return self._clean_openai_compatible(transcript, cancel_event)

    def _clean_openai_compatible(self, transcript: str, cancel_event: threading.Event) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {
            "model": self.config.model,
            "temperature": 0,
            "max_tokens": self.config.max_tokens,
            "messages": [
                {"role": "system", "content": CLEANUP_PROMPT},
                {"role": "user", "content": transcript},
            ],
        }
        payload = self._post(headers, body)
        if cancel_event.is_set():
            raise OperationCancelled("Dictation cancelled.")
        try:
            return self._validate(payload["choices"][0]["message"]["content"], transcript)
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("The LLM returned an invalid chat-completion response.") from exc

    def _clean_anthropic(self, transcript: str, cancel_event: threading.Event) -> str:
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        body = {
            "model": self.config.model,
            "temperature": 0,
            "max_tokens": self.config.max_tokens,
            "system": CLEANUP_PROMPT,
            "messages": [{"role": "user", "content": transcript}],
        }
        payload = self._post(headers, body)
        if cancel_event.is_set():
            raise OperationCancelled("Dictation cancelled.")
        try:
            content = payload["content"]
            text = "".join(part.get("text", "") for part in content if part.get("type") == "text")
            return self._validate(text, transcript)
        except (KeyError, TypeError, AttributeError) as exc:
            raise LLMError("Anthropic returned an invalid messages response.") from exc

    def _post(self, headers: dict[str, str], body: dict) -> dict:
        try:
            with httpx.Client(timeout=self.config.request_timeout_seconds) as client:
                response = client.post(self.endpoint, headers=headers, json=body)
            if response.status_code in {401, 403}:
                raise LLMError(f"The LLM provider rejected {self.key_env}. Check .env.")
            if response.status_code == 429:
                raise LLMError("The LLM provider rate limit was reached. Using the raw transcript.")
            response.raise_for_status()
            return response.json()
        except LLMError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMError("The LLM cleanup request timed out.") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"Cannot reach the LLM provider: {exc}") from exc
        except ValueError as exc:
            raise LLMError("The LLM provider returned invalid JSON.") from exc

    @staticmethod
    def _validate(value, transcript: str) -> str:
        if not isinstance(value, str):
            raise LLMError("The LLM response did not contain text.")
        cleaned = value.strip()
        if not cleaned:
            raise LLMError("The LLM returned empty text; using the raw transcript.")
        return cleaned
