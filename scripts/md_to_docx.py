"""샘플 SRS 마크다운을 Word(docx)로 변환한다 (docx 입력 시연용).

사용법: python scripts/md_to_docx.py data/samples/ko/meeting_room_srs.md data/samples/ko/meeting_room_srs.docx

#은 Title, ##~######은 제목 1~5, "- "는 목록, "|"로 시작하는 줄은 표로 바꾼다.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document


def convert(src: Path, dst: Path) -> None:
    doc = Document()
    lines = src.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r"-+", c) for c in cells):
                    rows.append(cells)
                i += 1
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Table Grid"
            for r, cells in enumerate(rows):
                for c, text in enumerate(cells):
                    table.cell(r, c).text = text
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            if level == 1:
                doc.add_heading(m.group(2), level=0)
            else:
                doc.add_heading(m.group(2), level=level - 1)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif line.startswith("> "):
            doc.add_paragraph(line[2:].replace("**", ""))
        elif line.strip():
            doc.add_paragraph(line)
        i += 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dst))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        raise SystemExit(2)
    convert(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"{sys.argv[1]} -> {sys.argv[2]}")
