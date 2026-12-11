"""입력 문서 로딩과 컨텍스트 길이에 맞춘 분할."""

from __future__ import annotations

import re
from pathlib import Path

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".docx"}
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
    if path.suffix.lower() == ".docx":
        text = docx_to_markdown(path)
    else:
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


_HEADING_STYLE = re.compile(r"^(?:heading|제목)\s*(\d)$", re.IGNORECASE)
_LIST_STYLE = re.compile(r"list|목록", re.IGNORECASE)


def _paragraph_md(paragraph) -> str:
    text = paragraph.text.strip()
    if not text:
        return ""
    style = (paragraph.style.name if paragraph.style is not None else "") or ""
    if style.lower() == "title":
        return f"# {text}"
    m = _HEADING_STYLE.match(style.strip())
    if m:
        return f"{'#' * min(int(m.group(1)) + 1, 6)} {text}"
    if _LIST_STYLE.search(style):
        return f"- {text}"
    return text


def _table_md(table) -> str:
    rows = []
    for row in table.rows:
        cells = [c.text.strip().replace("\n", " ").replace("|", "\\|") for c in row.cells]
        rows.append("| " + " | ".join(cells) + " |")
    if not rows:
        return ""
    width = len(table.rows[0].cells)
    rows.insert(1, "|" + "---|" * width)
    return "\n".join(rows)


def docx_to_markdown(path: str | Path) -> str:
    """Word 문서를 마크다운으로 바꾼다. 제목 스타일은 #, 목록은 -, 표는 마크다운 표로.

    본문 순서(문단과 표가 섞인 순서)를 그대로 유지한다. 제목 1은 ##로 둬서
    문서 제목(Title 스타일)이 #가 되도록 한다.
    """
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        doc = Document(str(path))
    except Exception as exc:  # python-docx는 손상된 파일에 여러 예외를 던진다
        raise DocumentError(f"docx 파일을 열 수 없습니다: {path} ({type(exc).__name__}: {exc})") from exc

    blocks: list[str] = []
    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            md = _paragraph_md(Paragraph(child, doc))
        elif tag == "tbl":
            md = _table_md(Table(child, doc))
        else:
            continue
        if md:
            blocks.append(md)
    return "\n\n".join(blocks)
