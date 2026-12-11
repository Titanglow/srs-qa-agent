"""정답 테스트 포인트로 생성된 TC를 자동 채점한다.

    python -m srs_qa_agent.grading outputs/benchmark/*.xlsx

두 가지를 계산한다.
1. 테스트 포인트 커버율: data/eval/<문서>.yaml 에 요구사항별로 적은 "반드시 확인해야 할 것" 가운데
   TC가 하나라도 다룬 비율. 키워드 그룹이 모두 한 TC 안에 있으면 다룬 것으로 본다.
2. 근거 없는 숫자: TC에 나온 숫자가 원문 요구사항에서 나올 수 없는 값이면 지어낸 것으로 본다.
   (원문 숫자, 그 ±1 경계값, 원문 횟수·개수 이하의 순번, 0·1, 따옴표 안의 테스트 데이터는 허용)

둘 다 문자열 규칙이라 사람이 보는 것보다 거칠다. 그래서 놓친 포인트와 걸린 숫자를 함께 출력해
사람이 확인할 수 있게 한다.
"""

from __future__ import annotations

import argparse
import glob
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml
from openpyxl import load_workbook

from .schemas import TC_EXCEL_COLUMNS, TestCase, normalize_req_id

EVAL_DIR = Path("data/eval")

_SPACE = re.compile(r"\s+")
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"|‘[^’]*’|“[^”]*”")
_STEP_NO = re.compile(r"^\s*\d+[.)]\s*", re.MULTILINE)
_NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?")
_COUNT_UNIT = re.compile(r"(\d+)\s*(?:회|번|권|건|개|명|consecutive|times|attempts|reservations|books|results)",
                         re.IGNORECASE)
_HEADING = re.compile(r"^#{2,6}\s+((?:FR|NFR|REQ)-\d+)\b.*$", re.MULTILINE)


def _norm(text: str) -> str:
    return _SPACE.sub("", text).lower()


@dataclass
class Point:
    req_id: str
    id: str
    desc: str
    all: list[list[str]]

    def matches(self, tc_text: str) -> bool:
        return all(any(_norm(k) in tc_text for k in group) for group in self.all)


@dataclass
class GradeReport:
    points_total: int = 0
    points_covered: int = 0
    missed: list[str] = field(default_factory=list)  # "FR-02 len-51 (검색어 51자)"
    tc_total: int = 0
    tc_with_invented_number: int = 0
    invented: list[str] = field(default_factory=list)  # "TC-FR-10-01: 5"

    @property
    def point_recall(self) -> float | None:
        return round(self.points_covered / self.points_total, 3) if self.points_total else None

    @property
    def invented_rate(self) -> float | None:
        return round(self.tc_with_invented_number / self.tc_total, 3) if self.tc_total else None

    def as_dict(self) -> dict[str, Any]:
        return {
            "point_recall": self.point_recall,
            "points_covered": self.points_covered,
            "points_total": self.points_total,
            "missed_points": self.missed,
            "invented_rate": self.invented_rate,
            "invented_numbers": self.invented,
        }


def truth_path_for(doc: str | Path, eval_dir: Path = EVAL_DIR) -> Path | None:
    path = eval_dir / f"{Path(doc).stem}.yaml"
    return path if path.exists() else None


def load_truth(path: str | Path) -> list[Point]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    points = []
    for req_id, items in (data.get("points") or {}).items():
        for item in items:
            groups = [[str(k) for k in g] for g in item["all"]]
            points.append(Point(normalize_req_id(req_id), str(item["id"]), str(item.get("desc", "")), groups))
    return points


def requirement_texts(doc_text: str) -> dict[str, str]:
    """`#### FR-01 제목` 단위로 원문 요구사항 블록을 나눈다."""
    blocks: dict[str, str] = {}
    matches = list(_HEADING.finditer(doc_text))
    for m, nxt in zip(matches, matches[1:] + [None]):
        end = nxt.start() if nxt else len(doc_text)
        body = doc_text[m.start():end].split("\n## ")[0].split("\n### ")[0]
        body = re.sub(r"^.*우선순위.*$", "", body, flags=re.MULTILINE)
        blocks[normalize_req_id(m.group(1))] = body
    return blocks


def _tc_text(tc: TestCase) -> str:
    return " ".join([tc.title, tc.preconditions, *tc.steps, tc.expected_result])


def _numbers(text: str) -> set[float]:
    text = _QUOTED.sub(" ", text)
    text = _STEP_NO.sub("", text)
    return {float(n) for n in _NUMBER.findall(text)}


def allowed_numbers(req_text: str) -> set[float]:
    """원문 요구사항에서 TC에 나와도 되는 숫자."""
    req_text = re.sub(r"^#{2,6}\s+\S+", "", req_text, flags=re.MULTILINE)  # 제목 줄의 ID 번호는 빼고
    base = {float(n) for n in _NUMBER.findall(req_text)}
    allowed = {0.0, 1.0} | base
    for n in base:
        allowed |= {n - 1, n + 1}
    for n in _COUNT_UNIT.findall(req_text):  # "5회" → 1~5회차, "3권" → 1~3권째
        allowed |= {float(i) for i in range(1, int(n) + 1)}
    return allowed


def grade(test_cases: Iterable[TestCase], points: list[Point], doc_text: str) -> GradeReport:
    tcs = list(test_cases)
    report = GradeReport(points_total=len(points), tc_total=len(tcs))

    by_req: dict[str, list[str]] = {}
    for tc in tcs:
        text = _norm(_tc_text(tc))
        for rid in tc.req_ids:
            by_req.setdefault(normalize_req_id(rid), []).append(text)
    for p in points:
        if any(p.matches(t) for t in by_req.get(p.req_id, [])):
            report.points_covered += 1
        else:
            report.missed.append(f"{p.req_id} {p.id} ({p.desc})")

    reqs = requirement_texts(doc_text)
    for tc in tcs:
        allowed: set[float] = set()
        for rid in tc.req_ids:
            allowed |= allowed_numbers(reqs.get(normalize_req_id(rid), ""))
        extra = sorted(n for n in _numbers(_tc_text(tc)) if n not in allowed)
        if extra:
            report.tc_with_invented_number += 1
            shown = ", ".join(f"{n:g}" for n in extra[:5])
            report.invented.append(f"{tc.tc_id}: {shown} ({tc.title[:30]})")
    return report


def read_test_cases(xlsx: str | Path) -> list[TestCase]:
    """파이프라인이 만든 엑셀의 TestCases 시트를 다시 읽는다."""
    ws = load_workbook(xlsx, read_only=True)["TestCases"]
    rows = list(ws.iter_rows(values_only=True))
    keys = [k for k, _ in TC_EXCEL_COLUMNS]
    tcs = []
    for row in rows[1:]:
        if not row or not row[0]:
            continue
        v = {k: ("" if c is None else str(c)) for k, c in zip(keys, row)}
        steps = [_STEP_NO.sub("", s).strip() for s in v["steps"].splitlines() if s.strip()] or ["-"]
        tcs.append(TestCase(
            tc_id=v["tc_id"],
            req_ids=[r.strip() for r in v["req_ids"].split(",") if r.strip()],
            title=v["title"] or "-",
            preconditions=v["preconditions"],
            steps=steps,
            expected_result=v["expected_result"] or "-",
            priority=v["priority"] or "Medium",
            test_type=v["test_type"] or "positive",
        ))
    return tcs


def _doc_for_xlsx(xlsx: Path, eval_dir: Path) -> Path | None:
    """outputs/benchmark/library_loan_srs_gemma4-12b_regen.xlsx → data/eval/library_loan_srs.yaml"""
    for truth in sorted(eval_dir.glob("*.yaml"), key=lambda p: -len(p.stem)):
        if xlsx.stem.startswith(truth.stem):
            return truth
    return None


def _pct(v: float | None) -> str:
    return "-" if v is None else f"{v:.0%}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="srs_qa_agent.grading", description="생성된 TC 엑셀 자동 채점")
    parser.add_argument("xlsx", nargs="+", help="파이프라인이 만든 엑셀 파일들")
    parser.add_argument("--eval-dir", default=str(EVAL_DIR), help="정답 폴더 (기본: data/eval)")
    parser.add_argument("-v", "--verbose", action="store_true", help="놓친 포인트와 걸린 숫자를 모두 출력")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    eval_dir = Path(args.eval_dir)
    # Windows cmd 는 *.xlsx 를 펼쳐 주지 않으므로 직접 펼친다.
    files = [f for name in args.xlsx for f in (sorted(glob.glob(name)) if any(c in name for c in "*?[") else [name])]
    print("| 파일 | 테스트 포인트 커버율 | 근거 없는 숫자가 있는 TC |")
    print("|---|---|---|")
    details = []
    for name in files:
        xlsx = Path(name)
        truth = _doc_for_xlsx(xlsx, eval_dir)
        if truth is None:
            print(f"| {xlsx.name} | 정답 없음 | - |")
            continue
        doc = yaml.safe_load(truth.read_text(encoding="utf-8"))["document"]
        report = grade(read_test_cases(xlsx), load_truth(truth), Path(doc).read_text(encoding="utf-8"))
        print(f"| {xlsx.name} | {_pct(report.point_recall)} ({report.points_covered}/{report.points_total}) "
              f"| {_pct(report.invented_rate)} ({report.tc_with_invented_number}/{report.tc_total}) |")
        details.append((xlsx.name, report))
    if args.verbose:
        for name, r in details:
            print(f"\n## {name}\n\n놓친 포인트:")
            print("\n".join(f"- {m}" for m in r.missed) or "- 없음")
            print("\n근거 없는 숫자:")
            print("\n".join(f"- {m}" for m in r.invented) or "- 없음")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
