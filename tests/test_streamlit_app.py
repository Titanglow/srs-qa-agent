"""Streamlit 화면 스모크 테스트 (streamlit이 설치된 경우에만)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_app_runs_mock_pipeline_on_sample():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception
    at.selectbox[0].select("data/samples/ko/library_loan_srs.md").run()
    at.button[0].click().run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["상태"] == "ok"
    assert metrics["요구사항"] == "14"
