"""LLM 프롬프트. 출력은 모두 JSON 객체로 받는다.

문서 언어(ko/en)에 따라 시스템 프롬프트 언어를 바꾼다. 7B급 모델은 영어 지시문을 받으면
한국어 문서에도 영어나 중국어로 답하는 경향이 있어, 한국어 문서에는 한국어로 지시한다.
"""

from __future__ import annotations

import json

from .language import Language
from .schemas import Requirement

_EXTRACT_JSON = """{"requirements": [
  {"id": "FR-01 or null",
   "title": "...",
   "description": "...",
   "type": "functional" | "non_functional",
   "priority": "High" | "Medium" | "Low",
   "source_section": "3.1.2",
   "testable": true | false,
   "ambiguity": "..."}
]}"""

_GENERATE_JSON = """{"test_cases": [
  {"title": "...",
   "preconditions": "...",
   "steps": ["...", "..."],
   "expected_result": "...",
   "priority": "High" | "Medium" | "Low",
   "test_type": "positive" | "negative" | "boundary" | "non_functional"}
]}"""

EXTRACT_SYSTEM_KO = f"""당신은 소프트웨어 요구사항 명세서(SRS)를 검토하는 시니어 QA 엔지니어입니다.
주어진 문서 일부에서 요구사항을 모두 찾아 아래 JSON 객체 하나만 출력하세요.

{_EXTRACT_JSON}

규칙:
- id: 문서에 적힌 요구사항 ID(예: FR-01, REQ-3)를 그대로 씁니다. 없으면 null.
- description: 원문의 뜻과 숫자·조건을 빠짐없이 옮깁니다. 문서에 없는 내용을 더하지 않습니다.
- 배경 설명, 용어 정의, 목차는 요구사항이 아닙니다.
- testable: 합격/불합격을 객관적으로 판단할 기준이 있으면 true.
  "빠르게", "쉽게", "적절히", "사용자 친화적으로"처럼 수치나 측정 기준 없이 형용사만 있으면 false이고,
  ambiguity에 이유를 씁니다. 예: "응답 시간 기준(초)이 없음".
- 모든 텍스트 값은 한국어로 씁니다. 한자와 중국어는 절대 쓰지 않습니다.
- 요구사항이 없으면 {{"requirements": []}}를 출력합니다."""

EXTRACT_SYSTEM_EN = f"""You are a senior QA engineer reviewing a software requirements specification (SRS).
Extract every requirement in the given excerpt and output ONLY this JSON object:

{_EXTRACT_JSON}

Rules:
- id: use the requirement ID written in the document (e.g. FR-01, REQ-3, SRS-001). If none, null.
- description: keep the meaning, numbers and conditions of the source. Do not add anything.
- Background, definitions, glossary and table of contents are not requirements.
- testable: true when there is an objective pass/fail criterion. Adjectives without a measurable
  criterion ("fast", "easy", "user-friendly", "appropriate") mean false; explain in ambiguity,
  e.g. "no response time threshold in seconds".
- Write all text values in English.
- If there are no requirements, output {{"requirements": []}}."""

GENERATE_SYSTEM_KO = f"""당신은 요구사항 하나에 대한 테스트케이스를 작성하는 시니어 QA 엔지니어입니다.
아래 JSON 객체 하나만 출력하세요.

{_GENERATE_JSON}

규칙:
- 정상 흐름(positive)과, 해당되면 오류·거부 상황(negative)을 각각 1개 이상 만듭니다.
- 요구사항에 숫자 범위나 횟수 제한이 있으면 경계값(boundary)을 만듭니다: 최솟값, 최댓값, 범위 바로 밖.
  경계값을 확인하는 테스트케이스의 test_type은 "positive"가 아니라 반드시 "boundary"입니다.
  예: 검색어 2~50자 → "2자 검색", "50자 검색", "1자 검색", "51자 검색"은 모두 boundary.
- 요구사항에 없는 숫자, 제한, 기능을 만들어 내지 않습니다.
  예: 요구사항에 비밀번호 길이 제한이 없으면 비밀번호 길이 테스트를 만들지 않습니다.
- 요구사항의 용어를 그대로 씁니다. 예: "도서 예약"을 "좌석 예약"으로, "대출 정지"를 금융 대출로 바꾸지 않습니다.
- 절차와 기대결과가 같은 테스트케이스를 반복하지 않습니다.
- 절차는 구체적인 사용자/시스템 동작이고, 기대결과는 눈으로 확인할 수 있는 결과입니다.
- 모든 텍스트 값은 한국어로 씁니다. 한자와 중국어는 절대 쓰지 않습니다.
  영어는 TLS, ISBN, API 같은 기술 용어에만 씁니다."""

GENERATE_SYSTEM_EN = f"""You are a senior QA engineer writing test cases for ONE requirement.
Output ONLY this JSON object:

{_GENERATE_JSON}

Rules:
- Cover the normal flow (positive) and, when it applies, at least one error or rejection case (negative).
- If the requirement has numeric ranges or limits, add boundary cases: minimum, maximum, just outside.
  Test cases that check a limit value must use test_type "boundary", not "positive".
- Do not invent numbers, limits or features that the requirement does not state.
- Keep the requirement's own terms; do not change the domain.
- Do not repeat test cases with the same steps and expected result.
- Steps are concrete user or system actions; expected results are observable.
- Write all text values in English."""

# 프롬프트에 예시로만 넣은 문구. 원문에 없는데 결과에 나오면 모델이 예시를 베낀 것이다 (모델 비교 지표).
EXAMPLE_PHRASES = (
    "응답 시간 기준(초)",
    "비밀번호 길이",
    "좌석 예약",
    "no response time threshold",
)

EXTRACT_SYSTEM = {"ko": EXTRACT_SYSTEM_KO, "en": EXTRACT_SYSTEM_EN}
GENERATE_SYSTEM = {"ko": GENERATE_SYSTEM_KO, "en": GENERATE_SYSTEM_EN}


def extract_system(language: Language) -> str:
    return EXTRACT_SYSTEM[language]


def generate_system(language: Language) -> str:
    return GENERATE_SYSTEM[language]


def extract_user_prompt(chunk: str, index: int, total: int) -> str:
    return f"SRS excerpt {index}/{total}:\n<document>\n{chunk}\n</document>"


def generate_user_prompt(req: Requirement) -> str:
    payload = req.model_dump(mode="json", include={"id", "title", "description", "type", "priority"})
    return "<requirement>\n" + json.dumps(payload, ensure_ascii=False) + "\n</requirement>"


_REGEN_REASON = {
    "ko": {
        "no_tc": "이 요구사항에는 아직 유효한 테스트케이스가 없습니다 (이전 응답이 실패했거나 형식·언어가 맞지 않았습니다).",
        "no_negative": "정상 흐름만 있고 오류·거부 상황(negative)이나 경계값(boundary) 테스트케이스가 없습니다.",
        "invented_number": "아래 테스트케이스는 요구사항에 없는 숫자를 써서 뺐습니다. 같은 동작을 요구사항에 적힌 숫자만으로 다시 확인하세요. 요구사항에 기준 숫자가 없으면 숫자를 지어내지 말고 그 조건은 빼세요.",
        "header": "이미 있는 테스트케이스 (이것과 겹치지 않는 새 테스트케이스만 출력하세요):",
        "need": "보완할 점:",
    },
    "en": {
        "no_tc": "This requirement has no valid test case yet (the previous answer failed or had the wrong format or language).",
        "no_negative": "Only normal-flow cases exist; there is no negative or boundary case.",
        "invented_number": "The test cases below were removed because they used numbers the requirement does not state. Check the same behaviour using only the requirement's own numbers. If the requirement gives no number, do not make one up; drop that condition.",
        "header": "Existing test cases (output only NEW test cases that do not overlap with these):",
        "need": "What is missing:",
    },
}


def regenerate_user_prompt(req: Requirement, language: Language, reasons: list[str],
                           existing_titles: list[str], invented: list[str] | None = None) -> str:
    """재생성 요청: 부족한 점과 기존 TC 제목을 알려 주고 새 TC만 받는다.

    invented: 근거 없는 숫자로 뺀 TC ("제목: 30, 10"). 어떤 숫자가 문제였는지 보여 준다.
    """
    t = _REGEN_REASON[language]
    lines = [generate_user_prompt(req), "", t["need"]]
    for r in reasons:
        if r in t:
            lines.append(f"- {t[r]}")
            if r == "invented_number":
                lines += [f"  - {item}" for item in invented or []]
    if existing_titles:
        lines += ["", t["header"]] + [f"- {title}" for title in existing_titles]
    return "\n".join(lines)
