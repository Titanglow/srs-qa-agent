"""Ollama 클라이언트: /api/chat 을 JSON 모드로 호출하고 재시도·타임아웃·num_ctx 를 관리한다."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from ..config import LLMConfig
from .base import LLMError, LLMResponse, check_prompt_budget


log = logging.getLogger(__name__)

# 요청 자체가 잘못된 경우(모델 없음, 잘못된 요청 등)는 다시 보내도 같은 결과라 재시도하지 않는다.
NON_RETRYABLE_STATUS = {400, 401, 403, 404, 405, 413, 422}


def _error_detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        if isinstance(body, dict) and body.get("error"):
            return str(body["error"])
    except ValueError:
        pass
    return resp.text[:200] or resp.reason_phrase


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
                # 응답 길이 상한. JSON 모드에서 모델이 끝없이 공백을 출력하는 경우를 막는다.
                "num_predict": self.config.reserve_output_tokens,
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
            except httpx.ConnectError as exc:
                last_error = f"ConnectError: {exc} (Ollama가 {cfg.base_url} 에서 실행 중인지 확인하세요)"
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            else:
                if resp.status_code >= 400:
                    detail = _error_detail(resp)
                    last_error = f"HTTP {resp.status_code}: {detail}"
                    if resp.status_code == 404:
                        last_error += f" (설치된 모델 이름을 'ollama list'로 확인하거나 'ollama pull {cfg.model}' 실행)"
                    if resp.status_code in NON_RETRYABLE_STATUS:
                        raise LLMError(
                            f"[{task}] Ollama 호출 실패 (재시도 불가, 모델 {cfg.model}): {last_error}",
                            attempts=attempt,
                            last_error=last_error,
                        )
                else:
                    try:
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
                    except (KeyError, TypeError, ValueError) as exc:  # JSONDecodeError ⊂ ValueError
                        last_error = f"잘못된 응답 형식 ({type(exc).__name__}: {exc})"
            if attempt < total_attempts:
                wait = min(2 ** (attempt - 1), 8)
                log.warning("[%s] 시도 %d/%d 실패, %d초 후 재시도: %s",
                            task, attempt, total_attempts, wait, last_error)
                self._sleep(wait)

        raise LLMError(
            f"[{task}] Ollama 호출 실패 ({total_attempts}회 시도, 모델 {cfg.model}): {last_error}",
            attempts=total_attempts,
            last_error=last_error,
        )

    def close(self) -> None:
        self._client.close()
