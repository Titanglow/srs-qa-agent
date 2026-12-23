"""Mock 모드로 채점 정답이 있는 샘플을 모두 돌리고 채점 결과를 마크다운 표로 출력한다.

CI에서 GitHub Actions 실행 요약(GITHUB_STEP_SUMMARY)에 붙인다. 기준선 검사는
tests/test_grading_regression.py가 하고, 이 스크립트는 보기용이다.

    python scripts/mock_grade_summary.py
"""

import logging
import sys
import tempfile
from pathlib import Path

import yaml

from srs_qa_agent.config import AppConfig
from srs_qa_agent.grading import grade, load_truth
from srs_qa_agent.graph import run_pipeline
from srs_qa_agent.llm import create_llm

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    logging.disable(logging.INFO)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cfg = AppConfig()
    print("### Mock 모드 채점 (규칙 기반, LLM 없음)\n")
    print("| 문서 | 상태 | 요구사항 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자가 있는 TC |")
    print("|---|---|---|---|---|---|")
    with tempfile.TemporaryDirectory() as tmp:
        for truth in sorted((ROOT / "data" / "eval").glob("*.yaml")):
            doc = ROOT / yaml.safe_load(truth.read_text(encoding="utf-8"))["document"]
            state = run_pipeline(cfg, create_llm(cfg.llm), doc, Path(tmp) / f"{truth.stem}.xlsx")
            r = grade(state["test_cases"], load_truth(truth), doc.read_text(encoding="utf-8"))
            print(f"| {truth.stem} | {state['status']} | {len(state['requirements'])} "
                  f"| {r.points_covered}/{r.points_total} | {r.hard_covered}/{r.hard_total} "
                  f"| {r.tc_with_invented_number}/{r.tc_total} |")
    print("\nMock은 요구사항 문장을 옮기기만 하는 TC를 만들어서 심화 포인트가 거의 0입니다. "
          "실제 모델 결과는 README와 docs/benchmark/results.md에 있습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
