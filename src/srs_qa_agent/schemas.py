"""요구사항·테스트케이스 데이터 구조와 엑셀 양식 정의."""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

REQ_ID_PATTERN = re.compile(r"^[A-Z]{2,5}-\d{2,4}$")  # 예: FR-01, NFR-003
TC_ID_PATTERN = re.compile(r"^TC-[A-Z]{2,5}-\d{2,4}-\d{2}$")  # 예: TC-FR-01-01
_LOOSE_REQ_ID = re.compile(r"^([A-Za-z]{2,5})\s*[-_ ]?\s*(\d{1,4})$")


def normalize_req_id(raw: str | None) -> str | None:
    """문서마다 다른 표기를 통일한다. "REQ-1" -> "REQ-01", "SRS -001" -> "SRS-001".

    형식을 알아볼 수 없으면 None.
    """
    if not raw:
        return None
    m = _LOOSE_REQ_ID.match(raw.strip())
    if not m:
        return None
    prefix, num = m.group(1).upper(), m.group(2)
    return f"{prefix}-{num.zfill(2)}"


def _drop_nulls(data):
    """LLM이 선택 항목을 null로 보내면 기본값을 쓰도록 키를 지운다 (필수 항목은 그대로 검증됨)."""
    if isinstance(data, dict):
        return {k: v for k, v in data.items() if v is not None}
    return data


# 문서가 "우선순위: 상"처럼 적으면 모델이 그 표기를 그대로 옮긴다 (qwen3.5:9b, 주차 정산 샘플).
_PRIORITY_ALIASES = {
    "high": "High", "상": "High", "높음": "High", "높다": "High", "h": "High",
    "medium": "Medium", "mid": "Medium", "중": "Medium", "보통": "Medium", "중간": "Medium", "m": "Medium",
    "low": "Low", "하": "Low", "낮음": "Low", "낮다": "Low", "l": "Low",
}
_TYPE_ALIASES = {
    "functional": "functional", "기능": "functional", "f": "functional",
    "non_functional": "non_functional", "nonfunctional": "non_functional", "non-functional": "non_functional",
    "비기능": "non_functional", "nfr": "non_functional",
}


def _alias(value, table: dict[str, str]):
    if isinstance(value, str):
        return table.get(value.strip().lower().replace(" ", ""), value)
    return value


class RequirementType(str, Enum):
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"


class Priority(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class TestType(str, Enum):
    POSITIVE = "positive"      # 정상 흐름
    NEGATIVE = "negative"      # 예외·오류 입력
    BOUNDARY = "boundary"      # 경계값
    NON_FUNCTIONAL = "non_functional"  # 성능·보안·사용성 등


def _normalize_fields(data):
    data = _drop_nulls(data)
    if isinstance(data, dict):
        data = dict(data)
        if "priority" in data:
            data["priority"] = _alias(data["priority"], _PRIORITY_ALIASES)
        if "type" in data:
            data["type"] = _alias(data["type"], _TYPE_ALIASES)
    return data


class Requirement(BaseModel):
    id: str = Field(description="요구사항 ID (예: FR-01)")
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    type: RequirementType = RequirementType.FUNCTIONAL
    priority: Priority = Priority.MEDIUM
    source_section: str = Field("", description="원문 위치 (예: 3.2.1)")
    testable: bool = Field(True, description="기준이 분명해서 테스트할 수 있는지")
    ambiguity: str = Field("", description="testable=False 일 때 모호한 이유")

    @model_validator(mode="before")
    @classmethod
    def _ignore_nulls(cls, data):
        return _normalize_fields(data)

    @field_validator("id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        v = v.strip().upper()
        if not REQ_ID_PATTERN.match(v):
            raise ValueError(f"요구사항 ID 형식이 올바르지 않습니다: {v!r}")
        return v


class TestCase(BaseModel):
    __test__ = False  # pytest가 테스트 클래스로 수집하지 않도록

    tc_id: str
    req_ids: list[str] = Field(min_length=1, description="이 TC가 검증하는 요구사항 ID들")
    title: str = Field(min_length=1)
    preconditions: str = ""
    steps: list[str] = Field(min_length=1)
    expected_result: str = Field(min_length=1)
    priority: Priority = Priority.MEDIUM
    test_type: TestType = TestType.POSITIVE

    @model_validator(mode="before")
    @classmethod
    def _ignore_nulls(cls, data):
        data = _drop_nulls(data)
        if isinstance(data, dict) and "priority" in data:
            data = {**data, "priority": _alias(data["priority"], _PRIORITY_ALIASES)}
        return data

    @field_validator("tc_id")
    @classmethod
    def _check_tc_id(cls, v: str) -> str:
        v = v.strip().upper()
        if not TC_ID_PATTERN.match(v):
            raise ValueError(f"TC ID 형식이 올바르지 않습니다: {v!r}")
        return v

    @field_validator("req_ids")
    @classmethod
    def _check_req_ids(cls, v: list[str]) -> list[str]:
        cleaned = [r.strip().upper() for r in v]
        bad = [r for r in cleaned if not REQ_ID_PATTERN.match(r)]
        if bad:
            raise ValueError(f"요구사항 ID 형식이 올바르지 않습니다: {bad}")
        return cleaned

    @field_validator("steps")
    @classmethod
    def _check_steps(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v if s.strip()]
        if not cleaned:
            raise ValueError("테스트 절차는 1개 이상이어야 합니다")
        return cleaned

    def to_excel_row(self) -> list[str]:
        values = {
            "tc_id": self.tc_id,
            "req_ids": ", ".join(self.req_ids),
            "title": self.title,
            "preconditions": self.preconditions,
            "steps": "\n".join(f"{i}. {s}" for i, s in enumerate(self.steps, 1)),
            "expected_result": self.expected_result,
            "priority": self.priority.value,
            "test_type": self.test_type.value,
        }
        return [values[key] for key, _ in TC_EXCEL_COLUMNS]


# 엑셀 시트 컬럼 순서: (필드 키, 헤더 표시명)
TC_EXCEL_COLUMNS: list[tuple[str, str]] = [
    ("tc_id", "TC ID"),
    ("req_ids", "요구사항 ID"),
    ("title", "테스트 제목"),
    ("preconditions", "사전조건"),
    ("steps", "테스트 절차"),
    ("expected_result", "기대결과"),
    ("priority", "우선순위"),
    ("test_type", "유형"),
]


def make_tc_id(req_id: str, seq: int) -> str:
    """요구사항 ID와 순번으로 TC ID를 만든다. make_tc_id("FR-01", 1) -> "TC-FR-01-01"."""
    if not 1 <= seq <= 99:
        raise ValueError("TC 순번은 1~99 범위여야 합니다")
    return f"TC-{req_id.strip().upper()}-{seq:02d}"


class RunIssue(BaseModel):
    """실행 중 생긴 실패·경고. 엑셀 RunLog 시트와 CLI 요약에 그대로 남긴다."""

    stage: str  # load | extract | generate | export
    target: str = ""  # 청크 번호, 요구사항 ID 등
    kind: str  # llm_error | schema_error | skipped | duplicate | io_error
    message: str


class LLMCallRecord(BaseModel):
    """모델 비교 실험(4단계)에 쓸 호출 단위 기록."""

    task: str
    target: str = ""
    ok: bool
    attempts: int = 0
    elapsed_s: float = 0.0
    round: int = 0  # 0 = 첫 생성, 1 이상 = 재생성 회차
