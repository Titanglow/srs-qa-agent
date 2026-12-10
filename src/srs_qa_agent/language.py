"""문서 언어 감지와 출력 언어 검사.

qwen 계열 모델은 한국어 문서를 받아도 중국어로 답하는 경우가 잦다.
한국어 모드에서 한자(CJK 통합 한자)가 섞인 출력은 잘못된 출력으로 본다.
"""

from __future__ import annotations

import re
from typing import Literal

Language = Literal["ko", "en"]

_HANGUL = re.compile(r"[가-힣]")
_HAN = re.compile(r"[㐀-䶿一-鿿豈-﫿]")
_LATIN = re.compile(r"[A-Za-z]")


def detect_language(text: str) -> Language:
    """한글 글자 수가 라틴 문자 수의 20% 이상이면 한국어 문서로 본다."""
    hangul = len(_HANGUL.findall(text))
    latin = len(_LATIN.findall(text))
    return "ko" if hangul and hangul >= latin * 0.2 else "en"


def find_han(text: str) -> list[str]:
    return _HAN.findall(text)


def language_problem(text: str, language: Language) -> str | None:
    """출력이 기대 언어와 맞지 않으면 이유를 돌려준다."""
    if language == "ko":
        han = find_han(text)
        if han:
            return f"한자/중국어가 섞여 있습니다: {''.join(han[:8])}"
        if _LATIN.search(text) and not _HANGUL.search(text):
            return "한국어 문서인데 영어로만 작성되었습니다"
    elif language == "en":
        if find_han(text) or _HANGUL.search(text):
            return "영어 문서인데 영어가 아닌 문자가 섞여 있습니다"
    return None
