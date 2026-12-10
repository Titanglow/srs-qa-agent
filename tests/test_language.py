import pytest

from srs_qa_agent.config import AppConfig
from srs_qa_agent.graph import run_pipeline
from srs_qa_agent.language import detect_language, language_problem
from srs_qa_agent.llm import MockLLM
from srs_qa_agent.prompts import EXTRACT_SYSTEM_KO, GENERATE_SYSTEM_KO


@pytest.mark.parametrize("text,expected", [
    ("# 요구사항\n회원은 로그인할 수 있어야 한다. TLS 1.2 사용", "ko"),
    ("The system shall lock the account after 5 failures.", "en"),
    ("", "en"),
])
def test_detect_language(text, expected):
    assert detect_language(text) == expected


@pytest.mark.parametrize("text,bad", [
    ("회원 로그인 성공 확인", False),
    ("TLS 1.2 이상으로 암호화되는지 확인", False),       # 기술 용어 영어는 허용
    ("搜索长度超过50个字符的标题", True),                  # 중국어 (실제 qwen2.5:7b 출력)
    ("TLS 1.2 이상 사용 확인 应用环境已安装", True),        # 한국어 + 중국어 혼합
    ("Screen Reader Accessibility - Normal Flow", True),  # 한국어 문서에 영어 문장만
])
def test_language_problem_korean(text, bad):
    assert (language_problem(text, "ko") is not None) == bad


KO_DOC = "# 도서 검색\n\n#### FR-02 도서 검색\n- 설명: 검색어는 2자 이상 50자 이하여야 한다.\n"
KO_TC = {"title": "검색어 2자 검색", "steps": ["2자 검색어 입력"], "expected_result": "결과 표시"}
ZH_TC = {"title": "搜索长度为1个字符的标题", "steps": ["输入1个字符"], "expected_result": "系统提示"}


def test_korean_document_uses_korean_prompts_and_rejects_chinese(tmp_path):
    doc = tmp_path / "ko.md"
    doc.write_text(KO_DOC, encoding="utf-8")
    llm = MockLLM({
        "extract": {"requirements": [{"id": "FR-02", "title": "도서 검색", "description": "2~50자"}]},
        "generate": {"test_cases": [KO_TC, ZH_TC]},
    })
    state = run_pipeline(AppConfig(), llm, doc)

    assert state["language"] == "ko"
    assert llm.calls[0][1] == EXTRACT_SYSTEM_KO
    assert llm.calls[1][1] == GENERATE_SYSTEM_KO
    assert [tc.title for tc in state["test_cases"]] == ["검색어 2자 검색"]
    assert state["test_cases"][0].tc_id == "TC-FR-02-01"
    assert any(i.kind == "language_error" for i in state["issues"])


def test_all_chinese_output_makes_run_partial(tmp_path):
    doc = tmp_path / "ko.md"
    doc.write_text(KO_DOC, encoding="utf-8")
    llm = MockLLM({
        "extract": {"requirements": [{"id": "FR-02", "title": "도서 검색", "description": "2~50자"}]},
        "generate": {"test_cases": [ZH_TC]},
    })
    state = run_pipeline(AppConfig(), llm, doc)
    assert state["test_cases"] == []
    assert state["status"] == "partial"
