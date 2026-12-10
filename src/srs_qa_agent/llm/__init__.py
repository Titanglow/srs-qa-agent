"""설정에 따라 LLM 클라이언트를 고른다."""

from __future__ import annotations

from ..config import LLMConfig
from .base import LLMClient, LLMError, LLMResponse, PromptTooLongError
from .mock import MockLLM
from .ollama import OllamaLLM

__all__ = [
    "LLMClient",
    "LLMError",
    "LLMResponse",
    "PromptTooLongError",
    "MockLLM",
    "OllamaLLM",
    "create_llm",
]


def create_llm(config: LLMConfig) -> LLMClient:
    if config.provider == "mock":
        return MockLLM()
    if config.provider == "ollama":
        return OllamaLLM(config)
    raise ValueError(f"지원하지 않는 provider: {config.provider}")
