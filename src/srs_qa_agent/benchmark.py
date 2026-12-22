"""모델 비교 실험: 모델 × 문서 × 재생성 on/off 조합을 돌려 지표를 표로 남긴다.

    python -m srs_qa_agent.benchmark --models gemma4:12b gemma4:e4b \
        --docs data/samples/ko/library_loan_srs.md -c config/local.yaml

결과는 outputs/benchmark/results.jsonl 에 조합이 끝날 때마다 한 줄씩 추가된다.
CPU 에서 오래 걸리는 실험이 중간에 멈춰도, 같은 명령을 다시 실행하면
이미 끝난 조합은 건너뛰고 이어서 돌린다. results.md 는 매번 전체를 다시 쓴다.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from .config import AppConfig, load_config
from .grading import grade, load_truth, truth_path_for
from .graph import run_pipeline
from .llm import create_llm
from .parsing import load_document
from .prompts import EXAMPLE_PHRASES
from .schemas import normalize_req_id

log = logging.getLogger(__name__)

# 샘플 문서의 "#### FR-01 제목" 형식 제목에서 정답 요구사항 ID 를 읽는다.
_HEADING_ID = re.compile(r"^#{2,6}\s+((?:FR|NFR|REQ)-\d+)\b", re.MULTILINE)


def expected_req_ids(text: str) -> list[str]:
    """문서 제목 줄에 적힌 요구사항 ID (정답). 없으면 빈 목록 → 재현율을 계산하지 않는다."""
    return [normalize_req_id(m) for m in _HEADING_ID.findall(text)]


def example_leaks(state: dict[str, Any], source_text: str) -> dict[str, int]:
    """원문에 없는 프롬프트 예시 문구가 결과(요구사항·TC)에 나온 횟수."""
    outputs = [r.model_dump_json() for r in state.get("requirements", [])]
    outputs += [tc.model_dump_json() for tc in state.get("test_cases", [])]
    leaks: dict[str, int] = {}
    for phrase in EXAMPLE_PHRASES:
        if phrase in source_text:
            continue
        n = sum(phrase in o for o in outputs)
        if n:
            leaks[phrase] = n
    return leaks


def regen_fix_rate(rounds: list[dict[str, Any]]) -> float | None:
    """재생성을 요청한 (요구사항, 사유) 가운데 다음 검증에서 해결된 비율."""
    asked = fixed = 0
    for prev, nxt in zip(rounds, rounds[1:]):
        for req_id, reason in prev["gaps"].items():
            asked += 1
            if nxt["gaps"].get(req_id) != reason:
                fixed += 1
    return round(fixed / asked, 3) if asked else None


def summarize_run(state: dict[str, Any], expected: list[str], source_text: str = "") -> dict[str, Any]:
    """파이프라인 최종 상태에서 비교용 지표만 뽑는다."""
    reqs = state.get("requirements", [])
    found = [r.id for r in reqs]
    tcs = state.get("test_cases", [])
    calls = state.get("llm_calls", [])
    issues = state.get("issues", [])
    rounds = state.get("validation_rounds", [])
    kinds = Counter(i.kind for i in issues)

    if expected:
        exp = set(expected)
        hit = exp & set(found)
        recall: float | None = round(len(hit) / len(exp), 3)
        missing = sorted(exp - set(found))
        extra = sorted(set(found) - exp)
    else:
        recall, missing, extra = None, [], []

    removed = sum(r["duplicates_removed"] for r in rounds)
    generated = len(tcs) + removed
    return {
        "status": state.get("status"),
        "elapsed_s": round(state.get("elapsed_s", 0.0), 1),
        "requirements": len(found),
        "expected_requirements": len(expected) or None,
        "extract_recall": recall,
        "missing_ids": missing,
        "extra_ids": extra,
        "test_cases": len(tcs),
        "duplicates_removed": removed,
        "duplicate_rate": round(removed / generated, 3) if generated else 0.0,
        "coverage_first": rounds[0]["coverage"] if rounds else None,
        "coverage_final": rounds[-1]["coverage"] if rounds else None,
        "regen_rounds": rounds[-1]["round"] if rounds else 0,
        "gaps_first": len(rounds[0]["gaps"]) if rounds else None,
        "gaps_final": len(rounds[-1]["gaps"]) if rounds else None,
        "regen_fix_rate": regen_fix_rate(rounds),
        # 파이프라인 검증 단계가 센 근거 없는 숫자 TC 수 (채점의 invented_rate 와 같은 규칙)
        "invented_first": rounds[0].get("invented_numbers") if rounds else None,
        "invented_final": rounds[-1].get("invented_numbers") if rounds else None,
        "type_counts": rounds[-1]["type_counts"] if rounds else {},
        "example_leaks": example_leaks(state, source_text),
        "llm_calls": len(calls),
        "llm_failed": sum(not c.ok for c in calls),
        "retries": sum(max(c.attempts - 1, 0) for c in calls),
        "schema_errors": kinds.get("schema_error", 0),
        "recovered_ids": [i.target for i in issues if i.kind == "extract_recovered"],
        "language_errors": kinds.get("language_error", 0),
        "llm_errors": kinds.get("llm_error", 0),
        # 실패 원인을 나중에 볼 수 있도록 오류 메시지 앞부분을 남긴다.
        "errors": [f"[{i.stage}] {i.target} {i.kind}: {i.message[:300]}".replace("  ", " ")
                   for i in issues if i.kind in ("llm_error", "io_error", "schema_error", "language_error")][:3],
    }


def run_key(model: str, doc: str, regen: bool, rep: int = 1) -> str:
    """조합 식별자. 1회차는 반복 기능 이전과 같은 키라서, 이미 돌린 결과를 1회차로 그대로 쓴다."""
    key = f"{model}|{Path(doc).as_posix()}|{'regen' if regen else 'no-regen'}"
    return key if rep == 1 else f"{key}|#{rep}"


def load_results(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    latest: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            latest[row["key"]] = row  # 같은 조합을 다시 돌렸으면 마지막 결과만 쓴다
    return list(latest.values())


def run_benchmark(
    base: AppConfig,
    models: Iterable[str],
    docs: Iterable[str],
    out_dir: Path,
    *,
    regen_options: Iterable[bool] = (True,),
    machine: str = "",
    llm_factory: Any = create_llm,
    retry_partial: bool = False,
    repeat: int = 1,
) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = out_dir / "results.jsonl"
    rows = load_results(results_path)
    # 실패한 조합은 원인을 고친 뒤 다시 돌릴 수 있도록 건너뛰지 않는다. retry_partial이면 partial도 다시 돈다.
    redo = {"failed", "partial"} if retry_partial else {"failed"}
    done = {r["key"] for r in rows if r.get("status") not in redo}

    # 반복은 바깥 고리: 1회차를 모두 끝낸 뒤 2회차를 돈다 (중간에 멈춰도 회차별 결과가 고르게 남도록)
    combos = [(m, d, g, rep) for rep in range(1, repeat + 1)
              for m in models for d in docs for g in regen_options]
    for idx, (model, doc, regen, rep) in enumerate(combos, start=1):
        key = run_key(model, doc, regen, rep)
        if key in done:
            log.info("(%d/%d) 이미 결과가 있어 건너뜀: %s", idx, len(combos), key)
            continue
        log.info("(%d/%d) 시작: %s", idx, len(combos), key)
        cfg = base.model_copy(deep=True)
        cfg.llm.model = model
        if not regen:
            cfg.pipeline.max_regen_rounds = 0
        source = load_document(doc)
        expected = expected_req_ids(source)
        stem = f"{Path(doc).stem}_{re.sub(r'[^0-9A-Za-z.]+', '-', model)}_{'regen' if regen else 'noregen'}"
        if rep > 1:
            stem += f"_r{rep}"
        llm = llm_factory(cfg.llm)
        try:
            state = run_pipeline(cfg, llm, doc, out_dir / f"{stem}.xlsx")
        finally:
            close = getattr(llm, "close", None)
            if close:
                close()
        row = {
            "key": key,
            "model": model,
            "provider": cfg.llm.provider,
            "doc": Path(doc).as_posix(),
            "regen": regen,
            "rep": rep,
            "machine": machine,
            "finished_at": time.strftime("%Y-%m-%d %H:%M"),
            **summarize_run(state, expected, source),
        }
        truth = truth_path_for(doc)
        if truth:
            report = grade(state.get("test_cases", []), load_truth(truth), source)
            row.update(report.as_dict())
        with results_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        rows = [r for r in rows if r["key"] != key] + [row]
        done.add(key)
        log.info("(%d/%d) 완료: %s, %.0f초, 요구사항 재현율 %s, TC %d개",
                 idx, len(combos), row["status"], row["elapsed_s"],
                 "-" if row["extract_recall"] is None else f"{row['extract_recall']:.0%}",
                 row["test_cases"])
        if row["status"] == "failed" and row["errors"]:
            log.warning("    실패 원인: %s", row["errors"][0])

    md = to_markdown(rows)
    if any(r.get("rep", 1) > 1 for r in rows):
        md += "\n" + repeat_summary(rows)
    (out_dir / "results.md").write_text(md, encoding="utf-8")
    return rows


_REPEAT_METRICS = (
    ("point_recall", "테스트 포인트"),
    ("hard_point_recall", "심화 포인트"),
    ("invented_rate", "근거 없는 숫자"),
    ("extract_recall", "요구사항 재현율"),
)


def _spread(values: list[float]) -> str:
    """평균 (최소~최대). 1회뿐이면 값만."""
    if not values:
        return "-"
    mean = sum(values) / len(values)
    if len(values) == 1:
        return f"{mean:.0%}"
    return f"{mean:.0%} ({min(values):.0%}~{max(values):.0%})"


def repeat_summary(rows: list[dict[str, Any]]) -> str:
    """반복 측정 요약: 조합별 평균과 범위, 모델별(문서 평균) 재생성 on/off 비교.

    failed 실행은 지표가 없으므로 평균에서 빼고 실패 횟수로 따로 보인다.
    """
    groups: dict[tuple[str, str, bool], list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault((r["model"], Path(r["doc"]).stem, r["regen"]), []).append(r)

    head = "| 모델 | 문서 | 재생성 | 실행 수 | 실패 | " + " | ".join(n for _, n in _REPEAT_METRICS) + " | 시간(초) |"
    lines = ["## 반복 측정 요약 (평균, 괄호는 최소~최대)", "", head, "|" + "---|" * (head.count("|") - 1)]
    for (model, doc, regen), rs in groups.items():
        ok = [r for r in rs if r.get("status") != "failed"]
        cells = [_spread([r[k] for r in ok if r.get(k) is not None]) for k, _ in _REPEAT_METRICS]
        times = [r["elapsed_s"] for r in ok]
        t = f"{sum(times) / len(times):.0f}" if times else "-"
        lines.append(f"| {model} | {doc} | {'on' if regen else 'off'} | {len(rs)} | {len(rs) - len(ok)} | "
                     + " | ".join(cells) + f" | {t} |")

    # 모델별: 문서마다 평균을 낸 뒤 다시 평균 (문서별 실행 수가 달라도 같은 무게)
    by_model: dict[tuple[str, bool], dict[str, list[float]]] = {}
    for (model, _doc, regen), rs in groups.items():
        ok = [r for r in rs if r.get("status") != "failed"]
        bucket = by_model.setdefault((model, regen), {k: [] for k, _ in _REPEAT_METRICS})
        for k, _ in _REPEAT_METRICS:
            vals = [r[k] for r in ok if r.get(k) is not None]
            if vals:
                bucket[k].append(sum(vals) / len(vals))
    lines += ["", "모델별 (문서 평균, 괄호는 문서 간 최소~최대):", "",
              "| 모델 | 재생성 | " + " | ".join(n for _, n in _REPEAT_METRICS) + " |",
              "|" + "---|" * (len(_REPEAT_METRICS) + 2)]
    for (model, regen), bucket in sorted(by_model.items(), key=lambda kv: (kv[0][0], not kv[0][1])):
        lines.append(f"| {model} | {'on' if regen else 'off'} | "
                     + " | ".join(_spread(bucket[k]) for k, _ in _REPEAT_METRICS) + " |")
    return "\n".join(lines) + "\n"


def _pct(v: float | None) -> str:
    return "-" if v is None else f"{v:.0%}"


def to_markdown(rows: list[dict[str, Any]]) -> str:
    head = ("| 모델 | 문서 | 재생성 | PC | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | "
            "보완 필요 (첫→최종) | 재생성 해결률 | 예시 베끼기 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 재시도 | 스키마/언어 오류 |")
    lines = [head, "|" + "---|" * (head.count("|") - 1)]
    for r in rows:
        gaps = "-" if r.get("gaps_first") is None else f"{r['gaps_first']} → {r['gaps_final']}"
        recall = _pct(r.get("extract_recall"))
        if r.get("missing_ids"):
            recall += f" (누락 {', '.join(r['missing_ids'])})"
        model = r["model"] if r.get("provider") != "mock" or r["model"] == "mock" else f"{r['model']} (mock)"
        lines.append(
            f"| {model} | {Path(r['doc']).stem} | {'on' if r['regen'] else 'off'} | {r.get('machine') or '-'} "
            f"| {r['status']} | {r['elapsed_s']:.0f} | {recall} | {r['test_cases']} | {_pct(r['duplicate_rate'])} "
            f"| {gaps} | {_pct(r.get('regen_fix_rate'))} | {sum(r.get('example_leaks', {}).values())} "
            f"| {_pct(r.get('point_recall'))} | {_pct(r.get('hard_point_recall'))} | {_pct(r.get('invented_rate'))} | {r['retries']} "
            f"| {r['schema_errors']}/{r['language_errors']} |"
        )
    failed = [r for r in rows if r.get("status") == "failed" and r.get("errors")]
    if failed:
        lines += ["", "실패 원인 (첫 오류):", ""]
        lines += [f"- {r['model']} / {Path(r['doc']).stem} / 재생성 {'on' if r['regen'] else 'off'}: "
                  f"{r['errors'][0]}" for r in failed]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="srs_qa_agent.benchmark", description="모델 비교 실험")
    parser.add_argument("--models", nargs="+", required=True, help="Ollama 모델 이름들")
    parser.add_argument("--docs", nargs="+", required=True, help="SRS 문서들")
    parser.add_argument("-c", "--config", help="추가 설정 YAML (예: config/local.yaml)")
    parser.add_argument("-o", "--out", default="outputs/benchmark", help="결과 폴더")
    parser.add_argument("--machine", default="", help="결과표에 남길 PC 이름 (예: RTX4080, CPU)")
    parser.add_argument("--repeat", type=int, default=1,
                        help="조합마다 반복 실행할 횟수 (편차 확인용). 이미 돌린 결과는 1회차로 쓴다")
    parser.add_argument("--retry-partial", action="store_true",
                        help="partial(일부 실패)로 끝난 조합도 다시 실행 (원인을 고친 뒤)")
    parser.add_argument("--with-no-regen", action="store_true",
                        help="재생성 끈 조합도 함께 실행 (재생성 효과 비교)")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    config = load_config(args.config)
    regen_options = (True, False) if args.with_no_regen else (True,)
    try:
        rows = run_benchmark(config, args.models, args.docs, Path(args.out), regen_options=regen_options,
                             machine=args.machine, retry_partial=args.retry_partial,
                             repeat=max(args.repeat, 1))
    except KeyboardInterrupt:
        print(f"중단됨: 끝난 조합은 {Path(args.out) / 'results.jsonl'} 에 남아 있고, 다시 실행하면 이어서 돕니다.")
        return 130
    print(to_markdown(rows))
    if args.repeat > 1:
        print(repeat_summary(rows))
    print(f"결과: {Path(args.out) / 'results.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
