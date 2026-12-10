# 샘플 데이터

이 저장소에는 회사 문서나 데이터를 넣지 않습니다. 아래 두 종류만 사용합니다.

## 1. 직접 만든 한국어 가상 SRS (`samples/ko/`)

| 파일 | 내용 | 요구사항 수 |
|---|---|---|
| `library_loan_srs.md` | 시립도서관 모바일 대출 서비스 | 기능 10, 비기능 4 |
| `meeting_room_srs.md` | 사내 회의실 예약 웹 서비스 | 기능 10, 비기능 4 |

- IEEE 830 / ISO/IEC/IEEE 29148의 목차 구조를 참고해 작성했습니다. 표준 문서의 본문은 옮기지 않았습니다.
- 경계값(예: 검색어 2~50자, 예약 최대 3권, 예약 30분~4시간)을 일부러 넣어 경계값 TC 생성을 확인할 수 있게 했습니다.
- **검증 불가능한 요구사항을 일부러 섞었습니다.** `library_loan_srs.md`의 NFR-01("빠르게 표시"), `meeting_room_srs.md`의 NFR-03("사용하기 쉬워야")은 기준 수치가 없어 테스트할 수 없습니다. 에이전트가 이런 요구사항을 "모호함"으로 표시하는지 확인하는 용도입니다.

## 2. PURE 데이터셋 (`samples/pure/`)

- 출처: Ferrari, A., Spagnolo, G. O., & Gnesi, S. (2017). *PURE: A Dataset of Public Requirements Documents.* IEEE RE 2017. Zenodo: https://zenodo.org/records/1414117
- 라이선스: CC BY 4.0
- 이 중 2~3개 문서를 골라 마크다운으로 변환해 사용합니다. 변환 시 원문 출처와 파일명을 각 파일 상단에 표기합니다.
