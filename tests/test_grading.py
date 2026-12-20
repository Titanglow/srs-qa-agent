"""정답 테스트 포인트 기반 자동 채점."""

from pathlib import Path

import pytest
import yaml

from srs_qa_agent.excel import export_workbook
from srs_qa_agent.grading import (
    Point,
    allowed_numbers,
    grade,
    load_truth,
    main,
    read_test_cases,
    requirement_texts,
)
from srs_qa_agent.schemas import TestCase

DOC = """# 도서관

### 3.1 기능 요구사항

#### FR-01 회원 로그인
- 설명: 비밀번호를 5회 연속 틀리면 계정은 30분 동안 잠긴다.
- 우선순위: High

#### FR-10 대출 정지 안내
- 설명: 정지 해제 예정일을 안내해야 한다. 대출 정지 기간은 연체 일수와 같다.
- 우선순위: Medium
"""


def _tc(tid, rid, title, steps=("확인",), expected="결과"):
    return TestCase(tc_id=tid, req_ids=[rid], title=title, steps=list(steps), expected_result=expected)


AMBIGUOUS = {"library_loan_srs": "NFR-01", "meeting_room_srs": "NFR-03", "library_loan_srs_en": "NFR-01",
             "parking_fee_srs": "REQ-013", "grocery_order_srs": "NFR-03"}


@pytest.mark.parametrize("name", sorted(AMBIGUOUS))
def test_truth_files_match_sample_requirements(name):
    truth = Path("data/eval") / f"{name}.yaml"
    doc = yaml.safe_load(truth.read_text(encoding="utf-8"))["document"]
    ids = set(requirement_texts(Path(doc).read_text(encoding="utf-8")))
    points = load_truth(truth)
    assert len(points) >= 30
    assert {p.req_id for p in points} <= ids
    # 모호한 요구사항은 TC를 만들지 않는 것이 정답이라 포인트가 없어야 한다
    assert AMBIGUOUS[name] not in {p.req_id for p in points}
    # 모호한 요구사항을 빼면 모든 요구사항에 포인트가 있어야 한다
    assert {p.req_id for p in points} == set(ids) - {AMBIGUOUS[name]}


def test_every_truth_file_is_tested():
    assert {p.stem for p in Path("data/eval").glob("*.yaml")} == set(AMBIGUOUS)


def test_point_matching_ignores_spaces_and_needs_all_groups_in_one_tc():
    points = [
        Point("FR-01", "lock-5", "5회 실패 시 잠금", [["5회"], ["잠"]]),
        Point("FR-01", "lock-30m", "30분", [["30분"]]),
    ]
    tcs = [
        _tc("TC-FR-01-01", "FR-01", "비밀번호 5 회 연속 실패", expected="계정이 잠긴다"),
        _tc("TC-FR-01-02", "FR-01", "로그인 성공"),
    ]
    report = grade(tcs, points, DOC)
    assert report.points_covered == 1
    assert report.point_recall == 0.5
    assert report.missed == ["FR-01 lock-30m (30분)"]

    # 키워드가 서로 다른 TC에 흩어져 있으면 다룬 것으로 보지 않는다
    split = [_tc("TC-FR-01-03", "FR-01", "5회 실패"), _tc("TC-FR-01-04", "FR-01", "잠금 확인")]
    assert grade(split, points[:1], DOC).points_covered == 0


def test_allowed_numbers_cover_boundaries_and_counters():
    allowed = allowed_numbers(requirement_texts(DOC)["FR-01"])
    assert {4.0, 5.0, 6.0, 29.0, 30.0, 31.0} <= allowed  # 원문 값과 ±1 경계값
    assert {2.0, 3.0} <= allowed  # 5회 → 1~5회차 순번
    assert {0.0, 1.0} <= allowed_numbers("")  # 0과 1은 항상 허용
    assert 8.0 not in allowed


def test_invented_numbers_are_flagged_but_test_data_and_step_numbers_are_not():
    tcs = [
        _tc("TC-FR-01-01", "FR-01", "5회 실패 후 30분 잠금", steps=["1. 틀린 비밀번호 입력", "2. 반복"]),
        _tc("TC-FR-01-02", "FR-01", "비밀번호 '12345678' 입력"),          # 따옴표 안 테스트 데이터
        _tc("TC-FR-10-01", "FR-10", "정지 해제 예정일 안내", expected="5일 후로 안내된다"),  # 원문에 숫자 없음
    ]
    report = grade(tcs, [], DOC)
    assert report.tc_with_invented_number == 1
    assert report.invented[0].startswith("TC-FR-10-01: 5")
    assert report.invented_rate == round(1 / 3, 3)


def test_read_test_cases_from_pipeline_excel(tmp_path):
    tcs = [_tc("TC-FR-01-01", "FR-01", "5회 실패", steps=["입력", "반복"], expected="잠긴다")]
    out = export_workbook(tmp_path / "library_loan_srs_m_regen.xlsx", requirements=[], test_cases=tcs,
                          issues=[], meta={})
    back = read_test_cases(out)
    assert back[0].tc_id == "TC-FR-01-01"
    assert back[0].steps == ["입력", "반복"]  # 엑셀의 "1. " 번호는 떼고 읽는다


def test_cli_expands_wildcards_and_finds_truth_by_file_name(tmp_path, capsys):
    tcs = [_tc("TC-FR-01-01", "FR-01", "로그인 성공", expected="로그인된다")]
    export_workbook(tmp_path / "library_loan_srs_gemma_regen.xlsx", requirements=[], test_cases=tcs,
                    issues=[], meta={})
    export_workbook(tmp_path / "unknown_doc.xlsx", requirements=[], test_cases=tcs, issues=[], meta={})
    assert main([str(tmp_path / "*.xlsx")]) == 0
    out = capsys.readouterr().out
    assert "library_loan_srs_gemma_regen.xlsx | 2% (1/41) | " in out
    assert "unknown_doc.xlsx | 정답 없음" in out


def test_english_sample_has_same_ids_and_values_as_korean():
    from srs_qa_agent.validation import _NUMBER
    ko = requirement_texts(Path("data/samples/ko/library_loan_srs.md").read_text(encoding="utf-8"))
    en = requirement_texts(Path("data/samples/en/library_loan_srs_en.md").read_text(encoding="utf-8"))
    assert list(ko) == list(en)
    for rid in ko:
        # 번역해도 숫자(경계값)는 같아야 한다. 시각 표기(오전 9시 / 9:00 AM)와 "1회" / "once"만 다르다.
        nums_ko = set(_NUMBER.findall(ko[rid])) - {"9", "00", "1"}
        nums_en = set(_NUMBER.findall(en[rid])) - {"9", "00", "1"}
        assert nums_ko == nums_en, rid


def test_english_counters_are_allowed():
    en = requirement_texts(Path("data/samples/en/library_loan_srs_en.md").read_text(encoding="utf-8"))
    assert {2.0, 3.0} <= allowed_numbers(en["FR-01"])  # "5 consecutive" → 2nd, 3rd attempt


def test_hard_points_are_the_ones_the_requirement_text_alone_cannot_match():
    points = [
        Point("FR-01", "lock-5", "5회 실패 시 잠금", [["5회"], ["잠"]]),   # 원문에 있음 → 기본
        Point("FR-01", "below-4", "4회까지는 잠기지 않음", [["4회"]]),     # 원문에 없음 → 심화
    ]
    # 요구사항 문장을 그대로 옮긴 TC (Mock 템플릿과 같은 방식)
    copy = [_tc("TC-FR-01-01", "FR-01", "로그인", expected="비밀번호를 5회 연속 틀리면 계정은 30분 동안 잠긴다.")]
    report = grade(copy, points, DOC)
    assert (report.point_recall, report.hard_total, report.hard_recall) == (0.5, 1, 0.0)
    assert report.missed == ["FR-01 below-4 (4회까지는 잠기지 않음) [심화]"]

    thought = copy + [_tc("TC-FR-01-02", "FR-01", "4회 실패 후 로그인 성공")]
    assert grade(thought, points, DOC).hard_recall == 1.0


@pytest.mark.parametrize("name", sorted(AMBIGUOUS))
def test_each_truth_file_has_hard_points(name):
    from srs_qa_agent.grading import is_hard
    truth = Path("data/eval") / f"{name}.yaml"
    doc = yaml.safe_load(truth.read_text(encoding="utf-8"))["document"]
    reqs = requirement_texts(Path(doc).read_text(encoding="utf-8"))
    assert sum(is_hard(p, reqs[p.req_id]) for p in load_truth(truth)) >= 5
