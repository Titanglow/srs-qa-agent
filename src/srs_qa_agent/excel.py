"""결과를 엑셀로 내보낸다: TestCases / Requirements / RunLog 시트."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .schemas import TC_EXCEL_COLUMNS, Requirement, RunIssue, TestCase

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="305496")
WRAP = Alignment(wrap_text=True, vertical="top")

REQ_COLUMNS = ["요구사항 ID", "제목", "설명", "유형", "우선순위", "원문 위치", "테스트 가능", "모호한 이유", "TC 수"]
ISSUE_COLUMNS = ["단계", "대상", "종류", "내용"]


def _write_table(ws, headers: list[str], rows: Iterable[list[Any]], widths: list[int]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    for row in rows:
        ws.append(row)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions


def export_workbook(
    path: Path,
    *,
    requirements: list[Requirement],
    test_cases: list[TestCase],
    issues: list[RunIssue],
    meta: Mapping[str, Any],
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    ws = wb.active
    ws.title = "TestCases"
    _write_table(ws, [h for _, h in TC_EXCEL_COLUMNS], (tc.to_excel_row() for tc in test_cases),
                 [18, 14, 36, 30, 50, 40, 10, 14])

    tc_count: dict[str, int] = {}
    for tc in test_cases:
        for rid in tc.req_ids:
            tc_count[rid] = tc_count.get(rid, 0) + 1
    req_rows = [
        [r.id, r.title, r.description, r.type.value, r.priority.value, r.source_section,
         "Y" if r.testable else "N", r.ambiguity, tc_count.get(r.id, 0)]
        for r in requirements
    ]
    _write_table(wb.create_sheet("Requirements"), REQ_COLUMNS, req_rows,
                 [14, 28, 60, 14, 10, 12, 10, 30, 8])

    log = wb.create_sheet("RunLog")
    for key, value in meta.items():
        log.append([key, value])
        log.cell(row=log.max_row, column=1).font = Font(bold=True)
    log.append([])
    start = log.max_row + 1
    log.append(ISSUE_COLUMNS)
    for cell in log[start]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    for issue in issues:
        log.append([issue.stage, issue.target, issue.kind, issue.message])
    for i, w in enumerate([16, 16, 14, 90], 1):
        log.column_dimensions[get_column_letter(i)].width = w

    wb.save(path)
    return path
