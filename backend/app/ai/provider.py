"""Local-first model provider abstraction for the AI Coach."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import URLError
from urllib.request import Request, urlopen


class ModelProviderError(RuntimeError):
    """Raised when a configured model cannot produce a response."""


@dataclass(frozen=True)
class ModelResponse:
    content: str
    provider: str
    model: str


COACH_RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "summary",
        "current_situation",
        "evidence",
        "hypotheses",
        "missing_information",
        "recommendation",
        "why",
        "reassessment",
        "confidence",
        "limitations",
    ],
    "properties": {
        "summary": {"type": "string"},
        "current_situation": {"type": "string"},
        "evidence": {
            "type": "array",
            "maxItems": 2,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["evidence_id", "explanation", "relevance"],
                "properties": {
                    "evidence_id": {"type": "string"},
                    "explanation": {"type": "string"},
                    "relevance": {"type": "string"},
                },
            },
        },
        "hypotheses": {"type": "array", "maxItems": 2, "items": {"type": "string"}},
        "missing_information": {"type": "array", "maxItems": 2, "items": {"type": "string"}},
        "recommendation": {
            "anyOf": [
                {"type": "null"},
                {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["action"],
                    "properties": {
                        "action": {"type": "string"},
                        "exercise": {"type": ["string", "null"]},
                        "load": {"type": ["string", "null"]},
                        "sets": {"type": ["integer", "null"]},
                        "reps": {"type": ["integer", "null"]},
                        "target_rpe": {"type": ["string", "null"]},
                        "frequency": {"type": ["string", "null"]},
                        "duration": {"type": ["string", "null"]},
                        "load_basis": {"type": ["string", "null"]},
                        "progression": {"type": ["string", "null"]},
                        "reassessment": {"type": ["string", "null"]},
                    },
                },
            ],
        },
        "why": {"type": "string"},
        "reassessment": {"type": "string"},
        "confidence": {"type": "string"},
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
}


class CoachModelProvider(Protocol):
    provider_name: str
    model_name: str

    def is_configured(self) -> bool:
        ...

    def generate_response(self, messages: list[dict[str, str]]) -> ModelResponse:
        ...


class LocalModelProvider:
    """Use an Ollama-compatible or OpenAI-compatible local chat endpoint."""

    provider_name = "local"

    def __init__(
        self,
        *,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.configured_provider = provider or os.getenv("LIFTLAB_AI_PROVIDER", "")
        self.model_name = model or os.getenv("LIFTLAB_AI_MODEL", "")
        self.base_url = (base_url or os.getenv("LIFTLAB_AI_BASE_URL", "")).rstrip("/")
        self.timeout_seconds = timeout_seconds or float(os.getenv("LIFTLAB_AI_TIMEOUT", "30"))

    def is_configured(self) -> bool:
        return bool(
            self.configured_provider in {"local", "ollama", "openai-compatible"}
            and self.model_name
            and self.base_url
        )

    def generate_response(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        num_ctx: int | None = None,
    ) -> ModelResponse:
        if not self.is_configured():
            raise ModelProviderError("AI_COACH_UNAVAILABLE")
        is_ollama = self.configured_provider == "ollama"
        is_coach_request = any(
            "required_top_level_keys" in message.get("content", "")
            for message in messages
        )
        ollama_options = {
            "num_ctx": num_ctx or 4096,
            "num_predict": max_tokens or 512,
        }
        payload = json.dumps({
            "model": self.model_name,
            "messages": messages,
            "temperature": 0.2,
            "format": COACH_RESPONSE_SCHEMA if is_ollama and is_coach_request else "json",
            "stream": False,
            **({"think": False} if is_ollama else {}),
            **({"options": ollama_options} if is_ollama else {}),
            **({"response_format": {"type": "json_object"}} if not is_ollama else {}),
        }).encode("utf-8")
        request = Request(
            f"{self.base_url}{'/api/chat' if is_ollama else '/v1/chat/completions'}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (OSError, URLError, TimeoutError, ValueError) as error:
            raise ModelProviderError(f"AI model request failed: {error}") from error
        try:
            content = (
                body["message"]["content"]
                if is_ollama
                else body["choices"][0]["message"]["content"]
            )
        except (KeyError, IndexError, TypeError) as error:
            raise ModelProviderError("AI model returned an invalid response envelope.") from error
        if not isinstance(content, str) or not content.strip():
            raise ModelProviderError("AI model returned empty content.")
        return ModelResponse(content=content, provider=self.configured_provider, model=self.model_name)


def configured_provider() -> LocalModelProvider:
    return LocalModelProvider()
