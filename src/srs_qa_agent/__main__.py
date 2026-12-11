"""CLI: python -m srs_qa_agent <SRS 파일> [-o 결과.xlsx]"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter
from pathlib import Path

from .config import load_config
from .graph import run_pipeline
from .llm import create_llm


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="srs_qa_agent", description="SRS에서 테스트케이스를 생성합니다")
    parser.add_argument("input", help="SRS 문서 (.md / .txt)")
    parser.add_argument("-o", "--output", help="결과 엑셀 경로 (기본: outputs/<입력이름>_tc.xlsx)")
    parser.add_argument("-c", "--config", help="추가 설정 YAML (기본: config/default.yaml)")
    parser.add_argument("-q", "--quiet", action="store_true", help="진행 상황 출력 끄기")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="%(asctime)s %(message)s",
        datefmt="%H:%M:%S",
    )
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    config = load_config(args.config)
    output = args.output or str(Path("outputs") / f"{Path(args.input).stem}_tc.xlsx")
    llm = create_llm(config.llm)
    model = "mock" if config.llm.provider == "mock" else config.llm.model
    print(f"입력: {args.input}  |  LLM: {config.llm.provider} / {model}  |  "
          f"num_ctx {config.llm.num_ctx}, 타임아웃 {config.llm.timeout_s:.0f}초, 재시도 {config.llm.max_retries}회")

    try:
        state = run_pipeline(config, llm, args.input, output)
    except KeyboardInterrupt:
        print("중단됨: Ctrl+C 로 실행을 멈췄습니다. 엑셀은 만들지 않았습니다.")
        return 130
    finally:
        close = getattr(llm, "close", None)
        if close:
            close()

    status = state.get("status")
    calls = state.get("llm_calls", [])
    print(f"상태: {status}")
    print(f"요구사항: {len(state.get('requirements', []))}개, TC: {len(state.get('test_cases', []))}개")
    print(f"LLM 호출: {len(calls)}회 (실패 {sum(not c.ok for c in calls)}회), "
          f"소요 {state.get('elapsed_s', 0):.1f}초")
    rounds = state.get("validation_rounds", [])
    if rounds:
        print(f"검증: 재생성 {rounds[-1]['round']}회, 중복 제거 {sum(r['duplicates_removed'] for r in rounds)}개, "
              f"커버리지 {rounds[0]['coverage']:.0%} → {rounds[-1]['coverage']:.0%}, "
              f"유형 " + ", ".join(f"{k} {v}" for k, v in rounds[-1]["type_counts"].items()))
    issues = state.get("issues", [])
    if issues:
        counts = Counter(f"{i.stage}/{i.kind}" for i in issues)
        print("문제: " + ", ".join(f"{k} {v}건" for k, v in counts.items()))
        for i in issues[:5]:
            print(f"  - [{i.stage}] {i.target} {i.kind}: {i.message[:300]}")
    if status != "failed":
        print(f"엑셀: {output}")
    return 1 if status == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
