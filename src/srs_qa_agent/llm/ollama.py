"""Ollama 클라이언트: /api/chat 을 JSON 모드로 호출하고 재시도·타임아웃·num_ctx 를 관리한다."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from ..config import LLMConfig
from .base import LLMError, LLMResponse, check_prompt_budget


class OllamaLLM:
    name = "ollama"

    def __init__(
        self,
        config: LLMConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Any = time.sleep,
    ) -> None:
        self.config = config
        self._client = httpx.Client(
            base_url=config.base_url,
            timeout=config.timeout_s,
            transport=transport,
        )
        self._sleep = sleep

    def _payload(self, system: str, user: str) -> dict[str, Any]:
        return {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": "json",
            "stream": False,
            "options": {
                "num_ctx": self.config.num_ctx,
                "temperature": self.config.temperature,
            },
        }

    def complete_json(self, task: str, system: str, user: str) -> LLMResponse:
        cfg = self.config
        check_prompt_budget(
            system,
            user,
            num_ctx=cfg.num_ctx,
            reserve_output_tokens=cfg.reserve_output_tokens,
            chars_per_token=cfg.chars_per_token,
        )

        total_attempts = cfg.max_retries + 1
        last_error = ""
        started = time.perf_counter()
        for attempt in range(1, total_attempts + 1):
            try:
                resp = self._client.post("/api/chat", json=self._payload(system, user))
                resp.raise_for_status()
                text = resp.json()["message"]["content"]
                data = json.loads(text)
                if not isinstance(data, dict):
                    raise ValueError("응답 JSON이 객체가 아닙니다")
                return LLMResponse(
                    data=data,
                    model=cfg.model,
                    attempts=attempt,
                    elapsed_s=time.perf_counter() - started,
                    raw_text=text,
                )
            except (httpx.HTTPError, KeyError, ValueError) as exc:  # JSONDecodeError ⊂ ValueError
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < total_attempts:
                    self._sleep(min(2 ** (attempt - 1), 8))

        raise LLMError(
            f"[{task}] Ollama 호출 실패 ({total_attempts}회 시도, 모델 {cfg.model}): {last_error}",
            attempts=total_attempts,
            last_error=last_error,
        )

    def close(self) -> None:
        self._client.close()
