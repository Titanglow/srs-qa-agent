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
