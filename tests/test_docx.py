import pytest
from docx import Document

from srs_qa_agent.parsing import DocumentError, docx_to_markdown, load_document


def _make_docx(path):
    doc = Document()
    doc.add_heading("도서관 SRS", level=0)
    doc.add_heading("3. 상세 요구사항", level=1)
    doc.add_paragraph("아래는 기능 요구사항이다.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "ID", "내용"
    table.cell(1, 0).text, table.cell(1, 1).text = "FR-01", "로그인 | 잠금"
    doc.add_heading("FR-01 회원 로그인", level=3)
    doc.add_paragraph("설명: 5회 실패 시 잠금", style="List Bullet")
    doc.add_paragraph("")  # 빈 문단은 무시
    doc.save(str(path))


def test_docx_headings_lists_tables_in_order(tmp_path):
    p = tmp_path / "srs.docx"
    _make_docx(p)
    md = docx_to_markdown(p)
    assert md.split("\n\n") == [
        "# 도서관 SRS",
        "## 3. 상세 요구사항",
        "아래는 기능 요구사항이다.",
        "| ID | 내용 |\n|---|---|\n| FR-01 | 로그인 \\| 잠금 |",
        "#### FR-01 회원 로그인",
        "- 설명: 5회 실패 시 잠금",
    ]


def test_load_document_accepts_docx(tmp_path):
    p = tmp_path / "srs.docx"
    _make_docx(p)
    assert load_document(p).startswith("# 도서관 SRS")


def test_broken_docx_is_document_error(tmp_path):
    p = tmp_path / "broken.docx"
    p.write_bytes(b"not a zip")
    with pytest.raises(DocumentError):
        load_document(p)
