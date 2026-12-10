"""PURE 데이터셋의 XML 문서를 마크다운으로 변환한다.

사용법:
    python scripts/pure_xml_to_md.py "<PURE xml 경로>" data/samples/pure/<이름>.md

PURE (Ferrari et al., RE 2017), CC BY 4.0, https://zenodo.org/records/1414117
원문 텍스트는 바꾸지 않는다 (PDF 추출 과정에서 생긴 띄어쓰기 오류 등도 그대로 둔다).
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SOURCE_URL = "https://zenodo.org/records/1414117"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _inline_text(el: ET.Element) -> str:
    """하위 목록을 제외한 요소의 텍스트."""
    parts = [el.text or ""]
    for child in el:
        if _local(child.tag) not in {"itemize", "description", "enumerate"}:
            parts.append("".join(child.itertext()))
        parts.append(child.tail or "")
    return _clean(" ".join(parts))


def _render_list(el: ET.Element, out: list[str], indent: int = 0) -> None:
    for item in el:
        tag = _local(item.tag)
        if tag == "item":
            out.append("  " * indent + "- " + _inline_text(item))
            for sub in item:
                if _local(sub.tag) in {"itemize", "description", "enumerate"}:
                    _render_list(sub, out, indent + 1)
        elif tag in {"itemize", "description", "enumerate"}:
            _render_list(item, out, indent + 1)


def _render_body(el: ET.Element, out: list[str]) -> None:
    text = _inline_text(el)
    if text:
        out.extend([text, ""])
    for child in el:
        if _local(child.tag) in {"itemize", "description", "enumerate"}:
            _render_list(child, out)
            out.append("")


def _render(el: ET.Element, out: list[str], depth: int) -> None:
    for child in el:
        tag = _local(child.tag)
        if tag == "p":
            pid = child.get("id", "")
            title_el = next((c for c in child if _local(c.tag) == "title"), None)
            title = _clean(title_el.text if title_el is not None else "")
            if title and title.lower() != "none":
                level = min(2 + max(pid.count("."), 0), 6)
                heading = f"{pid} {title}" if pid and pid != "1" else title
                out.extend(["#" * level + " " + heading, ""])
            _render(child, out, depth + 1)
        elif tag == "req":
            out.extend([f"> **[PURE req {child.get('id', '')}]**", ">"])
            body: list[str] = []
            for sub in child:
                if _local(sub.tag) == "text_body":
                    _render_body(sub, body)
            out.extend("> " + line if line else ">" for line in body)
            out.append("")
        elif tag == "text_body":
            _render_body(child, out)
        elif tag in {"itemize", "description", "enumerate"}:
            _render_list(child, out)
            out.append("")
        elif tag == "glossary":
            for gi in child:
                fields = {_local(c.tag): _clean("".join(c.itertext())) for c in gi}
                out.append(f"- **{fields.get('term', '')}**: {fields.get('meaning', '')}")
            out.append("")


def convert(xml_path: Path) -> str:
    root = ET.parse(xml_path).getroot()
    title_el = next((c for c in root if _local(c.tag) == "title"), None)
    title = _clean(title_el.text if title_el is not None else xml_path.stem)
    out = [
        f"# {title}",
        "",
        f"> 출처: PURE dataset (Ferrari, Spagnolo & Gnesi, RE 2017), 원본 파일 `{xml_path.name}`  ",
        f"> 라이선스: CC BY 4.0, {SOURCE_URL}  ",
        "> 변환: `scripts/pure_xml_to_md.py` (XML 구조만 마크다운으로 바꿨고 본문은 수정하지 않음)",
        "",
    ]
    _render(root, out, 0)
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    src, dst = Path(argv[1]), Path(argv[2])
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(convert(src), encoding="utf-8")
    print(f"{src.name} -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
