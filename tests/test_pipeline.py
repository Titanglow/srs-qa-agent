from pathlib import Path

from openpyxl import load_workbook

from srs_qa_agent.config import AppConfig, LLMConfig
from srs_qa_agent.graph import run_pipeline
from srs_qa_agent.llm import MockLLM, rule_based_mock

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "data" / "samples" / "ko" / "library_loan_srs.md"

TC = {"title": "t", "steps": ["s"], "expected_result": "e", "test_type": "positive"}


def _cfg(**llm) -> AppConfig:
    return AppConfig(llm=LLMConfig(**llm))


def _doc(tmp_path, text="# SRS\n\nFR-01 login\n") -> Path:
    p = tmp_path / "srs.md"
    p.write_text(text, encoding="utf-8")
    return p


def test_mock_end_to_end_writes_excel(tmp_path):
    out = tmp_path / "out.xlsx"
    state = run_pipeline(_cfg(), rule_based_mock(), LIBRARY, out)
    assert state["status"] == "ok"
    assert len(state["requirements"]) == 14
    assert {tc.req_ids[0] for tc in state["test_cases"]} == {r.id for r in state["requirements"]}
    wb = load_workbook(out)
    assert wb.sheetnames == ["TestCases", "Requirements", "RunLog"]
    assert wb["TestCases"].max_row == 1 + len(state["test_cases"])


def test_extraction_failure_stops_without_fake_output(tmp_path):
    out = tmp_path / "out.xlsx"
    llm = MockLLM({"extract": TimeoutError("ollama down")})
    state = run_pipeline(_cfg(), llm, _doc(tmp_path), out)
    assert state["status"] == "failed"
    assert state["test_cases"] == []
    assert not out.exists()
    assert any(i.kind == "llm_error" and "ollama down" in i.message for i in state["issues"])
    assert [c.ok for c in state["llm_calls"]] == [False]
    assert state["elapsed_s"] > 0


def test_missing_input_fails_at_load(tmp_path):
    state = run_pipeline(_cfg(), rule_based_mock(), tmp_path / "nope.md")
    assert state["status"] == "failed"
    assert state["issues"][0].stage == "load"


def test_partial_generation_failure_is_reported(tmp_path):
    def generate(system, user):
        if "FR-02" in user:
            raise RuntimeError("boom")
        return {"test_cases": [TC]}

    llm = MockLLM({
        "extract": {"requirements": [
            {"id": "FR-01", "title": "a", "description": "a"},
            {"id": "FR-02", "title": "b", "description": "b"},
        ]},
    })
    llm.register("generate", generate)
    state = run_pipeline(_cfg(), llm, _doc(tmp_path), tmp_path / "o.xlsx")
    assert state["status"] == "partial"
    assert [tc.tc_id for tc in state["test_cases"]] == ["TC-FR-01-01"]
    assert any(i.target == "FR-02" and i.stage == "generate" for i in state["issues"])


def test_invalid_items_are_recorded_not_dropped_silently(tmp_path):
    llm = MockLLM({
        "extract": {"requirements": [
            {"id": "FR-01", "title": "ok", "description": "ok"},
            {"id": "FR-02", "title": "", "description": ""},  # 채울 근거도 없는 항목
        ]},
        "generate": {"test_cases": [TC, {"title": "no steps", "steps": [], "expected_result": "e"}]},
    })
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    kinds = [(i.stage, i.kind) for i in state["issues"]]
    assert ("extract", "schema_error") in kinds
    assert ("generate", "schema_error") in kinds
    assert len(state["test_cases"]) == 1


def test_ids_assigned_and_duplicates_removed(tmp_path):
    llm = MockLLM({
        "extract": {"requirements": [
            {"id": None, "title": "no id", "description": "d"},
            {"id": "REQ-1", "title": "explicit", "description": "d"},
            {"id": "REQ-01", "title": "dup", "description": "d"},
        ]},
        "generate": {"test_cases": [TC]},
    })
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    ids = [r.id for r in state["requirements"]]
    assert ids == ["REQ-02", "REQ-01"]
    assert any(i.kind == "duplicate" for i in state["issues"])


def test_untestable_requirement_is_skipped_and_logged(tmp_path):
    llm = MockLLM({
        "extract": {"requirements": [
            {"id": "NFR-01", "title": "fast", "description": "빠르게", "testable": False,
             "ambiguity": "수치 기준 없음"},
        ]},
        "generate": {"test_cases": [TC]},
    })
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    assert state["test_cases"] == []
    assert [c.task for c in state["llm_calls"]] == ["extract"]
    assert any(i.kind == "skipped" and "수치 기준 없음" in i.message for i in state["issues"])


def test_long_document_is_split_by_num_ctx(tmp_path):
    text = "\n\n".join(f"# S{i}\n" + "가" * 1500 for i in range(4))
    llm = MockLLM({"extract": {"requirements": []}})
    run_pipeline(_cfg(num_ctx=4096, reserve_output_tokens=1024), llm, _doc(tmp_path, text))
    assert len([c for c in llm.calls if c[0] == "extract"]) > 1


def test_null_optional_fields_are_accepted(tmp_path):
    """qwen2.5:7b가 ambiguity/source_section을 null로 보낸 실제 사례."""
    llm = MockLLM({
        "extract": {"requirements": [
            {"id": "FR-01", "title": "a", "description": "a", "testable": True,
             "ambiguity": None, "source_section": None, "priority": None},
        ]},
        "generate": {"test_cases": [{**TC, "preconditions": None, "priority": None}]},
    })
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    assert state["status"] == "ok"
    assert state["requirements"][0].ambiguity == ""
    assert state["test_cases"][0].preconditions == ""


def test_extract_schema_errors_make_run_partial(tmp_path):
    llm = MockLLM({
        "extract": {"requirements": [
            {"id": "FR-01", "title": "ok", "description": "ok"},
            {"id": "FR-02", "title": "", "description": ""},
        ]},
        "generate": {"test_cases": [TC]},
    })
    state = run_pipeline(_cfg(), llm, _doc(tmp_path))
    assert state["status"] == "partial"
    assert any(i.message.startswith("FR-02:") for i in state["issues"])
