"""LLM 클라이언트 공통 인터페이스.

원칙: LLM 호출이 실패하면 LLMError를 던진다. 호출부는 이것을 실패로 기록하고,
가짜 결과로 대체하지 않는다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Protocol


class LLMError(RuntimeError):
    """재시도 후에도 LLM 호출이 실패했을 때."""

    def __init__(self, message: str, *, attempts: int = 0, last_error: str = "") -> None:
        super().__init__(message)
        self.attempts = attempts
        self.last_error = last_error


class PromptTooLongError(LLMError):
    """프롬프트가 num_ctx 예산을 넘어서 호출 전에 거절했을 때."""


@dataclass
class LLMResponse:
    data: dict[str, Any]
    model: str
    attempts: int = 1
    elapsed_s: float = 0.0
    raw_text: str = field(default="", repr=False)


class LLMClient(Protocol):
    name: str

    def complete_json(self, task: str, system: str, user: str) -> LLMResponse:
        """JSON 객체를 반환하도록 요청한다. 실패 시 LLMError."""
        ...


def estimate_tokens(text: str, chars_per_token: float) -> int:
    return math.ceil(len(text) / chars_per_token)


def check_prompt_budget(
    system: str,
    user: str,
    *,
    num_ctx: int,
    reserve_output_tokens: int,
    chars_per_token: float,
) -> int:
    """추정 토큰 수를 돌려주고, 예산을 넘으면 PromptTooLongError."""
    tokens = estimate_tokens(system + user, chars_per_token)
    budget = num_ctx - reserve_output_tokens
    if tokens > budget:
        raise PromptTooLongError(
            f"프롬프트가 너무 깁니다: 추정 {tokens} 토큰 > 허용 {budget} 토큰 "
            f"(num_ctx={num_ctx}, 응답 예약={reserve_output_tokens}). "
            "문서를 나누거나 num_ctx를 늘리세요."
        )
    return tokens
