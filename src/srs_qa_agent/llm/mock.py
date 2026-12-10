"""Mock LLM: GPU 없이 파이프라인을 돌려 보기 위한 결정적(deterministic) 클라이언트.

task 이름별로 응답을 등록한다. 등록되지 않은 task는 LLMError로 실패시킨다
(그럴듯한 가짜 결과를 지어내지 않는다).
"""

from __future__ import annotations

from typing import Any, Callable, Union

from .base import LLMError, LLMResponse

Handler = Union[dict[str, Any], Callable[[str, str], dict[str, Any]], Exception]


class MockLLM:
    name = "mock"

    def __init__(self, handlers: dict[str, Handler] | None = None) -> None:
        self.handlers: dict[str, Handler] = dict(handlers or {})
        self.calls: list[tuple[str, str, str]] = []

    def register(self, task: str, handler: Handler) -> None:
        self.handlers[task] = handler

    def complete_json(self, task: str, system: str, user: str) -> LLMResponse:
        self.calls.append((task, system, user))
        if task not in self.handlers:
            raise LLMError(f"Mock LLM에 '{task}' 작업 응답이 등록되어 있지 않습니다", attempts=1)

        handler = self.handlers[task]
        if isinstance(handler, Exception):
            raise LLMError(f"Mock LLM 실패: {handler}", attempts=1, last_error=str(handler))
        try:
            data = handler(system, user) if callable(handler) else handler
        except Exception as exc:  # 실제 클라이언트처럼 모든 실패를 LLMError로 통일
            raise LLMError(f"Mock LLM 실패: {exc}", attempts=1, last_error=str(exc)) from exc
        if not isinstance(data, dict):
            raise LLMError("Mock LLM 응답이 JSON 객체가 아닙니다", attempts=1)
        return LLMResponse(data=data, model="mock", attempts=1)
