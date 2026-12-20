"""샘플 SRS 데이터 자체의 품질 점검."""

import re
from pathlib import Path

import pytest

_DATA = Path(__file__).resolve().parents[1] / "data" / "samples"
SAMPLES = sorted(_DATA.glob("ko/*.md")) + sorted(_DATA.glob("en/*.md"))
HEADING = re.compile(r"^#{3,4} ((?:FR|NFR)-\d{2}|REQ-\d{3}) ", re.MULTILINE)


def test_samples_exist():
    assert len(SAMPLES) >= 2


@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.name)
def test_requirement_ids_unique_and_present(path):
    ids = HEADING.findall(path.read_text(encoding="utf-8"))
    assert len(ids) >= 10
    assert len(ids) == len(set(ids)), "요구사항 ID 중복"
