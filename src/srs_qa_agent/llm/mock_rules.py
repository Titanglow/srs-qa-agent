"""Mock 모드용 규칙 기반 응답.

GPU 없는 PC에서 파이프라인 전체를 돌려 보기 위한 것이다. LLM의 품질을 흉내 내지 않는다:
- 추출: "#### FR-01 제목" 같은 제목 줄과 "- 설명:" 줄을 정규식으로 읽는다.
- 생성: 요구사항마다 정상 흐름 TC 1개만 만든다.
엑셀의 LLM 항목에 "mock"으로 표시되므로 실제 모델 결과와 섞이지 않는다.
"""

from __future__ import annotations

import json
import re

from .mock import MockLLM

_REQ_HEADING = re.compile(r"^#{2,6}\s+([A-Za-z]{2,5}-\d{1,4})\s+(.+)$", re.MULTILINE)
_INLINE_REQ = re.compile(r"^>?\s*([A-Za-z]{2,5}-\d{1,4})\s*:\s*(.+)$", re.MULTILINE)
_FIELD = re.compile(r"^-\s*(설명|우선순위|Description|Priority)\s*:\s*(.+)$", re.MULTILINE | re.IGNORECASE)
_REQUIREMENT_BLOCK = re.compile(r"<requirement>\s*(\{.*\})\s*</requirement>", re.DOTALL)


def _extract(system: str, user: str) -> dict:
    reqs = []
    headings = list(_REQ_HEADING.finditer(user))
    for i, m in enumerate(headings):
        body = user[m.end(): headings[i + 1].start() if i + 1 < len(headings) else len(user)]
        fields = {k.lower(): v.strip() for k, v in _FIELD.findall(body)}
        req_id = m.group(1).upper()
        reqs.append({
            "id": req_id,
            "title": m.group(2).strip(),
            "description": fields.get("설명") or fields.get("description") or m.group(2).strip(),
            "type": "non_functional" if req_id.startswith("NFR") else "functional",
            "priority": (fields.get("우선순위") or fields.get("priority") or "Medium").capitalize(),
        })
    if not reqs:
        for m in _INLINE_REQ.finditer(user):
            reqs.append({"id": m.group(1).upper(), "title": m.group(2).strip()[:40],
                         "description": m.group(2).strip()})
    return {"requirements": reqs}


def _generate(system: str, user: str) -> dict:
    m = _REQUIREMENT_BLOCK.search(user)
    req = json.loads(m.group(1)) if m else {}
    korean = bool(re.search(r"[\uac00-\ud7a3]", req.get("description", "") + req.get("title", "")))
    if korean:
        title = f"[MOCK] {req.get('title', '')} 정상 동작 확인"
        step = f"{req.get('id', '')} 요구사항에 기술된 동작을 수행한다"
    else:
        title = f"[MOCK] {req.get('title', '')} - normal flow"
        step = f"Perform the behaviour described in {req.get('id', '')}"
    return {"test_cases": [{
        "title": title,
        "preconditions": "",
        "steps": [step],
        "expected_result": req.get("description", ""),
        "test_type": "positive",
    }]}


def rule_based_mock() -> MockLLM:
    return MockLLM({"extract": _extract, "generate": _generate})
