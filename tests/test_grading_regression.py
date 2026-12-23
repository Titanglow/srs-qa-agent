"""채점 회귀 검사: Mock 모드로 샘플 전체를 끝까지 돌리고 채점 결과가 기준선과 같은지 본다.

Mock은 요구사항 문장을 옮기기만 하는 결정적 동작이라, 채점 규칙
(키워드 그룹, 심화 포인트, 근거 없는 숫자)이나 파이프라인을 고쳤을 때 숫자가
바뀌면 여기서 바로 드러난다. 의도한 변경이면 기준선을 고치고 README에 이유를 적는다.
"""

from pathlib import Path

import pytest
import yaml

from srs_qa_agent.config import AppConfig
from srs_qa_agent.grading import grade, load_truth
from srs_qa_agent.graph import run_pipeline
from srs_qa_agent.llm import create_llm

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "data" / "eval"

# 문서: (요구사항 수, 다룬 포인트, 전체 포인트, 다룬 심화 포인트, 전체 심화 포인트, 근거 없는 숫자 TC)
BASELINE = {
    "grocery_order_srs": (14, 32, 45, 0, 8, 0),
    "library_loan_srs": (14, 36, 41, 1, 6, 0),  # README "채점의 한계": Mock 88% / 심화 17%
    "library_loan_srs_en": (14, 32, 41, 0, 9, 0),
    "meeting_room_srs": (14, 32, 39, 0, 7, 0),
    "parking_fee_srs": (14, 1, 40, 0, 7, 0),
}


def _run(truth: Path, tmp_path: Path):
    doc = ROOT / yaml.safe_load(truth.read_text(encoding="utf-8"))["document"]
    cfg = AppConfig()  # 기본값 = Mock
    assert cfg.llm.provider == "mock"
    state = run_pipeline(cfg, create_llm(cfg.llm), doc, tmp_path / f"{truth.stem}.xlsx")
    report = grade(state["test_cases"], load_truth(truth), doc.read_text(encoding="utf-8"))
    return state, report


def test_every_eval_file_has_a_baseline():
    assert sorted(p.stem for p in EVAL_DIR.glob("*.yaml")) == sorted(BASELINE)


@pytest.mark.parametrize("name", sorted(BASELINE))
def test_mock_grading_matches_baseline(name, tmp_path):
    state, r = _run(EVAL_DIR / f"{name}.yaml", tmp_path)
    got = (len(state["requirements"]), r.points_covered, r.points_total,
           r.hard_covered, r.hard_total, r.tc_with_invented_number)
    _attach(name, state, r)
    assert state["status"] == "ok"
    assert (tmp_path / f"{name}.xlsx").exists()
    assert got == BASELINE[name], f"{name}: 기준선 {BASELINE[name]}, 실제 {got}"


def _attach(name, state, r):
    """Allure 보고서가 켜져 있으면 채점 결과를 첨부한다 (없으면 무시)."""
    try:
        import allure
    except ImportError:
        return
    lines = [
        f"문서: {name}",
        f"상태: {state['status']}, 요구사항 {len(state['requirements'])}개, TC {r.tc_total}개",
        f"테스트 포인트: {r.points_covered}/{r.points_total}",
        f"심화 포인트: {r.hard_covered}/{r.hard_total}",
        f"근거 없는 숫자가 있는 TC: {r.tc_with_invented_number}/{r.tc_total}",
        "",
        "놓친 포인트:",
        *[f"- {m}" for m in r.missed],
    ]
    allure.attach("\n".join(lines), name=f"{name} 채점 결과", attachment_type=allure.attachment_type.TEXT)
