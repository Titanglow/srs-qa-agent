import json

import httpx
import pytest

from srs_qa_agent.config import LLMConfig
from srs_qa_agent.llm import LLMError, MockLLM, OllamaLLM, PromptTooLongError, create_llm


# ---------- Mock ----------

def test_mock_returns_registered_response():
    llm = MockLLM({"extract": {"requirements": []}})
    resp = llm.complete_json("extract", "sys", "user")
    assert resp.data == {"requirements": []}
    assert llm.calls == [("extract", "sys", "user")]


def test_mock_unregistered_task_fails_instead_of_faking():
    with pytest.raises(LLMError):
        MockLLM().complete_json("generate", "sys", "user")


def test_mock_can_simulate_failure():
    llm = MockLLM({"extract": TimeoutError("simulated")})
    with pytest.raises(LLMError, match="simulated"):
        llm.complete_json("extract", "s", "u")


def test_factory_selects_provider():
    assert isinstance(create_llm(LLMConfig(provider="mock")), MockLLM)
    assert isinstance(create_llm(LLMConfig(provider="ollama")), OllamaLLM)


# ---------- Ollama (HTTP는 MockTransport로 대체) ----------

def _ok(content: dict) -> httpx.Response:
    return httpx.Response(200, json={"message": {"role": "assistant", "content": json.dumps(content)}})


def _client(handler, **cfg) -> OllamaLLM:
    config = LLMConfig(provider="ollama", model="m", max_retries=2, **cfg)
    return OllamaLLM(config, transport=httpx.MockTransport(handler), sleep=lambda _: None)


def test_ollama_success_sends_num_ctx_and_json_format():
    seen = {}

    def handler(request: httpx.Request):
        seen.update(json.loads(request.content))
        return _ok({"ok": True})

    resp = _client(handler, num_ctx=4096).complete_json("t", "sys", "user")
    assert resp.data == {"ok": True}
    assert resp.attempts == 1
    assert seen["format"] == "json"
    assert seen["stream"] is False
    assert seen["options"]["num_ctx"] == 4096
    assert seen["options"]["num_predict"] == 2048  # reserve_output_tokens 기본값
    assert seen["think"] is False  # 생각 모델의 추론 단계 끄기 (기본값)


def test_ollama_think_none_is_not_sent():
    seen = {}

    def handler(request: httpx.Request):
        seen.update(json.loads(request.content))
        return _ok({"ok": True})

    _client(handler, think=None).complete_json("t", "sys", "user")
    assert "think" not in seen


def test_ollama_drops_think_for_model_without_thinking():
    bodies = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        bodies.append(body)
        if "think" in body:
            return httpx.Response(400, json={"error": '"m" does not support thinking'})
        return _ok({"ok": True})

    llm = _client(handler)
    assert llm.complete_json("t", "sys", "user").data == {"ok": True}
    assert llm.complete_json("t", "sys", "user").data == {"ok": True}
    # 처음 한 번만 400 을 받고, 그 뒤로는 think 없이 보낸다
    assert ["think" in b for b in bodies] == [True, False, False]


def test_ollama_retries_then_succeeds():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ReadTimeout("slow", request=request)
        return _ok({"ok": 1})

    resp = _client(handler).complete_json("t", "s", "u")
    assert resp.attempts == 3


def test_ollama_fails_after_all_retries():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(LLMError) as exc:
        _client(handler).complete_json("extract", "s", "u")
    assert exc.value.attempts == 3
    assert "ConnectError" in exc.value.last_error


def test_ollama_invalid_json_is_failure():
    def handler(request):
        return httpx.Response(200, json={"message": {"content": "this is not json"}})

    with pytest.raises(LLMError) as exc:
        _client(handler).complete_json("t", "s", "u")
    assert exc.value.attempts == 3


def test_ollama_server_error_is_retried_then_fails():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(500, text="internal error")

    with pytest.raises(LLMError) as exc:
        _client(handler).complete_json("t", "s", "u")
    assert calls["n"] == 3
    assert "HTTP 500" in exc.value.last_error


def test_ollama_model_not_found_is_not_retried_and_explains():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(404, json={"error": "model 'm' not found"})

    with pytest.raises(LLMError) as exc:
        _client(handler).complete_json("t", "s", "u")
    assert calls["n"] == 1
    assert exc.value.attempts == 1
    assert "model 'm' not found" in str(exc.value)
    assert "ollama list" in str(exc.value)


def test_prompt_too_long_rejected_before_call():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return _ok({})

    llm = _client(handler, num_ctx=1000, reserve_output_tokens=500, chars_per_token=2.0)
    with pytest.raises(PromptTooLongError):
        llm.complete_json("t", "", "가" * 1200)  # 추정 600 토큰 > 허용 500
    assert calls["n"] == 0


def test_ollama_ctrl_c_interrupts_waiting_call_and_closes_client():
    """응답 대기 중 Ctrl+C 가 들어오면 바로 중단되고 연결이 닫혀야 한다 (Windows 대응)."""
    import _thread
    import threading

    release = threading.Event()

    def handler(request):
        release.wait(5)  # 오래 걸리는 CPU 추론 흉내
        return httpx.Response(200, json={"message": {"content": "{}"}})

    llm = _client(handler)
    llm.poll_interval_s = 0.05
    timer = threading.Timer(0.2, _thread.interrupt_main)
    timer.start()
    try:
        with pytest.raises(KeyboardInterrupt):
            llm.complete_json("extract", "sys", "user")
        assert llm._client.is_closed
    finally:
        release.set()
        timer.cancel()


def test_cli_returns_130_on_ctrl_c(monkeypatch, capsys):
    from srs_qa_agent import __main__ as cli

    def boom(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "run_pipeline", boom)
    assert cli.main(["data/samples/ko/library_loan_srs.md", "-q"]) == 130
    assert "중단됨" in capsys.readouterr().out


def test_ollama_truncated_by_length_retries_with_larger_num_predict():
    sent = []

    def handler(request):
        predict = json.loads(request.content)["options"]["num_predict"]
        sent.append(predict)
        if predict < 4096:  # 한도가 작으면 JSON이 중간에 잘린다
            return httpx.Response(200, json={"message": {"content": '{"requirements": [{"id": "REQ-0'},
                                             "done_reason": "length"})
        return _ok({"requirements": []})

    resp = _client(handler, num_ctx=8192).complete_json("extract", "s", "u")
    assert sent == [2048, 4096]
    assert resp.attempts == 2


def test_ollama_length_error_message_says_truncated():
    def handler(request):
        return httpx.Response(200, json={"message": {"content": '{"a": "'}, "done_reason": "length"})

    with pytest.raises(LLMError) as exc:
        _client(handler, num_ctx=4096).complete_json("extract", "s", "u")
    assert "길이 제한" in exc.value.last_error
