"""생성된 TC의 품질 검증: 중복 탐지와 요구사항 커버리지.

LLM 없이 결정적으로 동작한다. 검증 결과는 재생성 분기 판단과 엑셀 RunLog, 모델 비교 지표에 쓴다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .schemas import Requirement, RequirementType, TestCase, TestType

_SPACE = re.compile(r"\s+")
_NUMBERING = re.compile(r"^\d+[.)]\s*")


def _normalize(text: str) -> str:
    return _SPACE.sub(" ", text).strip().lower()


def tc_fingerprint(tc: TestCase) -> str:
    """중복 비교에 쓰는 TC 본문. 제목은 표현만 다른 경우가 많아 절차·기대결과 위주로 본다."""
    steps = " ".join(_NUMBERING.sub("", s) for s in tc.steps)
    return _normalize(f"{tc.preconditions} | {steps} | {tc.expected_result}")


_KEY_TOKENS = re.compile(r"\d+(?:\.\d+)?|'[^']+'|\"[^\"]+\"|‘[^’]+’|“[^”]+”")


def key_tokens(tc: TestCase) -> list[str]:
    """숫자와 따옴표로 묶인 입력값. 경계값 TC는 이것만 다르고 문장은 거의 같다."""
    return sorted(_KEY_TOKENS.findall(tc_fingerprint(tc)))


def similarity(a: TestCase, b: TestCase) -> float:
    """절차·기대결과 문자열 유사도 (0~1). 숫자나 따옴표 값이 다르면 다른 테스트로 보고 0."""
    if key_tokens(a) != key_tokens(b):
        return 0.0
    return SequenceMatcher(None, tc_fingerprint(a), tc_fingerprint(b)).ratio()


@dataclass
class Duplicate:
    removed: TestCase
    kept: TestCase
    score: float


def find_duplicates(test_cases: list[TestCase], threshold: float) -> list[Duplicate]:
    """같은 요구사항 안에서 threshold 이상 비슷한 TC를 찾는다. 먼저 나온 TC를 남긴다."""
    dups: list[Duplicate] = []
    kept_by_req: dict[str, list[TestCase]] = {}
    for tc in test_cases:
        key = ",".join(tc.req_ids)
        match = None
        for prev in kept_by_req.get(key, []):
            score = similarity(tc, prev)
            if score >= threshold:
                match = Duplicate(removed=tc, kept=prev, score=score)
                break
        if match:
            dups.append(match)
        else:
            kept_by_req.setdefault(key, []).append(tc)
    return dups


@dataclass
class CoverageGap:
    req_id: str
    reason: str  # no_tc | no_negative
    message: str


@dataclass
class CoverageReport:
    testable: int
    covered: int
    gaps: list[CoverageGap] = field(default_factory=list)
    type_counts: dict[str, int] = field(default_factory=dict)

    @property
    def ratio(self) -> float:
        return self.covered / self.testable if self.testable else 1.0


def check_coverage(requirements: list[Requirement], test_cases: list[TestCase]) -> CoverageReport:
    by_req: dict[str, list[TestCase]] = {}
    for tc in test_cases:
        for rid in tc.req_ids:
            by_req.setdefault(rid, []).append(tc)

    testable = [r for r in requirements if r.testable]
    report = CoverageReport(testable=len(testable), covered=0)
    for t in TestType:
        report.type_counts[t.value] = sum(tc.test_type == t for tc in test_cases)

    for req in testable:
        tcs = by_req.get(req.id, [])
        if not tcs:
            report.gaps.append(CoverageGap(req.id, "no_tc", "테스트케이스가 없습니다"))
            continue
        report.covered += 1
        if req.type == RequirementType.FUNCTIONAL and not any(
            tc.test_type in (TestType.NEGATIVE, TestType.BOUNDARY) for tc in tcs
        ):
            report.gaps.append(CoverageGap(req.id, "no_negative",
                                           "오류·거부 상황(negative) 또는 경계값(boundary) TC가 없습니다"))
    return report
