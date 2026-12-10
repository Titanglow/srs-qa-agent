"""입력 문서 로딩과 컨텍스트 길이에 맞춘 분할."""

from __future__ import annotations

import re
from pathlib import Path

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt"}
_HEADING = re.compile(r"^#{1,6}\s", re.MULTILINE)


class DocumentError(ValueError):
    pass


def load_document(path: str | Path) -> str:
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise DocumentError(
            f"지원하지 않는 형식입니다: {path.suffix} (현재 {sorted(SUPPORTED_SUFFIXES)}만 지원)"
        )
    if not path.is_file():
        raise DocumentError(f"파일이 없습니다: {path}")
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise DocumentError(f"빈 문서입니다: {path}")
    return text


def _split_sections(text: str) -> list[str]:
    starts = [m.start() for m in _HEADING.finditer(text)]
    if not starts or starts[0] != 0:
        starts = [0] + starts
    bounds = starts + [len(text)]
    return [text[a:b].strip() for a, b in zip(bounds, bounds[1:]) if text[a:b].strip()]


def _hard_split(block: str, max_chars: int) -> list[str]:
    """한 섹션이 너무 길면 문단 단위로, 그래도 길면 글자 수로 자른다."""
    pieces: list[str] = []
    current = ""
    for para in block.split("\n\n"):
        while len(para) > max_chars:
            pieces.append(para[:max_chars])
            para = para[max_chars:]
        if current and len(current) + len(para) + 2 > max_chars:
            pieces.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        pieces.append(current)
    return pieces


def split_for_context(text: str, max_chars: int) -> list[str]:
    """제목(#) 경계를 지키면서 max_chars 이하의 청크로 묶는다."""
    if max_chars <= 0:
        raise ValueError("max_chars는 양수여야 합니다")
    chunks: list[str] = []
    current = ""
    for section in _split_sections(text):
        parts = [section] if len(section) <= max_chars else _hard_split(section, max_chars)
        for part in parts:
            if current and len(current) + len(part) + 2 > max_chars:
                chunks.append(current)
                current = part
            else:
                current = f"{current}\n\n{part}" if current else part
    if current:
        chunks.append(current)
    return chunks
