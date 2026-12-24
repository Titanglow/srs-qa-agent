from srs_qa_agent.schemas import Requirement, TestCase
from srs_qa_agent.validation import check_coverage, find_duplicates, similarity


def tc(tc_id, req="FR-10", title="t", steps=("로그인한다",), expected="안내한다", ttype="positive", pre=""):
    return TestCase(tc_id=tc_id, req_ids=[req], title=title, steps=list(steps),
                    expected_result=expected, test_type=ttype, preconditions=pre)


def test_identical_body_with_different_title_is_duplicate():
    # 실제 qwen2.5:7b 출력: FR-10의 제목만 다르고 절차·기대결과가 같은 TC
    steps = ["회원이 로그인 시스템에 로그인한다.", "시스템이 대출 정지 상태를 확인하고, 정지 해제 예정일을 안내한다."]
    exp = "시스템이 정지 해제 예정일을 안내하고, 해당 날짜가 대출 정지 기간과 일치한다."
    a = tc("TC-FR-10-01", title="정지 해제 안내", steps=steps, expected=exp)
    b = tc("TC-FR-10-03", title="정지 기간 30일 이상", steps=steps, expected=exp)
    c = tc("TC-FR-10-02", title="해제일 지난 경우", steps=steps, expected="시스템이 정지 해제 예정일을 안내하지 않는다.")
    assert similarity(a, b) == 1.0
    dups = find_duplicates([a, c, b], threshold=0.95)
    assert [(d.removed.tc_id, d.kept.tc_id) for d in dups] == [("TC-FR-10-03", "TC-FR-10-01")]


def test_different_requirements_are_never_duplicates():
    a = tc("TC-FR-01-01", req="FR-01")
    b = tc("TC-FR-02-01", req="FR-02")
    assert find_duplicates([a, b], threshold=0.5) == []


def test_coverage_finds_missing_and_missing_negative():
    reqs = [
        Requirement(id="FR-01", title="a", description="a"),
        Requirement(id="FR-02", title="b", description="b"),
        Requirement(id="FR-03", title="c", description="c"),
        Requirement(id="NFR-01", title="d", description="d", type="non_functional"),
        Requirement(id="NFR-02", title="e", description="e", testable=False),
    ]
    tcs = [
        tc("TC-FR-01-01", req="FR-01"),
        tc("TC-FR-01-02", req="FR-01", ttype="negative"),
        tc("TC-FR-02-01", req="FR-02"),
        tc("TC-NFR-01-01", req="NFR-01", ttype="non_functional"),
    ]
    report = check_coverage(reqs, tcs)
    assert report.testable == 4
    assert report.covered == 3
    assert report.ratio == 0.75
    assert [(g.req_id, g.reason) for g in report.gaps] == [("FR-02", "no_negative"), ("FR-03", "no_tc")]
    assert report.type_counts["negative"] == 1


def test_boundary_values_are_not_duplicates():
    # 실제 출력: FR-08 "3일 전 알림"과 "1일 전 알림"은 숫자만 다르다
    a = tc("TC-FR-08-01", req="FR-08", steps=["시스템 날짜를 반납 예정일 3일 전으로 설정"], expected="푸시 알림을 보낸다")
    b = tc("TC-FR-08-03", req="FR-08", steps=["시스템 날짜를 반납 예정일 1일 전으로 설정"], expected="푸시 알림을 보낸다")
    c = tc("TC-FR-03-03", req="FR-03", steps=["'대출 가능' 도서 선택"], expected="표시된다")
    d = tc("TC-FR-03-05", req="FR-03", steps=["'대출 불가능' 도서 선택"], expected="표시된다")
    assert similarity(a, b) == 0.0
    assert similarity(c, d) == 0.0
    assert find_duplicates([a, b, c, d], threshold=0.9) == []


def test_inputs_that_differ_only_in_case_are_not_duplicates():
    # 대소문자를 구분하지 않는 검색을 확인하는 TC가 일반 검색 TC의 중복으로 지워지면 안 된다
    a = tc("TC-FR-02-01", req="FR-02", steps=["검색창에 'Python'을 입력한다"], expected="도서가 표시된다")
    b = tc("TC-FR-02-02", req="FR-02", steps=["검색창에 'python'을 입력한다"], expected="도서가 표시된다")
    c = tc("TC-FR-02-03", req="FR-02", steps=["API로 검색한다"], expected="도서가 표시된다")
    d = tc("TC-FR-02-04", req="FR-02", steps=["api로 검색한다"], expected="도서가 표시된다")
    assert similarity(a, b) == 0.0
    assert similarity(c, d) == 1.0  # 따옴표 밖의 문장은 전처럼 대소문자를 무시한다


def test_invented_numbers_ignore_ids_clock_times_and_decimal_boundaries():
    from srs_qa_agent.validation import invented_numbers

    def tc(text):
        return TestCase(tc_id="TC-NFR-02-01", req_ids=["NFR-02"], title=text, steps=["확인"],
                        expected_result="결과")

    tls = "#### NFR-02 보안\n- 설명: 모든 통신은 TLS 1.2 이상을 쓴다."
    assert invented_numbers(tc("TLS 1.1 요청은 거부된다"), tls) == []  # 소수 경계값
    assert invented_numbers(tc("NFR-02 기준 TLS 1.2 연결"), tls) == []  # 요구사항 ID
    assert invented_numbers(tc("2일 23시간 59분 후 확인, 23:59 마감"), "3일 이내 대출") == []
    assert invented_numbers(tc("TLS 1.2 연결이 3초 안에 된다"), tls) == [3.0]
    assert invented_numbers(tc("30일 이상 정지"), "정지 기간은 연체 일수와 같다") == [30.0]


def test_invented_numbers_read_thousands_and_skip_money():
    from srs_qa_agent.validation import invented_numbers

    def tc(text):
        return TestCase(tc_id="TC-FR-02-01", req_ids=["FR-02"], title=text, steps=["확인"], expected_result="결과")

    req = "#### FR-02 최소 주문 금액\n- 설명: 상품 금액이 15,000원 미만이면 주문할 수 없다. 장바구니는 최대 50종."
    assert invented_numbers(tc("상품 14,999원 주문 시 거부"), req) == []
    assert invented_numbers(tc("60,000원 주문에 70% 할인 42,000원"), req) == [70.0]  # 금액은 보지 않고 %는 본다
    assert invented_numbers(tc("상품 49종 담기"), req) == []  # 50종 → 1~50 순번
    assert invented_numbers(tc("상품 60종 담기"), req) == [60.0]
