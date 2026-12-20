# 샘플 데이터

이 저장소에는 회사 문서나 데이터를 넣지 않습니다. 아래 두 종류만 사용합니다.

## 1. 직접 만든 한국어 가상 SRS (`samples/ko/`)

| 파일 | 내용 | 요구사항 수 |
|---|---|---|
| `library_loan_srs.md` | 시립도서관 모바일 대출 서비스 | 기능 10, 비기능 4 |
| `meeting_room_srs.md` | 사내 회의실 예약 웹 서비스 | 기능 10, 비기능 4 |
| `meeting_room_srs.docx` | 위 문서의 Word 버전 (docx 입력 시연용, `scripts/md_to_docx.py`로 생성) | 기능 10, 비기능 4 |
| `parking_fee_srs.md` | 무인 주차 정산 시스템. `### REQ-001` 제목과 "시스템은 ~해야 한다" 문장·조건 목록 형식, 요금 계산처럼 숫자 조건이 겹치는 요구사항이 많음 | 14 (기능·비기능 구분 없음) |
| `grocery_order_srs.md` | 온라인 장보기 주문·결제. 쉼표가 들어간 금액, 퍼센트와 상한, 표로 적은 규칙 | 기능 10, 비기능 4 |

- IEEE 830 / ISO/IEC/IEEE 29148의 목차 구조를 참고해 작성했습니다. 표준 문서의 본문은 옮기지 않았습니다.
- 경계값(예: 검색어 2~50자, 예약 최대 3권, 예약 30분~4시간)을 일부러 넣어 경계값 TC 생성을 확인할 수 있게 했습니다.
- 뒤의 두 문서는 앞의 두 문서에 맞춰 프롬프트를 다듬었다는 지적에 답하기 위해, 형식과 성격을 일부러 다르게 만들었습니다.
- **검증 불가능한 요구사항을 일부러 섞었습니다.** `library_loan_srs.md`의 NFR-01("빠르게 표시"), `meeting_room_srs.md`의 NFR-03("사용하기 쉬워야"), `parking_fee_srs.md`의 REQ-013("항상 안정적으로"), `grocery_order_srs.md`의 NFR-03("직관적이어야")은 기준 수치가 없어 테스트할 수 없습니다. 에이전트가 이런 요구사항을 "모호함"으로 표시하는지 확인하는 용도입니다.

## 1-1. 영어판 (`samples/en/`)

| 파일 | 내용 | 요구사항 수 |
|---|---|---|
| `library_loan_srs_en.md` | `ko/library_loan_srs.md`를 영어로 옮긴 문서. 요구사항 ID와 수치(경계값)가 같음 | 기능 10, 비기능 4 |

같은 모델이 한국어 문서와 영어 문서에서 얼마나 다르게 동작하는지 비교하는 용도입니다. 수치가 같다는 것은 테스트로 확인합니다(`tests/test_grading.py`).

## 1-2. 채점 정답 (`eval/`)

샘플별로 "좋은 TC 세트라면 반드시 확인해야 할 테스트 포인트"를 적은 파일입니다. 포인트 가운데 요구사항 문장만으로는 맞출 수 없는 것(경계 밖 값, 원문에 없는 예외)은 채점 때 "심화 포인트"로 따로 집계합니다. 모든 정답 파일에 심화 포인트가 5개 이상 있는지 테스트로 확인합니다. `python -m srs_qa_agent.grading`과 벤치마크가 이 파일로 채점합니다. 파일 이름은 샘플 파일 이름과 같습니다.

## 2. PURE 데이터셋 (`samples/pure/`)

- 출처: Ferrari, A., Spagnolo, G. O., & Gnesi, S. (2017). *PURE: A Dataset of Public Requirements Documents.* IEEE RE 2017. Zenodo: https://zenodo.org/records/1414117
- 라이선스: CC BY 4.0
- 데이터셋의 XML 버전(`requirements-xml.zip`)에서 3개를 골라 [`scripts/pure_xml_to_md.py`](../scripts/pure_xml_to_md.py)로 마크다운으로 변환했습니다. 각 파일 상단에 출처를 표기했고 본문은 수정하지 않았습니다(원문의 띄어쓰기 오류 등도 그대로 둠).

| 파일 | 원본 | 분야 | 고른 이유 |
|---|---|---|---|
| `themas.md` | 1998 - themas.xml | 건물 냉난방 제어 | 전통적인 IEEE 830 구조, "shall" 문장과 SRS-xxx 번호가 섹션 제목 안에 있음 |
| `keepass.md` | 2008 - keepass.xml | 데스크톱 비밀번호 관리자 | `REQ-n` 형식의 명시적 요구사항 ID가 있음 |
| `video_search.md` | 2009 - video search.xml | 웹 검색 서비스 | 짧고 요구사항 ID가 없음, "shall" 대신 must/should/will 사용 |

요구사항을 표기하는 방식이 서로 달라서, 추출 단계가 형식에 따라 얼마나 흔들리는지 비교할 수 있습니다.
