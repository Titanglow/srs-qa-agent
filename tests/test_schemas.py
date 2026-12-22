import pytest
from pydantic import ValidationError

from srs_qa_agent.schemas import (
    TC_EXCEL_COLUMNS,
    Requirement,
    TestCase,
    make_tc_id,
)


def test_requirement_id_normalized():
    req = Requirement(id=" fr-01 ", title="로그인", description="회원은 로그인할 수 있어야 한다")
    assert req.id == "FR-01"


@pytest.mark.parametrize("bad_id", ["F-1", "FR01", "요구-01", ""])
def test_requirement_id_invalid(bad_id):
    with pytest.raises(ValidationError):
        Requirement(id=bad_id, title="t", description="d")


def _tc(**overrides):
    data = dict(
        tc_id="TC-FR-05-01",
        req_ids=["FR-05"],
        title="연장 성공",
        steps=["로그인", "연장 선택"],
        expected_result="반납 예정일이 7일 늘어난다",
    )
    data.update(overrides)
    return TestCase(**data)


def test_testcase_requires_steps():
    with pytest.raises(ValidationError):
        _tc(steps=["", "  "])


def test_testcase_requires_req_ids():
    with pytest.raises(ValidationError):
        _tc(req_ids=[])


def test_excel_row_matches_columns():
    row = _tc().to_excel_row()
    assert len(row) == len(TC_EXCEL_COLUMNS)
    assert row[0] == "TC-FR-05-01"
    assert row[4] == "1. 로그인\n2. 연장 선택"


def test_make_tc_id():
    assert make_tc_id("nfr-02", 3) == "TC-NFR-02-03"
    with pytest.raises(ValueError):
        make_tc_id("FR-01", 100)


def test_korean_priority_and_type_labels_are_normalized():
    from srs_qa_agent.schemas import Priority, Requirement, RequirementType
    r = Requirement(id="REQ-002", title="무료 주차", description="30분 이하 무료", priority="상", type="비기능")
    assert r.priority == Priority.HIGH and r.type == RequirementType.NON_FUNCTIONAL
    assert Requirement(id="REQ-003", title="t", description="d", priority="중").priority == Priority.MEDIUM
    assert Requirement(id="REQ-004", title="t", description="d", priority="낮음").priority == Priority.LOW
    assert Requirement(id="REQ-005", title="t", description="d", type="Non-Functional").type == RequirementType.NON_FUNCTIONAL
