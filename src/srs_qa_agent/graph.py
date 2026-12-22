"""LangGraph 파이프라인.

load -> extract -> generate -> validate -> export
                       ^             |
                       +-------------+  기준 미달이고 재생성 횟수가 남았으면 부족한 요구사항만 다시 생성

- LLM 호출이 실패하면 RunIssue로 기록하고, 결과를 지어내지 않는다.
- 문서 로딩이나 요구사항 추출이 전부 실패하면 status="failed"로 즉시 끝낸다.
- 문서 제목 줄(`### REQ-014 ...`)에 있는 ID가 추출 결과에 없으면 그 블록만 다시 추출한다
  (pipeline.recover_missing_requirements). 그래도 없으면 status="partial".
- validate는 중복 TC를 지우고 커버리지를 계산해, TC가 없거나 예외 케이스가 없는 요구사항만
  다시 생성하게 한다 (pipeline.max_regen_rounds 회까지).
- validate는 원문 요구사항에 없는 숫자를 쓴 TC도 찾는다 (pipeline.check_invented_numbers).
  재생성 기회가 남았으면 그 TC를 빼고 같은 요구사항을 다시 생성하게 하고, 마지막까지 남으면
  지우지 않고 RunLog에 경고로 남긴다 (규칙이 거칠어 사람이 판단할 몫을 남긴다).
- 재생성 후에도 TC가 없는 요구사항이 남으면 status="partial".
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from .config import AppConfig
from .excel import export_workbook
from .llm.base import LLMClient, LLMError, estimate_tokens
from .parsing import DocumentError, load_document, split_for_context
from .language import Language, detect_language, language_problem
from .prompts import (
    EXTRACT_SYSTEM,
    extract_system,
    extract_user_prompt,
    generate_system,
    generate_user_prompt,
    regenerate_user_prompt,
)
from .schemas import (
    LLMCallRecord,
    Requirement,
    RunIssue,
    TestCase,
    make_tc_id,
    normalize_req_id,
)
from .validation import check_coverage, find_duplicates, invented_numbers, requirement_headings, requirement_texts

log = logging.getLogger(__name__)

Status = Literal["running", "ok", "partial", "failed"]
PROMPT_MARGIN_TOKENS = 200


class PipelineState(TypedDict, total=False):
    input_path: str
    output_path: Optional[str]
    text: str
    language: Language
    chunks: list[str]
    requirements: list[Requirement]
    test_cases: list[TestCase]
    issues: list[RunIssue]
    llm_calls: list[LLMCallRecord]
    status: Status
    regen_round: int
    regen_targets: Optional[dict[str, list[str]]]  # None이면 첫 생성 (모든 testable 요구사항)
    regen_invented: dict[str, list[str]]  # 요구사항 ID -> 근거 없는 숫자로 빠진 TC ("제목: 30, 10")
    seq_counter: dict[str, int]
    validation_rounds: list[dict[str, Any]]
    started_at: float
    elapsed_s: float


def chunk_char_budget(config: AppConfig) -> int:
    llm = config.llm
    system_tokens = max(estimate_tokens(p, llm.chars_per_token) for p in EXTRACT_SYSTEM.values())
    tokens = llm.num_ctx - llm.reserve_output_tokens - system_tokens - PROMPT_MARGIN_TOKENS
    if tokens <= 0:
        raise ValueError("num_ctx가 너무 작아 문서를 넣을 공간이 없습니다")
    return int(tokens * llm.chars_per_token)


def _call(llm: LLMClient, task: str, target: str, system: str, user: str,
          calls: list[LLMCallRecord], label: str | None = None, round_no: int = 0):
    label = label or target
    log.info("[%s] %s 요청 중...", task, label)
    started = time.perf_counter()
    try:
        resp = llm.complete_json(task, system, user)
    except LLMError as exc:
        elapsed = time.perf_counter() - started
        calls.append(LLMCallRecord(task=task, target=target, ok=False, attempts=exc.attempts,
                                   elapsed_s=elapsed, round=round_no))
        log.warning("[%s] %s 실패 (%.1f초, %d회 시도): %s", task, label, elapsed, exc.attempts,
                    exc.last_error or exc)
        raise
    elapsed = time.perf_counter() - started
    calls.append(LLMCallRecord(task=task, target=target, ok=True, attempts=resp.attempts,
                               elapsed_s=elapsed, round=round_no))
    log.info("[%s] %s 완료 (%.1f초, %d회 시도)", task, label, elapsed, resp.attempts)
    return resp


def _validation_summary(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:3])


def build_graph(config: AppConfig, llm: LLMClient):
    max_chars = chunk_char_budget(config)

    def load(state: PipelineState) -> dict[str, Any]:
        try:
            text = load_document(state["input_path"])
        except DocumentError as exc:
            return {"status": "failed",
                    "issues": [RunIssue(stage="load", kind="io_error", message=str(exc))]}
        chunks = split_for_context(text, max_chars)
        language = detect_language(text)
        log.info("문서 로딩: %d자, 언어 %s, %d개 청크로 분할 (청크당 최대 %d자)",
                 len(text), language, len(chunks), max_chars)
        return {"text": text, "chunks": chunks, "language": language}

    def extract(state: PipelineState) -> dict[str, Any]:
        issues = list(state.get("issues", []))
        calls = list(state.get("llm_calls", []))
        chunks = state["chunks"]
        system = extract_system(state["language"])
        found: list[Requirement] = []
        headings = requirement_headings(state.get("text", ""))
        failed_chunks = 0
        schema_errors = 0

        def parse_items(items: list[Any], target: str) -> int:
            """응답의 요구사항 항목을 검증해 found에 넣고, 스키마 오류 수를 돌려준다."""
            errors = 0
            for item in items:
                if not isinstance(item, dict):
                    errors += 1
                    issues.append(RunIssue(stage="extract", target=target, kind="schema_error",
                                           message=f"요구사항 항목이 객체가 아닙니다: {item!r:.80}"))
                    continue
                item = dict(item)
                item["id"] = normalize_req_id(item.get("id")) or "TMP-9999"
                repaired = _fill_missing_title(item, headings)
                if repaired:
                    issues.append(RunIssue(stage="extract", target=item["id"], kind="schema_repaired",
                                           message=repaired))
                try:
                    found.append(Requirement.model_validate(item))
                except ValidationError as exc:
                    errors += 1
                    label = item["id"] if item["id"] != "TMP-9999" else str(item.get("title", ""))[:30]
                    issues.append(RunIssue(stage="extract", target=target, kind="schema_error",
                                           message=f"{label}: {_validation_summary(exc)}"))
            return errors

        for i, chunk in enumerate(chunks, 1):
            target = f"chunk {i}/{len(chunks)}"
            try:
                resp = _call(llm, "extract", target, system,
                             extract_user_prompt(chunk, i, len(chunks)), calls)
            except LLMError as exc:
                failed_chunks += 1
                issues.append(RunIssue(stage="extract", target=target, kind="llm_error", message=str(exc)))
                continue

            items = resp.data.get("requirements")
            if not isinstance(items, list):
                failed_chunks += 1
                issues.append(RunIssue(stage="extract", target=target, kind="schema_error",
                                       message="응답에 requirements 목록이 없습니다"))
                continue
            schema_errors += parse_items(items, target)

        # 문서 제목 줄에 ID가 있는데 추출 결과에 없으면, 그 요구사항 블록만 다시 보낸다.
        # (gemma4:12b가 주차 정산 샘플의 마지막 요구사항 REQ-014를 6회 중 3회 놓침)
        still_missing: list[str] = []
        if config.pipeline.recover_missing_requirements and headings and failed_chunks < len(chunks):
            got = {r.id for r in found}
            missing = [rid for rid in headings if rid not in got]
            if missing:
                blocks = requirement_texts(state.get("text", ""))
                excerpt = "\n\n".join(blocks[rid].strip() for rid in missing if rid in blocks)
                target = "누락 " + ", ".join(missing)
                log.info("[extract] 문서 제목 줄에 있는데 추출되지 않은 요구사항 %d개를 다시 추출합니다: %s",
                         len(missing), ", ".join(missing))
                try:
                    resp = _call(llm, "extract", target, system, extract_user_prompt(excerpt, 1, 1), calls)
                    items = resp.data.get("requirements")
                    if isinstance(items, list):
                        schema_errors += parse_items(items, target)
                    else:
                        schema_errors += 1
                        issues.append(RunIssue(stage="extract", target=target, kind="schema_error",
                                               message="응답에 requirements 목록이 없습니다"))
                except LLMError as exc:
                    issues.append(RunIssue(stage="extract", target=target, kind="llm_error", message=str(exc)))
                got = {r.id for r in found}
                recovered = [rid for rid in missing if rid in got]
                still_missing = [rid for rid in missing if rid not in got]
                if recovered:
                    issues.append(RunIssue(stage="extract", target=", ".join(recovered), kind="extract_recovered",
                                           message="첫 추출에서 빠져 해당 블록만 다시 보내 추출했습니다"))
                if still_missing:
                    issues.append(RunIssue(stage="extract", target=", ".join(still_missing), kind="extract_missing",
                                           message="문서 제목 줄에 있지만 다시 보내도 추출되지 않았습니다"))

        if failed_chunks == len(chunks):
            issues.append(RunIssue(stage="extract", kind="llm_error",
                                   message="모든 청크에서 요구사항 추출에 실패했습니다"))
            return {"status": "failed", "issues": issues, "llm_calls": calls}

        requirements = _assign_ids(found, issues)
        if not requirements:
            issues.append(RunIssue(stage="extract", kind="schema_error",
                                   message="추출된 요구사항이 없습니다"))
            return {"status": "failed", "issues": issues, "llm_calls": calls, "requirements": []}

        status: Status = "partial" if failed_chunks or schema_errors or still_missing else "running"
        return {"requirements": requirements, "issues": issues, "llm_calls": calls, "status": status}

    def generate(state: PipelineState) -> dict[str, Any]:
        issues = list(state.get("issues", []))
        calls = list(state.get("llm_calls", []))
        test_cases = list(state.get("test_cases", []))
        seq_counter = dict(state.get("seq_counter", {}))
        language = state["language"]
        system = generate_system(language)
        round_no = state.get("regen_round", 0)
        targets = state.get("regen_targets")
        stage = "generate" if targets is None else "regenerate"

        if targets is None:
            todo = []
            for req in state["requirements"]:
                if req.testable:
                    todo.append(req)
                else:
                    issues.append(RunIssue(stage="generate", target=req.id, kind="skipped",
                                           message=f"모호한 요구사항이라 TC를 만들지 않았습니다: {req.ambiguity}"))
        else:
            todo = [r for r in state["requirements"] if r.id in targets]
            log.info("재생성 %d회차: %d개 요구사항 (%s)", round_no, len(todo), ", ".join(r.id for r in todo))

        for n, req in enumerate(todo, 1):
            prefix = "" if targets is None else f"재생성 {round_no}회차 "
            label = f"{prefix}{req.id} ({n}/{len(todo)})"
            if targets is None:
                user = generate_user_prompt(req)
            else:
                existing = [tc.title for tc in test_cases if req.id in tc.req_ids]
                user = regenerate_user_prompt(req, language, targets[req.id], existing,
                                              invented=state.get("regen_invented", {}).get(req.id))
            try:
                resp = _call(llm, "generate", req.id, system, user, calls, label=label, round_no=round_no)
            except LLMError as exc:
                issues.append(RunIssue(stage=stage, target=req.id, kind="llm_error", message=str(exc)))
                continue

            items = resp.data.get("test_cases")
            if not isinstance(items, list) or not items:
                issues.append(RunIssue(stage=stage, target=req.id, kind="schema_error",
                                       message="응답에 test_cases 목록이 없거나 비어 있습니다"))
                continue

            for item in items:
                if not isinstance(item, dict):
                    issues.append(RunIssue(stage=stage, target=req.id, kind="schema_error",
                                           message="TC 항목이 객체가 아닙니다"))
                    continue
                seq = seq_counter.get(req.id, 0) + 1
                if seq > 99:
                    break
                data = {**item, "tc_id": make_tc_id(req.id, seq), "req_ids": [req.id]}
                data.setdefault("priority", req.priority.value)
                try:
                    tc = TestCase.model_validate(data)
                except ValidationError as exc:
                    issues.append(RunIssue(stage=stage, target=req.id, kind="schema_error",
                                           message=_validation_summary(exc)))
                    continue
                text = " ".join([tc.title, tc.preconditions, *tc.steps, tc.expected_result])
                problem = language_problem(text, language)
                if problem:
                    issues.append(RunIssue(stage=stage, target=req.id, kind="language_error",
                                           message=f"{problem} (제목: {tc.title[:40]})"))
                    continue
                seq_counter[req.id] = seq
                test_cases.append(tc)

        return {"test_cases": test_cases, "issues": issues, "llm_calls": calls,
                "seq_counter": seq_counter}

    def validate(state: PipelineState) -> dict[str, Any]:
        issues = list(state.get("issues", []))
        round_no = state.get("regen_round", 0)
        pipeline = config.pipeline

        dups = find_duplicates(state.get("test_cases", []), pipeline.duplicate_similarity)
        removed = {id(d.removed) for d in dups}
        for d in dups:
            issues.append(RunIssue(stage="validate", target=d.removed.tc_id, kind="duplicate",
                                   message=f"{d.kept.tc_id}와 유사도 {d.score:.2f}로 중복이라 제외했습니다"))
        test_cases = [tc for tc in state.get("test_cases", []) if id(tc) not in removed]

        invented = _find_invented(state, test_cases) if pipeline.check_invented_numbers else {}
        can_regen = round_no < pipeline.max_regen_rounds
        regen_invented: dict[str, list[str]] = {}
        if invented and can_regen:
            # 재생성 기회가 남았으면 빼고 다시 만들게 한다. 커버리지는 뺀 뒤 기준으로 계산한다.
            for tc in test_cases:
                if id(tc) in invented:
                    nums = ", ".join(f"{n:g}" for n in invented[id(tc)])
                    regen_invented.setdefault(tc.req_ids[0], []).append(f"{tc.title}: {nums}")
                    issues.append(RunIssue(stage="validate", target=tc.tc_id, kind="invented_number",
                                           message=f"요구사항에 없는 숫자({nums})라 빼고 다시 생성합니다"))
            test_cases = [tc for tc in test_cases if id(tc) not in invented]

        report = check_coverage(state["requirements"], test_cases)
        summary = {
            "round": round_no,
            "tc_count": len(test_cases),
            "duplicates_removed": len(dups),
            "invented_numbers": len(invented),
            "coverage": round(report.ratio, 3),
            "gaps": {g.req_id: g.reason for g in report.gaps},
            "type_counts": report.type_counts,
        }
        rounds = list(state.get("validation_rounds", [])) + [summary]
        log.info("검증 %d회차: TC %d개, 중복 제거 %d개, 근거 없는 숫자 %d개, 커버리지 %.0f%%, 보완 필요 %d개",
                 round_no, len(test_cases), len(dups), len(invented), report.ratio * 100, len(report.gaps))

        needs_regen = bool(regen_invented) or bool(report.gaps) and (
            report.ratio < pipeline.min_coverage or any(g.reason == "no_negative" for g in report.gaps)
        )
        if needs_regen and can_regen:
            targets: dict[str, list[str]] = {}
            for g in report.gaps:
                targets.setdefault(g.req_id, []).append(g.reason)
            for rid in regen_invented:
                targets.setdefault(rid, []).append("invented_number")
            return {"test_cases": test_cases, "issues": issues, "validation_rounds": rounds,
                    "regen_targets": targets, "regen_round": round_no + 1, "regen_invented": regen_invented}

        # 최종 판정
        for g in report.gaps:
            kind = "coverage_gap" if g.reason == "no_tc" else "coverage_warning"
            issues.append(RunIssue(stage="validate", target=g.req_id, kind=kind,
                                   message=f"재생성 {round_no}회 후에도 {g.message}"))
        for tc in test_cases:
            if id(tc) in invented:
                nums = ", ".join(f"{n:g}" for n in invented[id(tc)])
                issues.append(RunIssue(stage="validate", target=tc.tc_id, kind="invented_number_warning",
                                       message=f"요구사항에 없는 숫자({nums})가 있습니다. 확인이 필요합니다"))
        status: Status = "partial" if (
            state.get("status") == "partial" or any(g.reason == "no_tc" for g in report.gaps)
        ) else "ok"
        return {"test_cases": test_cases, "issues": issues, "validation_rounds": rounds,
                "regen_targets": None, "regen_invented": {}, "status": status}

    def after_validate(state: PipelineState) -> str:
        return "regenerate" if state.get("regen_targets") else "export"

    def export(state: PipelineState) -> dict[str, Any]:
        elapsed = time.perf_counter() - state.get("started_at", time.perf_counter())
        out = state.get("output_path")
        if not out:
            return {"elapsed_s": elapsed}
        try:
            export_workbook(
                Path(out),
                requirements=state.get("requirements", []),
                test_cases=state.get("test_cases", []),
                issues=state.get("issues", []),
                meta={
                    "입력 파일": state["input_path"],
                    "LLM": f"{config.llm.provider} / {config.llm.model if config.llm.provider != 'mock' else 'mock'}",
                    "상태": state.get("status", ""),
                    "소요 시간(초)": round(elapsed, 2),
                    **_validation_meta(state),
                },
            )
        except OSError as exc:
            issues = list(state.get("issues", []))
            issues.append(RunIssue(stage="export", target=str(out), kind="io_error", message=str(exc)))
            return {"status": "failed", "issues": issues, "elapsed_s": elapsed}
        return {"elapsed_s": elapsed}

    def stop_if_failed(state: PipelineState) -> str:
        return "end" if state.get("status") == "failed" else "next"

    g = StateGraph(PipelineState)
    g.add_node("load", load)
    g.add_node("extract", extract)
    g.add_node("generate", generate)
    g.add_node("validate", validate)
    g.add_node("export", export)
    g.add_edge(START, "load")
    g.add_conditional_edges("load", stop_if_failed, {"next": "extract", "end": END})
    g.add_conditional_edges("extract", stop_if_failed, {"next": "generate", "end": END})
    g.add_edge("generate", "validate")
    g.add_conditional_edges("validate", after_validate, {"regenerate": "generate", "export": "export"})
    g.add_edge("export", END)
    return g.compile()


def _find_invented(state: PipelineState, test_cases: list[TestCase]) -> dict[int, list[float]]:
    """id(tc) -> 근거 없는 숫자. 원문 요구사항 블록과 추출된 설명을 함께 근거로 본다."""
    blocks = requirement_texts(state.get("text", ""))
    reqs = {r.id: r for r in state.get("requirements", [])}
    found: dict[int, list[float]] = {}
    for tc in test_cases:
        basis = []
        for rid in tc.req_ids:
            req = reqs.get(rid)
            basis.append(blocks.get(rid, ""))
            if req:
                basis.append(f"{req.title}\n{req.description}")
        extra = invented_numbers(tc, "\n".join(basis))
        if extra:
            found[id(tc)] = extra
    return found


def _validation_meta(state: PipelineState) -> dict[str, Any]:
    rounds = state.get("validation_rounds", [])
    if not rounds:
        return {}
    first, last = rounds[0], rounds[-1]
    return {
        "재생성 횟수": last["round"],
        "중복 제거(누적)": sum(r["duplicates_removed"] for r in rounds),
        "근거 없는 숫자 TC(첫 생성 → 최종)": f"{first.get('invented_numbers', 0)} → {last.get('invented_numbers', 0)}",
        "커버리지(첫 생성 → 최종)": f"{first['coverage']:.0%} → {last['coverage']:.0%}",
        "TC 유형": ", ".join(f"{k} {v}" for k, v in last["type_counts"].items()),
    }


_TITLE_ALIASES = ("name", "requirement_name", "heading", "summary", "제목", "요구사항명")


def _fill_missing_title(item: dict[str, Any], headings: dict[str, str]) -> str:
    """모델이 title을 빠뜨리면 같은 키의 다른 이름 → 문서 제목 줄 → 설명 앞부분 순으로 채운다.

    qwen3.5:9b가 주차 정산 샘플에서 REQ-002부터 title을 빼고 보내 13개가 버려진 일이 있었다.
    채운 경우에는 RunLog에 남겨, 모델 출력이 아니라 코드가 채웠다는 것을 보이게 한다.
    """
    if str(item.get("title") or "").strip():
        return ""
    keys = ", ".join(sorted(item))
    for key in _TITLE_ALIASES:
        if str(item.get(key) or "").strip():
            item["title"] = str(item[key]).strip()
            return f"title이 없어 '{key}' 값으로 채웠습니다 (응답 키: {keys})"
    if item.get("id") in headings:
        item["title"] = headings[item["id"]]
        return f"title이 없어 문서 제목 줄로 채웠습니다 (응답 키: {keys})"
    desc = str(item.get("description") or "").strip()
    if desc:
        item["title"] = desc[:40]
        return f"title이 없어 설명 앞부분으로 채웠습니다 (응답 키: {keys})"
    return ""


def _assign_ids(found: list[Requirement], issues: list[RunIssue]) -> list[Requirement]:
    """ID가 없는 요구사항에 REQ-nn을 붙이고, 같은 ID가 겹치면 처음 것만 남긴다."""
    result: list[Requirement] = []
    seen: set[str] = set()
    next_num = 1
    for req in found:
        if req.id == "TMP-9999":
            while f"REQ-{next_num:02d}" in seen or any(r.id == f"REQ-{next_num:02d}" for r in found):
                next_num += 1
            req = req.model_copy(update={"id": f"REQ-{next_num:02d}"})
        if req.id in seen:
            issues.append(RunIssue(stage="extract", target=req.id, kind="duplicate",
                                   message=f"같은 ID의 요구사항이 다시 추출되어 제외했습니다: {req.title}"))
            continue
        seen.add(req.id)
        result.append(req)
    return result


def run_pipeline(
    config: AppConfig,
    llm: LLMClient,
    input_path: str | Path,
    output_path: str | Path | None = None,
) -> PipelineState:
    graph = build_graph(config, llm)
    initial: PipelineState = {
        "input_path": str(input_path),
        "output_path": str(output_path) if output_path else None,
        "issues": [],
        "llm_calls": [],
        "requirements": [],
        "test_cases": [],
        "status": "running",
        "regen_round": 0,
        "regen_targets": None,
        "regen_invented": {},
        "seq_counter": {},
        "validation_rounds": [],
        "started_at": time.perf_counter(),
    }
    final = graph.invoke(initial)
    final["elapsed_s"] = time.perf_counter() - initial["started_at"]
    return final
