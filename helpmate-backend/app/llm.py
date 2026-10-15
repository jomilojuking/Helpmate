"""Optional LLM layer. The system works without it (agents fall back to
quoting the knowledge base), so the backend can be developed and tested
offline with no API key."""
from __future__ import annotations

import logging
from typing import Optional, Protocol

from .config import Settings

log = logging.getLogger("helpmate.llm")


class LLMClient(Protocol):
    def generate(self, system: str, prompt: str) -> Optional[str]: ...


class AnthropicLLM:
    def __init__(self, api_key: str, model: str, max_tokens: int):
        import anthropic  # imported lazily so tests don't require it

        # The chat page gives up after 60 seconds, so fail well before that
        # and fall back to the quoted passages instead of leaving it hanging.
        self._client = anthropic.Anthropic(api_key=api_key, timeout=25.0, max_retries=1)
        self._model = model
        self._max_tokens = max_tokens

    def generate(self, system: str, prompt: str) -> Optional[str]:
        try:
            msg = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
            parts = [b.text for b in msg.content if getattr(b, "type", "") == "text"]
            return "".join(parts).strip() or None
        except Exception:  # network, auth, rate limit: degrade gracefully
            log.exception("LLM call failed; falling back to knowledge-base answer")
            return None


def build_llm(settings: Settings) -> Optional[LLMClient]:
    if not settings.anthropic_api_key:
        return None
    try:
        return AnthropicLLM(settings.anthropic_api_key, settings.model, settings.max_tokens)
    except ImportError:
        log.warning("anthropic package not installed; running without an LLM")
        return None
