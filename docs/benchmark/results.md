# 모델 비교 전체 결과 (2026-12-11)

- PC: RTX 4080 (16GB), Windows, Ollama
- 문서: `data/samples/ko/library_loan_srs.md`, `data/samples/ko/meeting_room_srs.md` (요구사항 각 14개)
- 설정: `num_ctx` 8192, temperature 0.2, `think: false`, 재생성 최대 2회
- 실행: `python -m srs_qa_agent.benchmark -c config\local.yaml --machine RTX4080 --with-no-regen --models qwen2.5:7b qwen3.5:9b llama3.1:8b gemma4:12b qwen2.5:1.5b gemma4:e4b --docs ...`
- 조합마다 1회 실행

| 모델 | 문서 | 재생성 | PC | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 보완 필요 (첫→최종) | 재생성 해결률 | 예시 베끼기 | 재시도 | 스키마/언어 오류 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen2.5:7b | library_loan_srs | on | RTX4080 | ok | 156 | 100% | 64 | 26% | 2 → 1 | 33% | 1 | 1 | 0/0 |
| qwen2.5:7b | library_loan_srs | off | RTX4080 | ok | 95 | 100% | 51 | 15% | 0 → 0 | - | 1 | 0 | 0/0 |
| qwen2.5:7b | meeting_room_srs | on | RTX4080 | ok | 168 | 100% | 55 | 29% | 2 → 0 | 67% | 1 | 3 | 0/0 |
| qwen2.5:7b | meeting_room_srs | off | RTX4080 | ok | 136 | 100% | 49 | 27% | 1 → 1 | - | 1 | 2 | 0/0 |
| llama3.1:8b | library_loan_srs | on | RTX4080 | ok | 73 | 100% | 44 | 10% | 0 → 0 | - | 1 | 0 | 0/0 |
| llama3.1:8b | library_loan_srs | off | RTX4080 | ok | 62 | 100% | 40 | 17% | 1 → 1 | - | 1 | 0 | 0/0 |
| llama3.1:8b | meeting_room_srs | on | RTX4080 | ok | 49 | 100% | 35 | 10% | 0 → 0 | - | 3 | 0 | 0/0 |
| llama3.1:8b | meeting_room_srs | off | RTX4080 | ok | 55 | 100% | 42 | 11% | 0 → 0 | - | 3 | 0 | 0/0 |
| qwen3.5:9b | library_loan_srs | on | RTX4080 | ok | 84 | 100% | 50 | 0% | 0 → 0 | - | 0 | 0 | 0/1 |
| qwen3.5:9b | library_loan_srs | off | RTX4080 | ok | 79 | 100% | 50 | 2% | 1 → 1 | - | 1 | 0 | 0/3 |
| qwen3.5:9b | meeting_room_srs | on | RTX4080 | ok | 105 | 100% | 52 | 0% | 0 → 0 | - | 0 | 1 | 0/0 |
| qwen3.5:9b | meeting_room_srs | off | RTX4080 | ok | 87 | 100% | 54 | 2% | 0 → 0 | - | 0 | 0 | 0/0 |
| gemma4:12b | library_loan_srs | on | RTX4080 | ok | 65 | 100% | 48 | 0% | 0 → 0 | - | 1 | 0 | 0/0 |
| gemma4:12b | library_loan_srs | off | RTX4080 | ok | 52 | 100% | 48 | 0% | 0 → 0 | - | 1 | 0 | 0/0 |
| gemma4:12b | meeting_room_srs | on | RTX4080 | ok | 58 | 100% | 55 | 0% | 0 → 0 | - | 0 | 0 | 0/0 |
| gemma4:12b | meeting_room_srs | off | RTX4080 | ok | 58 | 100% | 54 | 2% | 0 → 0 | - | 0 | 0 | 0/0 |
| qwen2.5:1.5b | library_loan_srs | on | RTX4080 | ok | 23 | 71% (누락 NFR-01, NFR-02, NFR-03, NFR-04) | 23 | 45% | 2 → 2 | 0% | 11 | 0 | 0/0 |
| qwen2.5:1.5b | library_loan_srs | off | RTX4080 | ok | 42 | 71% (누락 NFR-01, NFR-02, NFR-03, NFR-04) | 21 | 38% | 2 → 2 | - | 10 | 3 | 0/0 |
| qwen2.5:1.5b | meeting_room_srs | on | RTX4080 | ok | 58 | 71% (누락 NFR-01, NFR-02, NFR-03, NFR-04) | 30 | 17% | 6 → 3 | 33% | 0 | 4 | 0/0 |
| qwen2.5:1.5b | meeting_room_srs | off | RTX4080 | ok | 26 | 71% (누락 NFR-01, NFR-02, NFR-03, NFR-04) | 20 | 39% | 7 → 7 | - | 0 | 1 | 0/0 |
| gemma4:e4b | library_loan_srs | on | RTX4080 | ok | 39 | 100% | 47 | 4% | 1 → 0 | 100% | 1 | 0 | 0/0 |
| gemma4:e4b | library_loan_srs | off | RTX4080 | ok | 34 | 100% | 47 | 6% | 1 → 1 | - | 1 | 0 | 0/0 |
| gemma4:e4b | meeting_room_srs | on | RTX4080 | ok | 36 | 100% | 50 | 6% | 1 → 0 | 100% | 0 | 0 | 0/0 |
| gemma4:e4b | meeting_room_srs | off | RTX4080 | ok | 34 | 100% | 47 | 2% | 1 → 1 | - | 0 | 0 | 0/0 |

첫 실행에서는 qwen3.5:9b, gemma4:12b, gemma4:e4b가 모두 실패했습니다. 당시에는 `think` 옵션이 반영되기 전이었습니다. `qwen2.5:1.5b`는 집 PC에 설치되어 있지 않았습니다. 위 표는 원인을 고친 뒤 다시 실행한 결과입니다.

## 자동 채점 (2026-12-12)

`python -m srs_qa_agent.grading outputs\benchmark\*.xlsx` 결과입니다. 정답은 `data/eval/`에 있습니다.

| 파일 | 테스트 포인트 커버율 | 근거 없는 숫자가 있는 TC |
|---|---|---|
| library_loan_srs_gemma4-12b_noregen | 100% (41/41) | 6% (3/48) |
| library_loan_srs_gemma4-12b_regen | 98% (40/41) | 6% (3/48) |
| library_loan_srs_gemma4-e4b_noregen | 93% (38/41) | 0% (0/47) |
| library_loan_srs_gemma4-e4b_regen | 93% (38/41) | 2% (1/47) |
| library_loan_srs_llama3.1-8b_noregen | 83% (34/41) | 2% (1/40) |
| library_loan_srs_llama3.1-8b_regen | 85% (35/41) | 4% (2/44) |
| library_loan_srs_qwen2.5-1.5b_noregen | 56% (23/41) | 29% (6/21) |
| library_loan_srs_qwen2.5-1.5b_regen | 46% (19/41) | 9% (2/23) |
| library_loan_srs_qwen2.5-7b_noregen | 85% (35/41) | 16% (8/51) |
| library_loan_srs_qwen2.5-7b_regen | 93% (38/41) | 41% (26/64) |
| library_loan_srs_qwen3.5-9b_noregen | 98% (40/41) | 10% (5/50) |
| library_loan_srs_qwen3.5-9b_regen | 100% (41/41) | 12% (6/50) |
| meeting_room_srs_gemma4-12b_noregen | 92% (36/39) | 15% (8/54) |
| meeting_room_srs_gemma4-12b_regen | 95% (37/39) | 6% (3/55) |
| meeting_room_srs_gemma4-e4b_noregen | 92% (36/39) | 8% (4/47) |
| meeting_room_srs_gemma4-e4b_regen | 95% (37/39) | 4% (2/50) |
| meeting_room_srs_llama3.1-8b_noregen | 69% (27/39) | 12% (5/42) |
| meeting_room_srs_llama3.1-8b_regen | 69% (27/39) | 9% (3/35) |
| meeting_room_srs_qwen2.5-1.5b_noregen | 54% (21/39) | 0% (0/20) |
| meeting_room_srs_qwen2.5-1.5b_regen | 59% (23/39) | 7% (2/30) |
| meeting_room_srs_qwen2.5-7b_noregen | 85% (33/39) | 51% (25/49) |
| meeting_room_srs_qwen2.5-7b_regen | 85% (33/39) | 34% (19/55) |
| meeting_room_srs_qwen3.5-9b_noregen | 90% (35/39) | 35% (19/54) |
| meeting_room_srs_qwen3.5-9b_regen | 95% (37/39) | 14% (7/52) |

## 영어판 (2026-12-12, 재생성 on)

| 모델 | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 보완 필요 (첫→최종) | 테스트 포인트 | 근거 없는 숫자 | 재시도 | 스키마/언어 오류 |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma4:12b | ok | 64 | 100% | 53 | 2% | 1 → 0 | 93% | 15% | 0 | 0/0 |
| qwen3.5:9b | ok | 103 | 100% | 54 | 0% | 2 → 0 | 95% | 7% | 0 | 4/0 |
| llama3.1:8b | partial | 62 | 71% (누락 NFR-01~04) | 45 | 8% | 0 → 0 | 68% | 7% | 0 | 4/0 |
| qwen2.5:7b | ok | 83 | 100% | 59 | 13% | 1 → 0 | 78% | 14% | 0 | 0/0 |
| gemma4:e4b | ok | 97 | 100% | 68 | 3% | 5 → 4 | 95% | 6% | 8 | 4/0 |

gemma4:e4b 실행 중 `HTTP 500: prediction aborted, token repeat limit reached`가 여러 번 나왔습니다. 같은 토큰을 반복해서 Ollama가 생성을 끊은 경우이고, 재시도로 대부분 복구했습니다.

## 근거 없는 숫자 검증·새 샘플 반영 후 (2026-12-22, RTX 4080, `outputs/benchmark_v2`)

PR #18(근거 없는 숫자 검증 → 재생성), #19(샘플 2개, 심화 포인트) 반영 후 4개 모델 × 4개 문서 × 재생성 on/off.

| 모델 | 문서 | 재생성 | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 보완 필요 (첫→최종) | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 재시도 | 스키마/언어 오류 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4:12b | library_loan_srs | on | ok | 166 | 100% | 55 | 0% | 0 → 0 | 100% | 100% | 0% | 0 | 0/0 |
| gemma4:12b | library_loan_srs | off | ok | 54 | 100% | 49 | 0% | 0 → 0 | 100% | 100% | 4% | 0 | 0/0 |
| gemma4:12b | meeting_room_srs | on | ok | 75 | 100% | 67 | 0% | 1 → 0 | 97% | 100% | 0% | 0 | 0/0 |
| gemma4:12b | meeting_room_srs | off | ok | 55 | 100% | 53 | 5% | 0 → 0 | 95% | 86% | 11% | 0 | 0/0 |
| gemma4:12b | parking_fee_srs | on | ok | 70 | 93% (누락 REQ-014) | 57 | 5% | 0 → 0 | 92% | 86% | 9% | 0 | 0/0 |
| gemma4:12b | parking_fee_srs | off | ok | 60 | 93% (누락 REQ-014) | 54 | 10% | 0 → 0 | 88% | 86% | 9% | 0 | 0/0 |
| gemma4:12b | grocery_order_srs | on | ok | 63 | 100% | 53 | 7% | 1 → 0 | 98% | 88% | 0% | 0 | 0/0 |
| gemma4:12b | grocery_order_srs | off | ok | 59 | 100% | 51 | 6% | 1 → 1 | 100% | 100% | 0% | 0 | 0/0 |
| gemma4:e4b | library_loan_srs | on | ok | 65 | 100% | 51 | 4% | 1 → 0 | 90% | 83% | 0% | 0 | 0/0 |
| gemma4:e4b | library_loan_srs | off | ok | 53 | 100% | 50 | 6% | 2 → 2 | 93% | 83% | 0% | 0 | 0/0 |
| gemma4:e4b | meeting_room_srs | on | ok | 38 | 100% | 56 | 3% | 1 → 1 | 95% | 86% | 0% | 0 | 0/0 |
| gemma4:e4b | meeting_room_srs | off | ok | 32 | 100% | 50 | 0% | 1 → 1 | 97% | 86% | 0% | 0 | 0/0 |
| gemma4:e4b | parking_fee_srs | on | ok | 47 | 100% | 63 | 10% | 0 → 0 | 92% | 71% | 2% | 0 | 0/0 |
| gemma4:e4b | parking_fee_srs | off | ok | 40 | 100% | 56 | 10% | 0 → 0 | 90% | 71% | 5% | 0 | 0/0 |
| gemma4:e4b | grocery_order_srs | on | ok | 44 | 100% | 65 | 6% | 3 → 0 | 98% | 100% | 0% | 0 | 0/0 |
| gemma4:e4b | grocery_order_srs | off | ok | 37 | 100% | 54 | 7% | 1 → 1 | 100% | 100% | 2% | 0 | 0/0 |
| qwen3.5:9b | library_loan_srs | on | ok | 85 | 100% | 57 | 0% | 0 → 0 | 100% | 100% | 0% | 0 | 0/0 |
| qwen3.5:9b | library_loan_srs | off | ok | 75 | 100% | 48 | 0% | 1 → 1 | 93% | 100% | 19% | 0 | 0/3 |
| qwen3.5:9b | meeting_room_srs | on | ok | 118 | 100% | 68 | 1% | 1 → 0 | 97% | 86% | 6% | 0 | 0/0 |
| qwen3.5:9b | meeting_room_srs | off | ok | 90 | 100% | 55 | 0% | 0 → 0 | 95% | 86% | 6% | 0 | 0/0 |
| qwen3.5:9b | parking_fee_srs | on | partial | 21 | 7% | 2 | 0% | 0 → 0 | 5% | 0% | 0% | 0 | 13/0 |
| qwen3.5:9b | parking_fee_srs | off | partial | 20 | 7% | 2 | 0% | 0 → 0 | 5% | 0% | 0% | 0 | 13/0 |
| qwen3.5:9b | grocery_order_srs | on | ok | 108 | 100% | 60 | 2% | 0 → 0 | 96% | 88% | 0% | 0 | 0/1 |
| qwen3.5:9b | grocery_order_srs | off | ok | 98 | 100% | 64 | 2% | 0 → 0 | 98% | 100% | 3% | 0 | 0/0 |
| qwen2.5:7b | library_loan_srs | on | ok | 128 | 100% | 57 | 17% | 1 → 0 | 80% | 50% | 5% | 0 | 0/0 |
| qwen2.5:7b | library_loan_srs | off | ok | 96 | 100% | 49 | 20% | 0 → 0 | 85% | 67% | 4% | 0 | 1/1 |
| qwen2.5:7b | meeting_room_srs | on | ok | 133 | 100% | 51 | 22% | 1 → 0 | 82% | 43% | 6% | 1 | 0/5 |
| qwen2.5:7b | meeting_room_srs | off | ok | 90 | 100% | 50 | 19% | 0 → 0 | 82% | 43% | 8% | 0 | 0/0 |
| qwen2.5:7b | parking_fee_srs | on | ok | 136 | 100% | 72 | 20% | 4 → 0 | 65% | 29% | 0% | 1 | 0/0 |
| qwen2.5:7b | parking_fee_srs | off | failed | 55 | 0% | 0 | - | - | 0% | 0% | - | 2 | 0/0 |
| qwen2.5:7b | grocery_order_srs | on | partial | 69 | 57% (누락 FR-09~NFR-04) | 33 | 13% | 0 → 0 | 49% | 38% | 12% | 0 | 1/0 |
| qwen2.5:7b | grocery_order_srs | off | ok | 98 | 100% | 41 | 32% | 2 → 2 | 76% | 62% | 10% | 0 | 0/0 |

실패·부분 실패:
- qwen2.5:7b / parking_fee_srs / off: 요구사항 14개를 출력하다 응답 길이 제한(num_predict=2048)에 걸려 JSON이 잘림. 같은 한도로 3회 모두 잘림 → 잘리면 다음 시도에서 한도를 늘리도록 수정.
- qwen3.5:9b / parking_fee_srs: 문서의 "(우선순위: 상)" 표기를 모델이 그대로 옮겨 스키마 오류 13건으로 추정 → 상/중/하·높음/보통/낮음·기능/비기능 표기를 변환하도록 수정. 재측정 예정.

이전 결과 재채점 (PR #18 이전 코드의 엑셀을 새 규칙으로 다시 채점, 재생성 on, 도서관+회의실 평균):

| 모델 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 |
|---|---|---|---|
| gemma4:12b | 96.5% | 85.5% | 4% |
| gemma4:e4b | 94% | 84.5% | 3% |
| qwen3.5:9b | 97.5% | 93% | 7% |
| qwen2.5:7b | 89% | 55% | 19% |

재측정 (2026-12-22, 응답 잘림 수정 후 `--retry-partial`):

| 모델 | 문서 | 재생성 | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 재시도 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen2.5:7b | parking_fee_srs | off | ok | 140 | 100% | 64 | 9% | 75% | 71% | 17% | 2 |
| qwen2.5:7b | grocery_order_srs | on | ok | 139 | 100% | 59 | 26% | 78% | 62% | 10% | 0 |
| qwen3.5:9b | parking_fee_srs | on/off | partial | 25/20 | 7% | 2 | 0% | 5% | 0% | 0% | 0 |

- qwen2.5:7b 주차(off): 추출 1회차가 길이 제한에 걸려 잘렸고, 2회차에서 num_predict=4096으로 통과.
- qwen3.5:9b 주차: 여전히 13건 스키마 오류. RunLog의 실제 원인은 `title: Field required`(REQ-002~014)였고, 우선순위 표기 추정은 틀렸음 → title 보완 수정 후 재측정 예정.

title 보완 수정 후 재측정 (2026-12-22):

| 모델 | 문서 | 재생성 | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 재시도 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:9b | parking_fee_srs | on | ok | 147 | 100% | 74 | 3% | 88% | 71% | 11% | 0 |
| qwen3.5:9b | parking_fee_srs | off | ok | 114 | 100% | 61 | 2% | 95% | 71% | 21% | 1 |

32회 모두 ok. REQ-013(모호)은 두 실행 모두 TC를 만들지 않았음. off 실행의 REQ-003 생성 응답이 길이 제한에 걸렸다가 2회차(num_predict=4096)에 통과.

## 반복 측정 (2026-12-22, RTX 4080, gemma4:12b·qwen3.5:9b 3회, 나머지 모델은 1회)

| 모델 | 문서 | 재생성 | 실행 수 | 실패 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 요구사항 재현율 | 시간(초) |
|---|---|---|---|---|---|---|---|---|---|
| gemma4:12b | library_loan_srs | on | 3 | 0 | 99% (98%~100%) | 100% (100%~100%) | 0% (0%~0%) | 100% (100%~100%) | 98 |
| gemma4:12b | library_loan_srs | off | 3 | 0 | 100% (100%~100%) | 100% (100%~100%) | 3% (2%~4%) | 100% (100%~100%) | 53 |
| gemma4:12b | meeting_room_srs | on | 3 | 0 | 96% (92%~97%) | 90% (71%~100%) | 0% (0%~0%) | 100% (100%~100%) | 71 |
| gemma4:12b | meeting_room_srs | off | 3 | 0 | 95% (92%~97%) | 86% (86%~86%) | 7% (4%~11%) | 100% (100%~100%) | 56 |
| gemma4:12b | parking_fee_srs | on | 3 | 0 | 92% (88%~95%) | 86% (86%~86%) | 8% (3%~12%) | 95% (93%~100%) | 77 |
| gemma4:12b | parking_fee_srs | off | 3 | 0 | 91% (88%~92%) | 86% (86%~86%) | 11% (9%~12%) | 98% (93%~100%) | 63 |
| gemma4:12b | grocery_order_srs | on | 3 | 0 | 99% (98%~100%) | 96% (88%~100%) | 0% (0%~0%) | 100% (100%~100%) | 64 |
| gemma4:12b | grocery_order_srs | off | 3 | 0 | 99% (98%~100%) | 96% (88%~100%) | 0% (0%~0%) | 100% (100%~100%) | 60 |
| gemma4:e4b | library_loan_srs | on | 1 | 0 | 90% | 83% | 0% | 100% | 65 |
| gemma4:e4b | library_loan_srs | off | 1 | 0 | 93% | 83% | 0% | 100% | 53 |
| gemma4:e4b | meeting_room_srs | on | 1 | 0 | 95% | 86% | 0% | 100% | 38 |
| gemma4:e4b | meeting_room_srs | off | 1 | 0 | 97% | 86% | 0% | 100% | 32 |
| gemma4:e4b | parking_fee_srs | on | 1 | 0 | 92% | 71% | 2% | 100% | 47 |
| gemma4:e4b | parking_fee_srs | off | 1 | 0 | 90% | 71% | 5% | 100% | 40 |
| gemma4:e4b | grocery_order_srs | on | 1 | 0 | 98% | 100% | 0% | 100% | 44 |
| gemma4:e4b | grocery_order_srs | off | 1 | 0 | 100% | 100% | 2% | 100% | 37 |
| qwen3.5:9b | library_loan_srs | on | 3 | 0 | 98% (95%~100%) | 94% (83%~100%) | 0% (0%~1%) | 100% (100%~100%) | 93 |
| qwen3.5:9b | library_loan_srs | off | 3 | 0 | 98% (93%~100%) | 100% (100%~100%) | 9% (2%~19%) | 100% (100%~100%) | 76 |
| qwen3.5:9b | meeting_room_srs | on | 3 | 0 | 95% (92%~97%) | 86% (86%~86%) | 2% (0%~6%) | 100% (100%~100%) | 106 |
| qwen3.5:9b | meeting_room_srs | off | 3 | 0 | 94% (92%~95%) | 76% (71%~86%) | 11% (6%~14%) | 100% (100%~100%) | 88 |
| qwen3.5:9b | parking_fee_srs | on | 3 | 0 | 88% (85%~90%) | 62% (57%~71%) | 9% (7%~11%) | 100% (100%~100%) | 153 |
| qwen3.5:9b | parking_fee_srs | off | 3 | 0 | 91% (88%~95%) | 62% (57%~71%) | 23% (17%~30%) | 100% (100%~100%) | 106 |
| qwen3.5:9b | grocery_order_srs | on | 3 | 0 | 95% (93%~96%) | 83% (75%~88%) | 0% (0%~0%) | 100% (100%~100%) | 112 |
| qwen3.5:9b | grocery_order_srs | off | 3 | 0 | 96% (93%~98%) | 88% (75%~100%) | 5% (3%~6%) | 100% (100%~100%) | 106 |
| qwen2.5:7b | library_loan_srs | on | 1 | 0 | 80% | 50% | 5% | 100% | 128 |
| qwen2.5:7b | library_loan_srs | off | 1 | 0 | 85% | 67% | 4% | 100% | 96 |
| qwen2.5:7b | meeting_room_srs | on | 1 | 0 | 82% | 43% | 6% | 100% | 133 |
| qwen2.5:7b | meeting_room_srs | off | 1 | 0 | 82% | 43% | 8% | 100% | 90 |
| qwen2.5:7b | parking_fee_srs | on | 1 | 0 | 65% | 29% | 0% | 100% | 136 |
| qwen2.5:7b | parking_fee_srs | off | 1 | 0 | 75% | 71% | 17% | 100% | 140 |
| qwen2.5:7b | grocery_order_srs | on | 1 | 0 | 78% | 62% | 10% | 100% | 139 |
| qwen2.5:7b | grocery_order_srs | off | 1 | 0 | 76% | 62% | 10% | 100% | 98 |

모델별 (문서 평균, 괄호는 문서 간 최소~최대):

| 모델 | 재생성 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 요구사항 재현율 |
|---|---|---|---|---|---|
| gemma4:12b | on | 96% (92%~99%) | 93% (86%~100%) | 2% (0%~8%) | 99% (95%~100%) |
| gemma4:12b | off | 96% (91%~100%) | 92% (86%~100%) | 5% (0%~11%) | 99% (98%~100%) |
| gemma4:e4b | on | 94% (90%~98%) | 85% (71%~100%) | 0% (0%~2%) | 100% (100%~100%) |
| gemma4:e4b | off | 95% (90%~100%) | 85% (71%~100%) | 2% (0%~5%) | 100% (100%~100%) |
| qwen2.5:7b | on | 76% (65%~82%) | 46% (29%~62%) | 5% (0%~10%) | 100% (100%~100%) |
| qwen2.5:7b | off | 80% (75%~85%) | 61% (43%~71%) | 10% (4%~17%) | 100% (100%~100%) |
| qwen3.5:9b | on | 94% (88%~98%) | 81% (62%~94%) | 3% (0%~9%) | 100% (100%~100%) |
| qwen3.5:9b | off | 95% (91%~98%) | 81% (62%~100%) | 12% (5%~23%) | 100% (100%~100%) |

## 추출 누락 보완(#26) 후 재측정 (2026-12-23, RTX 4080)

`python -m srs_qa_agent.benchmark -c config\local.yaml --machine RTX4080 --with-no-regen --repeat 3 --models gemma4:12b --docs data\samples\ko\parking_fee_srs.md -o outputs\benchmark_v3`

| 모델 | 문서 | 재생성 | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 보완 필요 (첫→최종) | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4:12b | parking_fee_srs | on | ok | 87 | 100% | 60 | 10% | 1 → 0 | 90% | 86% | 7% |
| gemma4:12b | parking_fee_srs | off | ok | 65 | 100% | 57 | 8% | 0 → 0 | 95% | 86% | 12% |
| gemma4:12b | parking_fee_srs | on | ok | 80 | 100% | 65 | 8% | 1 → 0 | 92% | 86% | 6% |
| gemma4:12b | parking_fee_srs | off | ok | 63 | 100% | 56 | 7% | 0 → 0 | 95% | 86% | 12% |
| gemma4:12b | parking_fee_srs | on | ok | 77 | 100% | 59 | 9% | 1 → 0 | 92% | 86% | 3% |
| gemma4:12b | parking_fee_srs | off | ok | 63 | 100% | 55 | 7% | 0 → 0 | 92% | 86% | 14% |

| 재생성 | 실행 수 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 요구사항 재현율 | 시간(초) |
|---|---|---|---|---|---|---|
| on | 3 | 92% (90%~92%) | 86% | 5% (3%~7%) | 100% | 82 |
| off | 3 | 94% (92%~95%) | 86% | 13% (12%~14%) | 100% | 64 |

6회 모두 첫 추출에서 REQ-014를 찾아 다시 추출은 일어나지 않았습니다. 이전 3회 측정(REQ-014 6회 중 3회 누락)과 비교하면 이번에는 누락이 재현되지 않은 것이고, 보완의 효과를 실제 모델로 보여 준 측정은 아닙니다.

## GitHub Actions 실제 LLM 테스트 첫 실행 (2026-12-24, GitHub 서버 CPU)

워크플로: `.github/workflows/real-llm.yml` (PR 34에서 실행)

| 모델 | 문서 | 재생성 | PC | 상태 | 시간(초) | 요구사항 재현율 | TC | 중복률 | 보완 필요 (첫→최종) | 재생성 해결률 | 예시 베끼기 | 테스트 포인트 | 심화 포인트 | 근거 없는 숫자 | 재시도 | 스키마/언어 오류 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen2.5:1.5b | library_loan_srs | on | GitHub Actions CPU | ok | 727 | 100% | 34 | 35% | 4 → 3 | 25% | 11 | 71% | 67% | 0% | 2 | 0/0 |

첫 추출에서 NFR-01~04가 빠졌고, 추출 누락 보완이 그 4개 블록만 다시 보내 모두 찾았습니다(`[extract] 누락 NFR-01, NFR-02, NFR-03, NFR-04 완료 (25.6초)`). 12-11 측정(RTX 4080)에서는 같은 4개가 빠진 채 재현율 71%, 테스트 포인트 46%였습니다.

