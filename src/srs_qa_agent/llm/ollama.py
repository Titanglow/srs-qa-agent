"""Ollama 클라이언트: /api/chat 을 JSON 모드로 호출하고 재시도·타임아웃·num_ctx 를 관리한다."""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any

import httpx

from ..config import LLMConfig
from .base import LLMError, LLMResponse, check_prompt_budget, estimate_tokens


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
        # 생각 기능이 없는 모델에 think 를 보내면 400 이 나는 Ollama 버전이 있어, 그때는 빼고 보낸다.
        self._send_think = config.think is not None
        # 응답을 기다리는 동안 이 간격마다 깨어나 Ctrl+C 를 확인한다.
        self.poll_interval_s = 0.2

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        """요청은 작업 스레드에서 보내고, 호출한 스레드는 짧게 나눠 기다린다.

        Windows 에서는 소켓을 읽는 중인 메인 스레드에 Ctrl+C 가 전달되지 않아
        CPU 추론처럼 수십 분 걸리는 호출을 멈출 수 없었다. 짧은 join 사이사이에
        KeyboardInterrupt 가 올라오면 연결을 닫아 Ollama 쪽 생성도 중단시킨다.
        """
        box: dict[str, Any] = {}

        def worker() -> None:
            try:
                box["resp"] = self._client.post("/api/chat", json=payload)
            except BaseException as exc:  # 호출한 스레드에서 다시 올린다
                box["error"] = exc

        thread = threading.Thread(target=worker, name="ollama-request", daemon=True)
        thread.start()
        try:
            while thread.is_alive():
                thread.join(self.poll_interval_s)
        except KeyboardInterrupt:
            log.warning("중단 요청을 받아 Ollama 연결을 닫습니다")
            self.close()
            raise
        if "error" in box:
            raise box["error"]
        return box["resp"]

    def _payload(self, system: str, user: str, num_predict: int | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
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
                "num_predict": num_predict or self.config.reserve_output_tokens,
                "temperature": self.config.temperature,
            },
        }
        if self._send_think:
            payload["think"] = self.config.think
        return payload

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
        num_predict = cfg.reserve_output_tokens
        # 응답이 길이 제한에 걸려 잘리면 다음 시도에서 늘릴 수 있는 최대치 (프롬프트를 뺀 나머지 컨텍스트)
        prompt_tokens = estimate_tokens(system + user, cfg.chars_per_token)
        max_predict = max(cfg.num_ctx - prompt_tokens, num_predict)
        for attempt in range(1, total_attempts + 1):
            try:
                resp = self._post(self._payload(system, user, num_predict))
                if (resp.status_code == 400 and self._send_think
                        and "does not support thinking" in _error_detail(resp)):
                    log.info("[%s] %s 는 think 옵션을 지원하지 않아 빼고 다시 보냅니다", task, cfg.model)
                    self._send_think = False
                    resp = self._post(self._payload(system, user, num_predict))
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
                        if _done_reason(resp) == "length":
                            # 같은 한도로 다시 보내면 또 잘린다. 컨텍스트 안에서 한도를 두 배로 늘린다.
                            last_error = (f"응답이 길이 제한(num_predict={num_predict})에 걸려 JSON이 잘렸습니다 "
                                          f"({type(exc).__name__})")
                            if num_predict < max_predict:
                                num_predict = min(num_predict * 2, max_predict)
                                last_error += f". 다음 시도는 num_predict={num_predict}"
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


def _done_reason(resp: httpx.Response) -> str:
    try:
        return str(resp.json().get("done_reason", ""))
    except (ValueError, AttributeError):
        return ""
