"""Allure 보고서용 기능 분류. allure-pytest가 없으면 아무것도 하지 않는다."""

FEATURES = {
    "test_validation": "검증 규칙 (중복·커버리지·근거 없는 숫자)",
    "test_regeneration": "재생성 분기와 추출 누락 보완",
    "test_pipeline": "파이프라인 흐름",
    "test_llm": "LLM 호출 (재시도·타임아웃·응답 잘림)",
    "test_parsing": "LLM 응답 파싱",
    "test_schemas": "스키마와 표기 정규화",
    "test_language": "언어 검사",
    "test_grading": "자동 채점",
    "test_grading_regression": "채점 회귀 (Mock 기준선)",
    "test_benchmark": "벤치마크",
    "test_samples": "샘플 문서",
    "test_docx": "docx 입력",
    "test_pure_converter": "PURE 데이터셋 변환",
    "test_config": "설정",
    "test_streamlit_app": "Streamlit 화면",
}


def pytest_collection_modifyitems(items):
    try:
        import allure
    except ImportError:
        return
    for item in items:
        feature = FEATURES.get(item.module.__name__.rsplit(".", 1)[-1])
        if feature:
            item.add_marker(allure.feature(feature))
