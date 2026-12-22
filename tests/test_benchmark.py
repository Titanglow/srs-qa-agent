"""모델 비교 스크립트: 지표 계산과 이어서 실행하기."""

import json

from srs_qa_agent.benchmark import (
    example_leaks,
    expected_req_ids,
    main,
    regen_fix_rate,
    run_benchmark,
    summarize_run,
    to_markdown,
)
from srs_qa_agent.config import AppConfig
from srs_qa_agent.llm import MockLLM
from srs_qa_agent.schemas import LLMCallRecord, Requirement, TestCase

DOC = "# 도서관\n\n#### FR-01 로그인\n- 설명: 5회 실패 시 잠금\n\n#### NFR-1 성능\n- 설명: 빠르게\n"


def _req(rid, **kw):
    return Requirement(id=rid, title="t", description="d", **kw)


def _tc(tid, rid, title="로그인 성공", test_type="positive"):
    return TestCase(tc_id=tid, req_ids=[rid], title=title, steps=["s"], expected_result="e",
                    test_type=test_type)


def test_expected_ids_come_from_headings_and_are_normalized():
    assert expected_req_ids(DOC) == ["FR-01", "NFR-01"]
    assert expected_req_ids("# THEMAS\n\nThe system shall ...") == []


def test_recall_reports_missing_requirements_even_when_status_ok():
    state = {
        "status": "ok",
        "requirements": [_req("FR-01")],
        "test_cases": [_tc("TC-FR-01-01", "FR-01")],
        "validation_rounds": [{"round": 0, "tc_count": 1, "duplicates_removed": 3, "coverage": 1.0,
                               "gaps": {}, "type_counts": {"positive": 1}}],
        "llm_calls": [LLMCallRecord(task="generate", ok=True, attempts=2)],
        "issues": [],
        "elapsed_s": 12.34,
    }
    row = summarize_run(state, ["FR-01", "NFR-01"], DOC)
    assert row["extract_recall"] == 0.5
    assert row["missing_ids"] == ["NFR-01"]
    assert row["duplicate_rate"] == 0.75  # 4개 생성 중 3개 제거
    assert row["retries"] == 1


def test_example_phrase_counts_only_when_not_in_source():
    state = {
        "requirements": [_req("FR-01", ambiguity="응답 시간 기준(초)이 없음")],
        "test_cases": [_tc("TC-FR-01-01", "FR-01", title="비밀번호 길이 제한")],
    }
    assert example_leaks(state, DOC) == {"응답 시간 기준(초)": 1, "비밀번호 길이": 1}
    # 원문에 실제로 있는 문구는 베낀 것으로 세지 않는다
    assert example_leaks(state, DOC + "비밀번호 길이는 8자 이상") == {"응답 시간 기준(초)": 1}


def test_regen_fix_rate():
    rounds = [
        {"gaps": {"FR-01": "no_negative", "FR-02": "no_negative"}},
        {"gaps": {"FR-02": "no_negative"}},
        {"gaps": {"FR-02": "no_negative"}},
    ]
    assert regen_fix_rate(rounds) == round(1 / 3, 3)
    assert regen_fix_rate(rounds[:1]) is None


def test_benchmark_runs_combinations_and_resumes(tmp_path):
    doc = tmp_path / "srs.md"
    doc.write_text(DOC, encoding="utf-8")
    calls = {"n": 0}

    def factory(llm_config):
        calls["n"] += 1
        return MockLLM({
            "extract": {"requirements": [{"id": "FR-01", "title": "로그인", "description": "5회 실패 시 잠금"}]},
            "generate": {"test_cases": [
                {"title": "로그인 성공", "steps": ["로그인"], "expected_result": "로그인된다", "test_type": "positive"},
                {"title": "5회 실패", "steps": ["5회 틀림"], "expected_result": "잠긴다", "test_type": "negative"},
            ]},
        })

    out = tmp_path / "bench"
    rows = run_benchmark(AppConfig(), ["m1", "m2"], [str(doc)], out,
                         regen_options=(True, False), llm_factory=factory)
    assert len(rows) == 4 and calls["n"] == 4
    assert all(r["extract_recall"] == 0.5 and r["missing_ids"] == ["NFR-01"] for r in rows)
    assert (out / "results.md").read_text(encoding="utf-8").count("| m1 (mock) |") == 2

    # 같은 명령을 다시 실행하면 끝난 조합은 건너뛴다
    rows = run_benchmark(AppConfig(), ["m1", "m2", "m3"], [str(doc)], out,
                         regen_options=(True,), llm_factory=factory)
    assert calls["n"] == 5
    lines = (out / "results.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 5 and json.loads(lines[-1])["key"].startswith("m3|")


def test_markdown_table_shape():
    row = {"model": "m", "doc": "a/b.md", "regen": True, "machine": "", "status": "ok", "elapsed_s": 1.0,
           "extract_recall": None, "missing_ids": [], "test_cases": 1, "duplicate_rate": 0.0,
           "gaps_first": None, "gaps_final": None, "regen_fix_rate": None, "example_leaks": {},
           "retries": 0, "schema_errors": 0, "language_errors": 0}
    header, sep, line = to_markdown([row]).splitlines()
    assert header.count("|") == sep.count("|") == line.count("|")


def test_cli_with_mock(tmp_path, capsys):
    assert main(["--models", "mock", "--docs", "data/samples/ko/library_loan_srs.md",
                 "-o", str(tmp_path)]) == 0
    assert "| mock | library_loan_srs | on |" in capsys.readouterr().out


def test_failed_runs_keep_error_and_are_retried(tmp_path):
    doc = tmp_path / "srs.md"
    doc.write_text(DOC, encoding="utf-8")
    from srs_qa_agent.llm import LLMError

    def broken(llm_config):
        return MockLLM({"extract": LLMError("HTTP 404: model 'x' not found", attempts=1, last_error="404")})

    out = tmp_path / "bench"
    rows = run_benchmark(AppConfig(), ["x"], [str(doc)], out, llm_factory=broken)
    assert rows[0]["status"] == "failed"
    assert "404" in rows[0]["errors"][0]
    assert "실패 원인" in (out / "results.md").read_text(encoding="utf-8")

    def fixed(llm_config):
        return MockLLM({
            "extract": {"requirements": [{"id": "FR-01", "title": "로그인", "description": "잠금"}]},
            "generate": {"test_cases": [
                {"title": "a", "steps": ["s"], "expected_result": "e", "test_type": "positive"},
                {"title": "b", "steps": ["t"], "expected_result": "f", "test_type": "negative"},
            ]},
        })

    # 실패한 조합은 다시 실행하고, 표에는 새 결과 하나만 남는다
    rows = run_benchmark(AppConfig(), ["x"], [str(doc)], out, llm_factory=fixed)
    assert len(rows) == 1 and rows[0]["status"] != "failed"


def test_retry_partial_reruns_partial_combos(tmp_path):
    import json as _json
    from srs_qa_agent.benchmark import run_benchmark
    from srs_qa_agent.config import AppConfig
    from srs_qa_agent.llm.mock_rules import rule_based_mock
    doc = "data/samples/ko/library_loan_srs.md"
    out = tmp_path / "b"
    calls = []

    def factory(cfg):
        calls.append(cfg.model)
        return rule_based_mock()

    run_benchmark(AppConfig(), ["m1"], [doc], out, llm_factory=factory)
    path = out / "results.jsonl"
    row = _json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
    path.write_text(_json.dumps({**row, "status": "partial"}) + "\n", encoding="utf-8")

    run_benchmark(AppConfig(), ["m1"], [doc], out, llm_factory=factory)
    assert calls == ["m1"]  # 기본값: partial은 건너뜀
    run_benchmark(AppConfig(), ["m1"], [doc], out, llm_factory=factory, retry_partial=True)
    assert calls == ["m1", "m1"]


def test_repeat_runs_reuse_first_run_and_summarize_spread(tmp_path):
    from srs_qa_agent.benchmark import repeat_summary, run_benchmark, run_key
    from srs_qa_agent.config import AppConfig
    from srs_qa_agent.llm.mock_rules import rule_based_mock
    doc = "data/samples/ko/library_loan_srs.md"
    out = tmp_path / "b"
    calls = []

    def factory(cfg):
        calls.append(cfg.model)
        return rule_based_mock()

    run_benchmark(AppConfig(), ["m1"], [doc], out, llm_factory=factory)  # 반복 기능 이전처럼 1회
    rows = run_benchmark(AppConfig(), ["m1"], [doc], out, llm_factory=factory, repeat=3)
    assert len(calls) == 3  # 1회차는 이미 있어서 2·3회차만 새로 돈다
    assert sorted(r["key"] for r in rows) == sorted(run_key("m1", doc, True, n) for n in (1, 2, 3))
    assert (out / "library_loan_srs_m1_regen_r3.xlsx").exists()

    md = repeat_summary(rows)
    assert "| m1 | library_loan_srs | on | 3 | 0 |" in md
    assert "반복 측정 요약" in (out / "results.md").read_text(encoding="utf-8")


def test_repeat_summary_shows_mean_and_range_and_counts_failures():
    from srs_qa_agent.benchmark import repeat_summary
    base = {"model": "m", "doc": "d.md", "regen": True, "elapsed_s": 10.0, "extract_recall": 1.0,
            "hard_point_recall": None, "invented_rate": 0.0}
    rows = [{**base, "status": "ok", "point_recall": 0.9}, {**base, "status": "ok", "point_recall": 1.0},
            {**base, "status": "failed", "point_recall": None}]
    md = repeat_summary(rows)
    assert "| m | d | on | 3 | 1 | 95% (90%~100%) |" in md
