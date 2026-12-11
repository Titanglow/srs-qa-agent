"""SRS QA Agent 데모 화면.

실행: streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import httpx
import pandas as pd
import streamlit as st

from srs_qa_agent.config import load_config
from srs_qa_agent.graph import run_pipeline
from srs_qa_agent.llm import create_llm
from srs_qa_agent.schemas import TC_EXCEL_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = sorted(p for p in (ROOT / "data" / "samples").rglob("*") if p.suffix in {".md", ".docx"})

st.set_page_config(page_title="SRS QA Agent", layout="wide")


@st.cache_data(ttl=30)
def ollama_models(base_url: str) -> list[str]:
    try:
        resp = httpx.get(f"{base_url}/api/tags", timeout=3)
        resp.raise_for_status()
        return sorted(m["name"] for m in resp.json().get("models", []))
    except (httpx.HTTPError, ValueError, KeyError):
        return []


class StreamlitLogHandler(logging.Handler):
    """파이프라인 진행 로그를 화면에 실시간으로 쌓는다."""

    def __init__(self, placeholder) -> None:
        super().__init__(level=logging.INFO)
        self.placeholder = placeholder
        self.lines: list[str] = []
        self.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))
        self.placeholder.code("\n".join(self.lines[-15:]), language=None)


# ---------------- 사이드바: 설정 ----------------
base = load_config()
with st.sidebar:
    st.header("설정")
    provider = st.radio("LLM", ["mock", "ollama"], horizontal=True,
                        help="mock: GPU 없이 흐름만 확인 / ollama: 로컬 모델 실행")
    model = base.llm.model
    if provider == "ollama":
        models = ollama_models(base.llm.base_url)
        if models:
            default = models.index(model) if model in models else 0
            model = st.selectbox("모델", models, index=default)
        else:
            st.warning(f"Ollama({base.llm.base_url})에 연결할 수 없습니다. Ollama가 실행 중인지 확인하세요.")
            model = st.text_input("모델 이름", model)
    num_ctx = st.select_slider("num_ctx", [4096, 8192, 16384, 32768], value=base.llm.num_ctx)
    max_rounds = st.slider("최대 재생성 횟수", 0, 3, base.pipeline.max_regen_rounds)
    dup = st.slider("중복 판정 유사도", 0.70, 1.00, base.pipeline.duplicate_similarity, 0.01)

config = base.model_copy(update={
    "llm": base.llm.model_copy(update={"provider": provider, "model": model, "num_ctx": num_ctx}),
    "pipeline": base.pipeline.model_copy(update={"max_regen_rounds": max_rounds,
                                                  "duplicate_similarity": dup}),
})

# ---------------- 본문: 입력 ----------------
st.title("SRS QA Agent")
st.caption("요구사항 명세서 → 요구사항 추출 → TC 생성 → 중복·커버리지 검증 → 재생성 → 엑셀")

col_up, col_sample = st.columns(2)
uploaded = col_up.file_uploader("SRS 문서 업로드 (.md, .txt, .docx)", type=["md", "txt", "docx"])
sample = col_sample.selectbox("또는 샘플 선택", ["(선택 안 함)"] + [p.relative_to(ROOT).as_posix() for p in SAMPLES])

if st.button("TC 생성", type="primary", disabled=not uploaded and sample == "(선택 안 함)"):
    tmpdir = Path(tempfile.mkdtemp(prefix="srsqa_"))
    if uploaded:
        input_path = tmpdir / uploaded.name
        input_path.write_bytes(uploaded.getvalue())
    else:
        input_path = ROOT / sample
    output_path = tmpdir / f"{input_path.stem}_tc.xlsx"

    pkg_logger = logging.getLogger("srs_qa_agent")
    pkg_logger.setLevel(logging.INFO)
    with st.status("실행 중...", expanded=True) as status_box:
        handler = StreamlitLogHandler(st.empty())
        pkg_logger.addHandler(handler)
        try:
            state = run_pipeline(config, create_llm(config.llm), input_path, output_path)
        finally:
            pkg_logger.removeHandler(handler)
        label = {"ok": "완료", "partial": "일부 실패 (RunLog 확인)", "failed": "실패"}[state["status"]]
        status_box.update(label=f"{label} · {state.get('elapsed_s', 0):.1f}초",
                          state="error" if state["status"] == "failed" else "complete",
                          expanded=state["status"] == "failed")
    st.session_state["result"] = {"state": state, "output": output_path, "name": input_path.stem}

# ---------------- 결과 ----------------
result = st.session_state.get("result")
if result:
    state = result["state"]
    rounds = state.get("validation_rounds", [])
    calls = state.get("llm_calls", [])

    m = st.columns(6)
    m[0].metric("상태", state["status"])
    m[1].metric("요구사항", len(state.get("requirements", [])))
    m[2].metric("TC", len(state.get("test_cases", [])))
    if rounds:
        m[3].metric("커버리지", f"{rounds[-1]['coverage']:.0%}",
                    delta=f"{(rounds[-1]['coverage'] - rounds[0]['coverage']) * 100:+.0f}%p"
                    if len(rounds) > 1 else None)
        m[4].metric("재생성 / 중복 제거", f"{rounds[-1]['round']} / {sum(r['duplicates_removed'] for r in rounds)}")
    m[5].metric("LLM 호출 (실패)", f"{len(calls)} ({sum(not c.ok for c in calls)})")

    tab_tc, tab_req, tab_log = st.tabs(["테스트케이스", "요구사항", "실행 로그"])
    with tab_tc:
        rows = [tc.to_excel_row() for tc in state.get("test_cases", [])]
        st.dataframe(pd.DataFrame(rows, columns=[h for _, h in TC_EXCEL_COLUMNS]),
                     use_container_width=True, hide_index=True)
    with tab_req:
        reqs = [{"ID": r.id, "제목": r.title, "설명": r.description, "유형": r.type.value,
                 "우선순위": r.priority.value, "테스트 가능": "Y" if r.testable else "N",
                 "모호한 이유": r.ambiguity} for r in state.get("requirements", [])]
        st.dataframe(pd.DataFrame(reqs), use_container_width=True, hide_index=True)
    with tab_log:
        issues = [i.model_dump() for i in state.get("issues", [])]
        if issues:
            st.dataframe(pd.DataFrame(issues), use_container_width=True, hide_index=True)
        else:
            st.success("문제 없음")
        if rounds:
            st.subheader("검증 회차")
            st.dataframe(pd.DataFrame([{k: v for k, v in r.items() if k != "type_counts"} | r["type_counts"]
                                       for r in rounds]), use_container_width=True, hide_index=True)

    if Path(result["output"]).exists():
        st.download_button("엑셀 다운로드", Path(result["output"]).read_bytes(),
                           file_name=f"{result['name']}_tc.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
