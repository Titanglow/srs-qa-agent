import pytest

from srs_qa_agent.parsing import DocumentError, load_document, split_for_context
from srs_qa_agent.schemas import normalize_req_id


def test_load_rejects_unsupported_and_empty(tmp_path):
    with pytest.raises(DocumentError):
        load_document(tmp_path / "a.pdf")
    empty = tmp_path / "e.md"
    empty.write_text("  \n", encoding="utf-8")
    with pytest.raises(DocumentError):
        load_document(empty)
    with pytest.raises(DocumentError):
        load_document(tmp_path / "missing.md")


def test_split_keeps_sections_together():
    text = "# A\n" + "a" * 30 + "\n\n# B\n" + "b" * 30 + "\n\n# C\n" + "c" * 30
    chunks = split_for_context(text, max_chars=80)
    assert len(chunks) == 2
    assert chunks[0].startswith("# A") and "# B" in chunks[0]
    assert chunks[1].startswith("# C")
    assert all(len(c) <= 80 for c in chunks)


def test_split_breaks_oversized_section():
    text = "# Big\n" + "\n\n".join("x" * 40 for _ in range(5))
    chunks = split_for_context(text, max_chars=50)
    assert len(chunks) >= 5
    assert all(len(c) <= 50 for c in chunks)
    assert "".join(chunks).count("x") == 200  # 내용 손실 없음


@pytest.mark.parametrize("raw,expected", [
    ("REQ-1", "REQ-01"), ("SRS -001", "SRS-001"), ("fr_3", "FR-03"), ("NFR-02", "NFR-02"),
    ("", None), (None, None), ("3.1.2", None), ("요구-1", None),
])
def test_normalize_req_id(raw, expected):
    assert normalize_req_id(raw) == expected
