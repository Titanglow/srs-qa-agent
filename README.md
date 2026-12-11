# SRS QA Agent

[![CI](https://github.com/Titanglow/srs-qa-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Titanglow/srs-qa-agent/actions/workflows/ci.yml)

요구사항 명세서(SRS)를 넣으면 로컬 LLM이 요구사항을 추출하고, 테스트케이스(TC)를 생성·검증해 엑셀로 내보내는 LangGraph 에이전트입니다.

> 현재 상태: **3단계 완료**. md·docx 입력 → 요구사항 추출 → TC 생성 → 중복·커버리지 검증 → 기준 미달 시 재생성 → 엑셀 출력, Streamlit 화면까지 동작합니다. 다음은 모델 비교 실험(4단계)입니다.

## 무엇을

- SRS 문서(md, docx)에서 요구사항을 구조화된 데이터로 추출 (docx는 제목 스타일·목록·표를 마크다운으로 변환)
- 요구사항별 테스트케이스 생성 (정상 / 예외 / 경계값 / 비기능)
- 커버리지·중복 검증 후, 기준에 못 미치면 부족한 부분만 재생성
- 결과를 엑셀 TC 양식으로 내보내기 ([양식](docs/tc_template.md))

## 왜

- TC 초안 작성은 요구사항을 한 줄씩 읽고 옮기는 반복 작업이라 시간이 많이 들고, 빠뜨린 요구사항을 찾기 어렵습니다.
- 사내 문서를 외부 API로 보내기 어려운 환경을 가정해 **로컬 LLM(Ollama)** 만 사용합니다.
- LLM 출력을 그대로 믿지 않고, **검증 → 재생성 분기**를 그래프로 명시해 품질 기준을 코드로 관리합니다.
- LLM 호출이 실패하면 실패로 기록합니다. 그럴듯한 가짜 결과로 덮지 않습니다.

## 결과 (수치)

### 첫 실제 모델 실행 (2026-12-10)

`qwen2.5:7b` / RTX 4080 / 입력 `library_loan_srs.md` (요구사항 14개)

| 지표 | 값 |
|---|---|
| 추출된 요구사항 | 14 / 14 |
| 생성된 TC | 59개 (139초, LLM 호출 15회) |
| 스키마 오류 | 1건 (FR-04: 기대결과 누락 → TC 0개) |
| **중국어로 작성된 TC** | **47 / 59 (80%)** |
| 영어로만 작성된 TC | 4 / 59 |
| 요구사항에 없는 내용을 지어낸 TC | FR-01 비밀번호 길이, FR-07 "좌석" 예약, FR-10 "대출"을 금융 대출로 해석 |
| 완전히 같은 TC | FR-02에서 4개 |
| 모호한 요구사항 탐지 | 실패 (NFR-01 "빠르게"에 문서에 없는 "2초" 기준을 만듦) |

### 프롬프트 개선 후 (2026-12-11)

같은 조건(`qwen2.5:7b`, RTX 4080, `library_loan_srs.md`)에서 언어·환각 규칙을 넣은 뒤 결과입니다.

| 지표 | 첫 실행 | 개선 후 |
|---|---|---|
| 중국어 TC | 47 / 59 (80%) | **0 / 57** |
| 영어로만 된 TC | 4 | **0** |
| 모호한 NFR-01 | "2초" 기준을 지어냄 | **testable=false, 건너뜀** |
| 용어 오해 (좌석 예약, 금융 대출) | 2건 | **0건** |
| 소요 시간 | 139초 | **92초** |
| 스키마 오류 | 1건 | **0건** |
| 같은 내용의 TC (검증 노드 기준) | - | 3건 |
| boundary 유형 TC | - | 0개 (경계값 TC를 만들고 positive로 표시) |

남은 중복과 경계값 유형 문제는 3단계 검증 노드·재생성 분기와 프롬프트 규칙으로 대응했습니다 (실제 모델 재측정 예정).

첫 실행에 대한 대응:
- 한국어 문서에는 한국어 시스템 프롬프트 사용, 한자·중국어 금지 명시
- 한국어 모드에서 한자가 섞인 TC는 결과에서 빼고 `language_error`로 기록 (가짜로 번역하거나 고치지 않음)
- "요구사항에 없는 숫자·기능 금지", "용어를 바꾸지 말 것", "모호한 형용사만 있으면 testable=false" 규칙과 예시 추가

### 작은 모델 시험: qwen2.5:1.5b, CPU 전용 (2026-12-11)

회사 PC(GPU 없음)에서 같은 문서를 돌렸습니다. 재생성 분기를 포함한 최신 코드입니다.

| 지표 | qwen2.5:7b (CPU, 이전 코드) | qwen2.5:1.5b (CPU) |
|---|---|---|
| 소요 시간 | 3212초 (약 53분) | **438초 (약 7분)** |
| 추출된 요구사항 | 14 / 14 (RTX 4080 실행 기준) | **10 / 14** (NFR 4개 누락, 상태는 ok) |
| 생성된 TC | 58개 | 29개 (중복 14개 제거 후) |
| 잘린 JSON 응답 | - | 2건, 재시도로 복구 |
| 재생성 | - | 2회, 보완 필요 3개 → 2개 |

1.5b에서 새로 보인 실패:
- **프롬프트 예시를 그대로 베낌**: 요구사항 10개 모두 "모호한 이유"가 프롬프트 예시인 "응답 시간 기준(초)이 없음"이었습니다. "비밀번호 길이 테스트를 만들지 말라"는 금지 예시도 TC로 만들었습니다(로그인, 도서 상세 조회).
- **재생성 지시를 따르지 않음**: 부정 TC를 보완하라고 요청했지만 긍정 TC만 다시 만들었습니다.
- **요구사항 누락이 드러나지 않음**: 10개만 추출해도 상태가 ok입니다. 그래서 모델 비교에 정답 목록 기준의 재현율을 넣었습니다.

### 모델 비교 (4단계, 측정 중)

`python -m srs_qa_agent.benchmark`로 모델 × 문서 × 재생성 on/off 조합을 돌리고 아래 지표를 표로 남깁니다.

| 지표 | 계산 |
|---|---|
| 요구사항 재현율 | 문서 제목 줄의 ID(`#### FR-01`)를 정답으로 보고 찾은 비율, 누락 ID 표시 |
| 중복률 | 검증 노드가 제거한 TC ÷ 생성된 전체 TC |
| 보완 필요 (첫→최종) | 첫 검증과 마지막 검증의 커버리지 부족 요구사항 수 |
| 재생성 해결률 | 재생성을 요청한 부족 항목 가운데 다음 검증에서 해결된 비율 |
| 예시 베끼기 | 원문에 없는 프롬프트 예시 문구가 결과에 나온 횟수 |
| 재시도, 스키마/언어 오류 | LLM 호출 기록과 실행 로그에서 집계 |

| 모델 | PC | 요구사항 재현율 | 중복률 | 재생성 해결률 | 예시 베끼기 | 소요 시간 |
|---|---|---|---|---|---|---|
| (측정 전) | - | - | - | - | - | - |

## 설계

```mermaid
flowchart LR
    L[문서 로딩·분할] -->|실패| X[종료: failed]
    L --> E[요구사항 추출]
    E -->|전부 실패| X
    E --> G[TC 생성]
    G --> V[검증: 중복 제거·커버리지]
    V -->|TC 없음 또는 예외 케이스 없음, 재생성 횟수 남음| G
    V -->|기준 충족 또는 횟수 소진| O[엑셀 내보내기]
```

- 문서는 `num_ctx`에 맞춰 제목(#) 경계로 나눠 청크별로 추출합니다.
- 문서 언어(한국어/영어)를 감지해 프롬프트 언어를 맞추고, 출력 언어가 다르면(예: 한국어 문서에 중국어 TC) 결과에서 제외하고 기록합니다.
- 요구사항 ID는 문서 표기를 통일하고(`REQ-1` → `REQ-01`), 없으면 `REQ-nn`을 붙이며, 중복은 제외 후 기록합니다.
- TC ID는 LLM에게 맡기지 않고 코드가 붙입니다 (`TC-FR-05-01`). 중복으로 지운 번호는 다시 쓰지 않습니다.
- 기준이 모호한 요구사항(예: "빠르게")은 TC를 억지로 만들지 않고 RunLog에 남깁니다.
- **검증 노드** (LLM 없이 결정적으로 동작)
  - 중복: 같은 요구사항의 TC끼리 절차·기대결과 문자열 유사도가 0.9 이상이면 중복. 단, 숫자나 따옴표 값이 다르면(경계값 TC) 다른 테스트로 봅니다.
  - 커버리지: TC가 없는 요구사항, 정상 흐름만 있고 예외·경계값 TC가 없는 기능 요구사항을 찾습니다.
- **재생성 분기**: 부족한 요구사항만 골라 "무엇이 부족한지 + 이미 있는 TC 제목"을 함께 주고 새 TC만 다시 요청합니다 (기본 최대 2회).
- 재생성 후에도 TC가 없는 요구사항이 남으면 `partial`로 끝내고 엑셀 RunLog에 남깁니다.

## 화면

![Streamlit 화면 (Mock 모드)](docs/images/streamlit_mock.png)

```bash
pip install -e ".[ui]"
streamlit run app/streamlit_app.py
```

문서를 올리거나 샘플을 고르고, 사이드바에서 Mock/Ollama와 모델(설치된 Ollama 모델 목록을 자동으로 읽음), num_ctx, 재생성 횟수, 중복 기준을 바꿔 실행합니다. 진행 로그가 실시간으로 표시되고, 결과 표와 엑셀 다운로드를 제공합니다.

## 실행

```bash
git clone https://github.com/Titanglow/srs-qa-agent.git
cd srs-qa-agent
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -e ".[dev]"
pytest

python -m srs_qa_agent data/samples/ko/library_loan_srs.md
# -> outputs/library_loan_srs_tc.xlsx (TestCases / Requirements / RunLog 시트)
```

설치 후 다시 실행할 때 (Windows cmd):

```bat
cd %USERPROFILE%\srs-qa-agent
.venv\Scripts\activate
git pull
python -m srs_qa_agent data\samples\ko\library_loan_srs.md -c config\local.yaml
explorer outputs
```

모델 비교 (조합이 끝날 때마다 `outputs/benchmark/results.jsonl`에 저장되고, 다시 실행하면 끝난 조합은 건너뜁니다):

```bat
python -m srs_qa_agent.benchmark -c config\local.yaml --machine RTX4080 --with-no-regen ^
  --models qwen2.5:7b qwen3.5:9b llama3.1:8b gemma4:12b qwen2.5:1.5b gemma4:e4b ^
  --docs data\samples\ko\library_loan_srs.md data\samples\ko\meeting_room_srs.md
type outputs\benchmark\results.md
```

실행 중 `Ctrl + C`를 누르면 0.2초 안에 멈추고 Ollama 연결도 닫습니다. 이때 엑셀은 만들지 않고 종료 코드 130을 돌려줍니다.

Mock 모드는 파이프라인 동작 확인용입니다. 제목 줄의 요구사항 ID를 정규식으로 읽고 요구사항마다 `[MOCK]` 표시가 붙은 TC 1개만 만듭니다. ID가 없는 문서(예: `video_search.md`)는 Mock 모드에서 "추출된 요구사항 없음"으로 실패하는데, 이는 의도된 동작입니다.

### 설정

기본값은 [`config/default.yaml`](config/default.yaml)이며 **Mock 모드**라 GPU 없이 돌아갑니다.

Ollama를 쓰려면 (현재 `qwen2.5:7b`, `llama3.1:8b` 기준) [`config/ollama.example.yaml`](config/ollama.example.yaml)을 `config/local.yaml`로 복사한 뒤:

```bash
set SRS_QA_CONFIG=config/local.yaml      # Windows cmd
$env:SRS_QA_CONFIG="config/local.yaml"   # PowerShell
```

개별 값은 환경변수로도 덮어쓸 수 있습니다: `SRS_QA_LLM__MODEL=qwen3:8b`, `SRS_QA_LLM__NUM_CTX=16384`.

`think: false`(기본값)는 qwen3.5 같은 생각 모델이 답 전에 긴 추론을 하지 않게 합니다. 이 옵션을 지원하지 않는 모델에서 Ollama가 400을 돌려주면, 옵션을 빼고 한 번 다시 보낸 뒤 그 모델에는 계속 빼고 보냅니다.

LLM 호출 관리:
- 요청 전에 프롬프트 길이를 추정해 `num_ctx`를 넘으면 호출하지 않고 오류로 처리
- 타임아웃·연결 오류·잘못된 JSON 응답은 지수 백오프로 재시도, 끝내 실패하면 `LLMError`

## 로드맵

- [x] 1단계: 저장소 구조, 설정, Mock/Ollama 클라이언트, TC 스키마, 샘플 SRS, 테스트·CI
- [x] 2단계: md 입력 → 요구사항 추출 → TC 생성 → 엑셀 출력 (LangGraph 직선 흐름)
- [x] 3단계-1: 커버리지·중복 검증과 재생성 분기
- [x] 3단계-2: docx 입력, Streamlit UI
- [ ] 4단계: 모델별 비교 실험과 결과 수치

## 데이터

회사 코드·문서·데이터는 사용하지 않습니다. 직접 만든 가상 SRS와 공개 데이터셋(PURE, CC BY 4.0)만 사용합니다. 자세한 출처는 [data/README.md](data/README.md)에 있습니다.

## 라이선스

MIT
