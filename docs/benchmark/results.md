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
