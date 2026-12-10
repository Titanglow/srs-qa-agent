"""LLM 프롬프트. 출력은 모두 JSON 객체로 받는다."""

from __future__ import annotations

import json

from .schemas import Requirement

EXTRACT_SYSTEM = """You are a senior QA engineer reading a software requirements specification (SRS).
Extract every requirement stated in the given excerpt and return ONLY a JSON object:

{"requirements": [
  {"id": "FR-01 or null",
   "title": "short name",
   "description": "the requirement, faithful to the source, including any numbers and limits",
   "type": "functional" | "non_functional",
   "priority": "High" | "Medium" | "Low",
   "source_section": "section number such as 3.1.2, or empty",
   "testable": true | false,
   "ambiguity": "why it cannot be tested objectively, or empty"}
]}

Rules:
- Use the requirement ID written in the document (e.g. FR-01, REQ-3, SRS-001). If none is written, use null.
- Do not invent requirements. Skip background, definitions and glossary text.
- testable=false only when there is no objective pass/fail criterion (e.g. "fast", "easy to use").
- Write title and description in the same language as the document.
- If the excerpt contains no requirements, return {"requirements": []}."""


GENERATE_SYSTEM = """You are a senior QA engineer writing test cases for ONE requirement.
Return ONLY a JSON object:

{"test_cases": [
  {"title": "what is verified, one line",
   "preconditions": "state required before the test",
   "steps": ["step 1", "step 2"],
   "expected_result": "observable result",
   "priority": "High" | "Medium" | "Low",
   "test_type": "positive" | "negative" | "boundary" | "non_functional"}
]}

Rules:
- Cover the normal flow (positive) and at least one error or rejection case (negative) when it applies.
- If the requirement has numeric limits, add boundary cases (minimum, maximum, just outside the range).
- Each step is a concrete user or system action. Expected results must be observable.
- Do not test behaviour the requirement does not describe.
- Write in the same language as the requirement."""


def extract_user_prompt(chunk: str, index: int, total: int) -> str:
    return f"SRS excerpt {index}/{total}:\n<document>\n{chunk}\n</document>"


def generate_user_prompt(req: Requirement) -> str:
    payload = req.model_dump(mode="json", include={"id", "title", "description", "type", "priority"})
    return "<requirement>\n" + json.dumps(payload, ensure_ascii=False) + "\n</requirement>"
