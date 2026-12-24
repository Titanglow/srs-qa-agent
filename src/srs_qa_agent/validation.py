"""생성된 TC의 품질 검증: 중복 탐지, 요구사항 커버리지, 근거 없는 숫자.

LLM 없이 결정적으로 동작한다. 검증 결과는 재생성 분기 판단과 엑셀 RunLog, 모델 비교 지표에 쓴다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .schemas import Requirement, RequirementType, TestCase, TestType, normalize_req_id

_SPACE = re.compile(r"\s+")
_NUMBERING = re.compile(r"^\d+[.)]\s*")


def _body(tc: TestCase) -> str:
    steps = " ".join(_NUMBERING.sub("", s) for s in tc.steps)
    return _SPACE.sub(" ", f"{tc.preconditions} | {steps} | {tc.expected_result}").strip()


def tc_fingerprint(tc: TestCase) -> str:
    """중복 비교에 쓰는 TC 본문. 제목은 표현만 다른 경우가 많아 절차·기대결과 위주로 본다."""
    return _body(tc).lower()


_KEY_TOKENS = re.compile(r"\d+(?:\.\d+)?|'[^']+'|\"[^\"]+\"|‘[^’]+’|“[^”]+”")


def key_tokens(tc: TestCase) -> list[str]:
    """숫자와 따옴표로 묶인 입력값. 경계값 TC는 이것만 다르고 문장은 거의 같다.

    'Python'과 'python'처럼 대소문자만 다른 입력도 다른 테스트이므로 소문자로 바꾸지 않는다.
    """
    return sorted(_KEY_TOKENS.findall(_body(tc)))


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


# ---------------------------------------------------------------------------
# 근거 없는 숫자: TC에 나온 숫자가 원문 요구사항에서 나올 수 없는 값인지 본다.
# 모델이 "정지 기간 30일 이상", "최대 10명 예약"처럼 요구사항에 없는 규칙을 지어내는 것을 잡는다.
# 문자열 규칙이라 거칠다. 그래서 TC를 바로 지우지 않고 재생성을 요청하고, 마지막까지 남으면 경고로 둔다.

_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"|‘[^’]*’|“[^”]*”")
_STEP_NO = re.compile(r"^\s*\d+[.)]\s*", re.MULTILINE)
_REQ_ID_TOKEN = re.compile(r"\b[A-Z]{2,5}-\d{1,4}\b")
_CLOCK = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)")
# "2일 23시간 59분"처럼 기간 바로 직전을 나타내는 값
_JUST_BEFORE = re.compile(r"(?<![\d.])(?:23\s*(?:시간|시|hours?)|59\s*(?:분|초|minutes?|seconds?))", re.IGNORECASE)
_NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")  # 15,000 → 15000
# 금액은 "60,000원 주문 → 10% 할인 6,000원"처럼 계산한 테스트 데이터가 대부분이라 검사하지 않는다.
_MONEY = re.compile(r"(?<![\d.])\d+(?:\.\d+)?\s*(?:원|won\b|KRW\b)", re.IGNORECASE)
_COUNT_UNIT = re.compile(r"(\d+)\s*(?:회|번|권|건|개|명|종|consecutive|times|attempts|reservations|books|results)",
                         re.IGNORECASE)
_REQ_HEADING = re.compile(r"^#{2,6}\s+((?:FR|NFR|REQ)-\d+)\b.*$", re.MULTILINE)


def requirement_texts(doc_text: str) -> dict[str, str]:
    """`#### FR-01 제목` 단위로 원문 요구사항 블록을 나눈다. 제목 형식이 없으면 빈 dict."""
    blocks: dict[str, str] = {}
    matches = list(_REQ_HEADING.finditer(doc_text))
    for m, nxt in zip(matches, matches[1:] + [None]):
        end = nxt.start() if nxt else len(doc_text)
        body = doc_text[m.start():end].split("\n## ")[0].split("\n### ")[0]
        body = re.sub(r"^.*우선순위.*$", "", body, flags=re.MULTILINE)
        blocks[normalize_req_id(m.group(1))] = body
    return blocks


_HEADING_TITLE = re.compile(r"^#{2,6}\s+((?:FR|NFR|REQ)-\d+)\s+(.+?)\s*$", re.MULTILINE)


def requirement_headings(doc_text: str) -> dict[str, str]:
    """`### REQ-002 무료 주차 시간` → {"REQ-002": "무료 주차 시간"}."""
    return {normalize_req_id(m.group(1)): m.group(2) for m in _HEADING_TITLE.finditer(doc_text)}


def tc_text(tc: TestCase) -> str:
    return " ".join([tc.title, tc.preconditions, *tc.steps, tc.expected_result])


def numbers_in(text: str) -> set[float]:
    """검사 대상 숫자. 따옴표 안 테스트 데이터, 절차 번호, 요구사항 ID, 시각(23:59, 23시간 59분),
    금액(원)은 뺀다. 천 단위 쉼표는 지우고 읽는다."""
    text = _THOUSANDS.sub("", text)
    for pattern in (_QUOTED, _REQ_ID_TOKEN, _CLOCK, _JUST_BEFORE, _MONEY):
        text = pattern.sub(" ", text)
    text = _STEP_NO.sub("", text)
    return {float(n) for n in _NUMBER.findall(text)}


def allowed_numbers(req_text: str) -> set[float]:
    """원문 요구사항에서 TC에 나와도 되는 숫자: 원문 값과 경계값(±1, 소수는 마지막 자리 ±1),
    0과 1, 원문 횟수·개수 이하의 순번(5회 → 1~5회차)."""
    req_text = re.sub(r"^#{2,6}\s+\S+", "", req_text, flags=re.MULTILINE)  # 제목 줄의 ID 번호는 빼고
    req_text = _THOUSANDS.sub("", _REQ_ID_TOKEN.sub(" ", req_text))
    allowed = {0.0, 1.0}
    for raw in _NUMBER.findall(req_text):
        n = float(raw)
        step = 10 ** -len(raw.split(".")[1]) if "." in raw else 1
        allowed |= {n, round(n - step, 6), round(n + step, 6)}
    for n in _COUNT_UNIT.findall(req_text):
        allowed |= {float(i) for i in range(1, int(n) + 1)}
    return allowed


def invented_numbers(tc: TestCase, req_text: str) -> list[float]:
    """원문에서 나올 수 없는 숫자 (정렬). 비어 있으면 문제없음."""
    allowed = allowed_numbers(req_text)
    return sorted(n for n in numbers_in(tc_text(tc)) if round(n, 6) not in allowed)
