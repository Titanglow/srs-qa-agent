"""validate -> generate 재생성 분기 테스트."""

from pathlib import Path

from srs_qa_agent.config import AppConfig, PipelineConfig
from srs_qa_agent.graph import run_pipeline
from srs_qa_agent.llm import MockLLM

REQ = {"requirements": [{"id": "FR-01", "title": "로그인", "description": "5회 실패 시 잠금"}]}
POS = {"title": "로그인 성공", "steps": ["올바른 비밀번호 입력"], "expected_result": "로그인된다", "test_type": "positive"}
NEG = {"title": "5회 실패 잠금", "steps": ["틀린 비밀번호 5회 입력"], "expected_result": "계정이 잠긴다", "test_type": "negative"}
ZH = {"title": "登录成功", "steps": ["输入密码"], "expected_result": "登录", "test_type": "positive"}


def _doc(tmp_path) -> Path:
    p = tmp_path / "srs.md"
    p.write_text("# 로그인\n\n#### FR-01 로그인\n- 설명: 5회 실패 시 잠금\n", encoding="utf-8")
    return p


def _cfg(rounds=2) -> AppConfig:
    return AppConfig(pipeline=PipelineConfig(max_regen_rounds=rounds))


def _sequence(*responses):
    """호출할 때마다 다음 응답을 돌려주는 핸들러. 마지막 응답은 반복."""
    calls = {"n": 0}

    def handler(system, user):
        i = min(calls["n"], len(responses) - 1)
        calls["n"] += 1
        r = responses[i]
        if isinstance(r, Exception):
            raise r
        return r

    return handler


def test_missing_negative_triggers_regeneration_with_feedback(tmp_path):
    llm = MockLLM({"extract": REQ, "generate": _sequence({"test_cases": [POS]}, {"test_cases": [NEG]})})
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))

    assert state["status"] == "ok"
    assert [tc.tc_id for tc in state["test_cases"]] == ["TC-FR-01-01", "TC-FR-01-02"]
    assert [r["coverage"] for r in state["validation_rounds"]] == [1.0, 1.0]
    assert state["validation_rounds"][0]["gaps"] == {"FR-01": "no_negative"}
    assert state["validation_rounds"][1]["gaps"] == {}
    regen_prompt = llm.calls[2][2]
    assert "negative" in regen_prompt and "로그인 성공" in regen_prompt  # 부족한 점 + 기존 TC 제목
    assert [c.round for c in state["llm_calls"]] == [0, 0, 1]


def test_chinese_output_is_regenerated_in_korean(tmp_path):
    llm = MockLLM({"extract": REQ, "generate": _sequence({"test_cases": [ZH]}, {"test_cases": [POS, NEG]})})
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    assert state["status"] == "ok"
    assert state["validation_rounds"][0]["coverage"] == 0.0
    assert state["validation_rounds"][-1]["coverage"] == 1.0
    assert any(i.kind == "language_error" for i in state["issues"])


def test_regeneration_stops_after_max_rounds_and_reports_partial(tmp_path):
    llm = MockLLM({"extract": REQ, "generate": RuntimeError("model down")})
    state = run_pipeline(_cfg(rounds=2), llm, _doc(tmp_path))
    gen_calls = [c for c in state["llm_calls"] if c.task == "generate"]
    assert len(gen_calls) == 3  # 첫 생성 + 재생성 2회
    assert state["status"] == "partial"
    assert state["test_cases"] == []
    assert any(i.kind == "coverage_gap" and i.target == "FR-01" for i in state["issues"])


def test_no_regeneration_when_disabled(tmp_path):
    llm = MockLLM({"extract": REQ, "generate": {"test_cases": [POS]}})
    state = run_pipeline(_cfg(rounds=0), llm, _doc(tmp_path))
    assert len([c for c in state["llm_calls"] if c.task == "generate"]) == 1
    assert state["status"] == "ok"  # TC는 있으므로 ok, 예외 케이스 부족은 경고로만 남김
    assert any(i.kind == "coverage_warning" for i in state["issues"])


def test_duplicates_removed_before_coverage(tmp_path):
    dup = {**POS, "title": "로그인 성공 (다른 제목)"}
    llm = MockLLM({"extract": REQ, "generate": {"test_cases": [POS, dup, NEG]}})
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    assert [tc.tc_id for tc in state["test_cases"]] == ["TC-FR-01-01", "TC-FR-01-03"]
    assert state["validation_rounds"][0]["duplicates_removed"] == 1
    assert any(i.kind == "duplicate" and i.target == "TC-FR-01-02" for i in state["issues"])


def test_regenerated_ids_continue_after_removed_ones(tmp_path):
    """중복으로 지워진 번호는 다시 쓰지 않는다 (같은 ID가 다른 TC를 가리키지 않도록)."""
    dup = {**POS, "title": "다른 제목"}
    llm = MockLLM({"extract": REQ, "generate": _sequence({"test_cases": [POS, dup]}, {"test_cases": [NEG]})})
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    assert [tc.tc_id for tc in state["test_cases"]] == ["TC-FR-01-01", "TC-FR-01-03"]
