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


# 요구사항은 "5회 실패 시 잠금"뿐인데 "10분 후 해제"를 지어낸 TC
INVENTED = {"title": "잠금 10분 후 자동 해제", "steps": ["틀린 비밀번호 5회 입력", "10분 대기"],
            "expected_result": "다시 로그인할 수 있다", "test_type": "negative"}


REPLACED = {"title": "4회 실패 후 성공", "steps": ["틀린 비밀번호 4회 입력", "올바른 비밀번호 입력"],
            "expected_result": "로그인된다", "test_type": "boundary"}


def test_invented_number_is_removed_and_regenerated_with_feedback(tmp_path):
    llm = MockLLM({"extract": REQ, "generate": _sequence({"test_cases": [POS, NEG, INVENTED]},
                                                         {"test_cases": [REPLACED]})})
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))

    assert state["status"] == "ok"
    titles = [tc.title for tc in state["test_cases"]]
    assert "잠금 10분 후 자동 해제" not in titles and "4회 실패 후 성공" in titles
    assert [r["invented_numbers"] for r in state["validation_rounds"]] == [1, 0]
    regen_prompt = llm.calls[2][2]
    assert "요구사항에 없는 숫자" in regen_prompt and "잠금 10분 후 자동 해제: 10" in regen_prompt
    assert "로그인 성공" in regen_prompt  # 남은 TC 제목은 겹치지 않게 알려 준다
    assert any(i.kind == "invented_number" and i.target == "TC-FR-01-03" for i in state["issues"])


def test_invented_number_left_after_last_round_is_kept_with_warning(tmp_path):
    llm = MockLLM({"extract": REQ, "generate": {"test_cases": [POS, NEG, INVENTED]}})
    state = run_pipeline(_cfg(rounds=0), llm, _doc(tmp_path))

    assert state["status"] == "ok"  # 지우지 않고 사람이 판단하게 남긴다
    assert len(state["test_cases"]) == 3
    warn = [i for i in state["issues"] if i.kind == "invented_number_warning"]
    assert [i.target for i in warn] == ["TC-FR-01-03"] and "10" in warn[0].message


def test_invented_number_check_can_be_disabled(tmp_path):
    cfg = AppConfig(pipeline=PipelineConfig(max_regen_rounds=2, check_invented_numbers=False))
    llm = MockLLM({"extract": REQ, "generate": {"test_cases": [POS, NEG, INVENTED]}})
    state = run_pipeline(cfg, llm, _doc(tmp_path))
    assert len(llm.calls) == 2  # 재생성 없음
    assert not any(i.kind.startswith("invented") for i in state["issues"])


def test_rule_based_mock_output_has_no_invented_numbers(tmp_path):
    """Mock 템플릿의 요구사항 ID(NFR-12 등) 숫자를 지어낸 숫자로 오인하지 않는다."""
    from srs_qa_agent.llm.mock_rules import rule_based_mock
    state = run_pipeline(_cfg(), rule_based_mock(), Path("data/samples/ko/library_loan_srs.md"))
    assert state["validation_rounds"][0]["invented_numbers"] == 0


def test_missing_title_is_filled_from_document_heading_and_logged(tmp_path):
    doc = tmp_path / "parking.md"
    doc.write_text("# 주차\n\n### REQ-001 입차 인식\n시스템은 번호판을 인식해야 한다.\n\n"
                   "### REQ-002 무료 주차 시간\n시스템은 30분 이하 주차에 요금을 받지 않아야 한다.\n", encoding="utf-8")
    extract = {"requirements": [
        {"id": "REQ-001", "title": "입차 인식", "description": "번호판 인식"},
        {"id": "REQ-002", "description": "30분 이하 무료", "priority": "High"},   # qwen3.5처럼 title 누락
    ]}
    pos = {"title": "정상", "steps": ["수행"], "expected_result": "성공", "test_type": "positive"}
    neg = {"title": "거부", "steps": ["잘못 수행"], "expected_result": "거부", "test_type": "negative"}
    llm = MockLLM({"extract": extract, "generate": {"test_cases": [pos, neg]}})
    state = run_pipeline(_cfg(), llm, doc)

    assert [r.title for r in state["requirements"]] == ["입차 인식", "무료 주차 시간"]
    assert state["status"] == "ok"
    fixed = [i for i in state["issues"] if i.kind == "schema_repaired"]
    assert [i.target for i in fixed] == ["REQ-002"] and "문서 제목 줄" in fixed[0].message


_TWO_REQ_DOC = ("# 주차\n\n### REQ-001 입차 인식\n시스템은 번호판을 인식해야 한다.\n\n"
                "### REQ-014 차량 번호 보호\n출차 후 90일이 지나면 차량 번호를 파기한다.\n")
_POS_NEG = {"test_cases": [
    {"title": "정상", "steps": ["수행"], "expected_result": "성공", "test_type": "positive"},
    {"title": "거부", "steps": ["잘못 수행"], "expected_result": "거부", "test_type": "negative"},
]}


def test_requirement_missing_from_extraction_is_recovered_from_its_block(tmp_path):
    doc = tmp_path / "parking.md"
    doc.write_text(_TWO_REQ_DOC, encoding="utf-8")
    first = {"requirements": [{"id": "REQ-001", "title": "입차 인식", "description": "번호판 인식"}]}
    again = {"requirements": [{"id": "REQ-014", "title": "차량 번호 보호", "description": "90일 후 파기"}]}
    llm = MockLLM({"extract": _sequence(first, again), "generate": _POS_NEG})
    state = run_pipeline(_cfg(), llm, doc)

    assert [r.id for r in state["requirements"]] == ["REQ-001", "REQ-014"]
    assert state["status"] == "ok"
    retry_prompt = llm.calls[1][2]
    assert "REQ-014" in retry_prompt and "REQ-001" not in retry_prompt  # 빠진 블록만 다시 보낸다
    assert any(i.kind == "extract_recovered" and i.target == "REQ-014" for i in state["issues"])


def test_requirement_still_missing_after_retry_makes_run_partial(tmp_path):
    doc = tmp_path / "parking.md"
    doc.write_text(_TWO_REQ_DOC, encoding="utf-8")
    only_first = {"requirements": [{"id": "REQ-001", "title": "입차 인식", "description": "번호판 인식"}]}
    llm = MockLLM({"extract": only_first, "generate": _POS_NEG})
    state = run_pipeline(_cfg(), llm, doc)

    assert state["status"] == "partial"
    assert any(i.kind == "extract_missing" and i.target == "REQ-014" for i in state["issues"])


def test_missing_requirement_recovery_can_be_disabled(tmp_path):
    doc = tmp_path / "parking.md"
    doc.write_text(_TWO_REQ_DOC, encoding="utf-8")
    only_first = {"requirements": [{"id": "REQ-001", "title": "입차 인식", "description": "번호판 인식"}]}
    cfg = AppConfig(pipeline=PipelineConfig(recover_missing_requirements=False))
    llm = MockLLM({"extract": only_first, "generate": _POS_NEG})
    state = run_pipeline(cfg, llm, doc)
    assert [c[0] for c in llm.calls].count("extract") == 1
    assert state["status"] == "ok"
