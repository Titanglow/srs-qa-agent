# 실행 흐름과 설계

SRS 문서 하나가 엑셀 TC로 바뀔 때까지 무슨 일이 일어나는지, 그리고 왜 이렇게 만들었는지를 정리한 문서입니다.
코드 기준은 `src/srs_qa_agent/` 입니다.

## 1. 한눈에 보기

```mermaid
flowchart LR
    subgraph entry["진입점"]
        CLI["CLI<br/>python -m srs_qa_agent"]
        UI["Streamlit<br/>app/streamlit_app.py"]
        BM["모델 비교<br/>python -m srs_qa_agent.benchmark"]
    end
    CFG["설정<br/>default.yaml → local.yaml → 환경변수"]
    G["LangGraph 파이프라인<br/>graph.py"]
    LLM["LLM 클라이언트<br/>Ollama / Mock"]
    X["엑셀<br/>TestCases · Requirements · RunLog"]

    CLI --> CFG
    UI --> CFG
    BM --> CFG
    CFG --> G
    G <--> LLM
    G --> X
```

진입점 세 개는 모두 같은 `run_pipeline(config, llm, 입력, 출력)`을 부릅니다. 화면이나 벤치마크용으로 파이프라인을 따로 만들지 않았습니다.

## 2. 파이프라인 그래프

```mermaid
flowchart TD
    S((시작)) --> L[load<br/>문서 읽기·언어 감지·청크 분할]
    L -->|실패| F((끝: failed))
    L --> E[extract<br/>청크별 요구사항 추출]
    E -->|전부 실패| F
    E --> G[generate<br/>요구사항별 TC 생성]
    G --> V[validate<br/>중복 제거·커버리지·근거 없는 숫자 검사]
    V -->|부족한 요구사항 또는 지어낸 숫자 있음<br/>재생성 횟수 남음| G
    V -->|기준 충족 또는 횟수 소진| O[export<br/>엑셀 저장]
    O --> D((끝: ok / partial))
```

LLM을 부르는 노드는 `extract`와 `generate` 둘뿐입니다. `validate`는 LLM 없이 코드로만 판정합니다.

### 노드별 역할

| 노드 | 하는 일 | 상태에 쓰는 값 | 실패하면 |
|---|---|---|---|
| `load` | md/txt/docx를 읽습니다. docx는 마크다운으로 바꿉니다. 한글 비율로 언어(ko/en)를 정하고, `num_ctx`에 맞춰 제목(#) 경계에서 청크를 나눕니다. | `text`, `language`, `chunks` | 파일이 없거나 깨졌으면 `failed`로 즉시 끝냅니다. |
| `extract` | 청크마다 LLM에 요구사항 목록(JSON)을 요청하고 스키마로 검사합니다. ID를 정규화하고(`REQ-1` → `REQ-01`), ID가 없으면 붙이고, 겹치는 ID는 뺍니다. | `requirements`, `issues`, `llm_calls` | 일부 청크·항목만 실패하면 `partial`로 계속 갑니다. 전부 실패하면 `failed`로 끝냅니다. |
| `generate` | 테스트 가능한 요구사항마다 TC를 요청합니다. 재생성 회차에는 부족한 요구사항만 다시 요청합니다. 스키마와 언어(한국어 문서에 한자 등)를 검사하고, TC ID는 코드가 붙입니다. | `test_cases`, `seq_counter`, `issues`, `llm_calls` | 실패한 요구사항은 기록만 하고 다음으로 넘어갑니다. 결과를 지어내지 않습니다. |
| `validate` | 중복 TC를 지우고, 요구사항별 커버리지를 계산합니다. 부족하면 재생성 대상을 정해 `generate`로 돌려보냅니다. | `test_cases`, `validation_rounds`, `regen_targets`, `regen_round`, `status` | (LLM을 쓰지 않으므로 실패 없음) |
| `export` | TestCases, Requirements, RunLog 세 시트로 엑셀을 씁니다. | `elapsed_s` | 저장에 실패하면 `failed`와 `io_error`를 남깁니다. |

### 그래프 상태 (`PipelineState`)

노드는 상태 전체를 받아서 **바뀐 키만** 돌려줍니다. 기록용 목록(`issues`, `llm_calls`)은 매번 복사한 뒤 덧붙입니다.

| 키 | 내용 |
|---|---|
| `input_path`, `output_path` | 입력 문서, 출력 엑셀 경로 |
| `text`, `language`, `chunks` | 문서 본문, `ko`/`en`, 프롬프트 길이에 맞게 나눈 조각 |
| `requirements` | 추출된 요구사항 (`Requirement` 모델) |
| `test_cases` | 현재까지 살아남은 TC (`TestCase` 모델) |
| `issues` | 모든 실패·경고 (`RunIssue`: 단계, 대상, 종류, 메시지) |
| `llm_calls` | 호출 기록 (`LLMCallRecord`: 작업, 대상, 성공 여부, 시도 횟수, 시간, 회차) |
| `regen_round`, `regen_targets` | 재생성 회차와 대상 (`{"FR-02": ["no_negative"], "FR-10": ["invented_number"]}`) |
| `regen_invented` | 지어낸 숫자로 뺀 TC와 문제 숫자 (`{"FR-10": ["정지 해제 예정일 안내: 30"]}`), 재생성 프롬프트에 넣음 |
| `seq_counter` | 요구사항별 마지막 TC 번호. 중복으로 지운 번호도 다시 쓰지 않습니다. |
| `validation_rounds` | 검증 회차별 요약 (TC 수, 제거된 중복, 커버리지, 부족 항목, 유형별 수) |
| `status` | `running` → `ok` / `partial` / `failed` |

## 3. 한 번 실행할 때의 흐름

도서관 샘플을 `gemma4:12b`로 돌릴 때 실제로 일어나는 일입니다.

```mermaid
sequenceDiagram
    participant P as 파이프라인
    participant M as Ollama (gemma4:12b)
    P->>P: load: 2860자, ko, 청크 1개
    P->>M: extract (청크 1/1)
    M-->>P: 요구사항 14개 (NFR-01은 testable=false)
    loop 테스트 가능한 요구사항 13개
        P->>M: generate (FR-01 … NFR-04)
        M-->>P: TC 목록 (JSON)
        P->>P: 스키마·언어 검사, TC ID 부여
    end
    P->>P: validate: 중복 0, 커버리지 100%, 부족 0
    P->>P: export: 엑셀 3시트
```

부족한 요구사항이 있으면 `validate` 다음에 아래 루프가 끼어듭니다.

```mermaid
sequenceDiagram
    participant V as validate
    participant G as generate
    participant M as LLM
    V->>V: FR-07: 정상 흐름 TC만 있음 (no_negative)
    V->>G: regen_targets = {FR-07: [no_negative]}, 1회차
    G->>M: 요구사항 + "예외·경계값 TC가 없습니다" + 기존 TC 제목들
    M-->>G: 새 TC
    G->>V: 기존 TC + 새 TC
    V->>V: 다시 검사 → 부족 0 → export
```

## 4. 검증 규칙

**추출 누락 보완** (`graph.extract`)
- 문서에 `### REQ-014 차량 번호 보호`처럼 ID가 적힌 제목 줄이 있으면, 그 ID 목록을 정답으로 보고 추출 결과와 비교합니다.
- 빠진 ID가 있으면 해당 요구사항 블록만 모아 한 번 더 추출합니다. 짧은 입력이라 문서 끝부분을 놓치는 문제를 피할 수 있습니다.
- 다시 보내 찾은 것은 `extract_recovered`, 그래도 없는 것은 `extract_missing`으로 RunLog에 남기고 상태를 `partial`로 둡니다. 조용히 ok로 끝내지 않습니다.
- 제목 줄에 ID가 없는 문서(PURE 데이터셋 일부 등)에는 적용하지 않습니다. `pipeline.recover_missing_requirements: false`로 끌 수 있습니다.

검증은 일부러 LLM에게 맡기지 않았습니다. 같은 입력이면 항상 같은 판정이 나와야 회차별로 비교하고 테스트할 수 있기 때문입니다.

**중복** (`validation.find_duplicates`)
- 같은 요구사항의 TC끼리만 비교합니다.
- 사전조건 + 절차 + 기대결과를 이어 붙여 문자열 유사도(difflib)를 계산하고, 0.9 이상이면 중복으로 봅니다.
- 단, **숫자나 따옴표 값이 다르면 중복이 아닙니다.** "검색어 1자"와 "검색어 51자"는 문장이 거의 같지만 서로 다른 경계값 테스트이기 때문입니다. 이 예외가 없을 때는 경계값 TC 16개가 중복으로 잘못 지워졌고, 넣은 뒤에는 진짜 중복 3개만 남았습니다.

**커버리지** (`validation.check_coverage`)

| 부족 유형 | 조건 | 처리 |
|---|---|---|
| `no_tc` | 테스트 가능한데 TC가 하나도 없음 | 재생성. 끝까지 남으면 `partial` |
| `no_negative` | 기능 요구사항인데 정상 흐름(positive) TC만 있음 | 재생성. 끝까지 남으면 경고(`coverage_warning`)만 남김 |

**근거 없는 숫자** (`validation.invented_numbers`)
- TC에 나온 숫자가 원문 요구사항에서 나올 수 없는 값이면 지어낸 것으로 봅니다. 모델 비교에서 qwen2.5:7b는 TC의 38%에서, gemma4:12b도 6%에서 "정지 기간 30일 이상", "최대 10명 예약" 같은 없는 규칙을 만들었습니다.
- 허용: 원문 숫자와 그 ±1 경계값(소수는 마지막 자리 ±1, TLS 1.2 → 1.1), 0과 1, 원문 횟수·개수 이하의 순번(5회 → 1~5회차), 따옴표 안 테스트 데이터, 절차 번호, 요구사항 ID, 시각(23:59, 23시간 59분). 천 단위 쉼표는 지우고 읽고(15,000 → 15000), 금액(원)은 할인·적립 계산 결과처럼 테스트 데이터인 경우가 많아 검사하지 않습니다.
- 근거는 원문 문서의 해당 요구사항 블록과 추출된 설명을 함께 씁니다.
- 처리: 재생성 기회가 남았으면 그 TC를 빼고(`invented_number`), 문제 숫자를 알려 주며 같은 요구사항을 다시 생성합니다. 마지막 회차에도 남으면 지우지 않고 경고(`invented_number_warning`)만 남깁니다. 규칙이 문자열 기반이라 오탐이 있을 수 있어서, 최종 판단은 사람이 하게 남겨 둡니다.
- `pipeline.check_invented_numbers: false`로 끌 수 있습니다. 자동 채점(`grading.py`)도 같은 함수를 써서, 파이프라인이 센 수와 채점 결과가 어긋나지 않습니다.

**최종 상태**

| 상태 | 조건 |
|---|---|
| `ok` | 추출이 모두 성공했고, TC가 없는 요구사항이 없음 |
| `partial` | 일부 청크나 항목의 추출이 실패했거나, 재생성 후에도 TC가 없는 요구사항이 남음 |
| `failed` | 문서를 못 읽었거나, 요구사항을 하나도 추출하지 못했거나, 엑셀 저장에 실패함 |

## 5. LLM 호출 계층

`graph.py`는 `complete_json(task, system, user)` 하나만 압니다. Ollama든 Mock이든 같은 모양입니다.

**OllamaLLM** (`llm/ollama.py`)
- `/api/chat`을 `format: "json"`, `stream: false`로 부릅니다. `num_ctx`와 응답 길이 상한(`num_predict`)을 매번 보냅니다.
- **보내기 전에 프롬프트 길이를 검사합니다.** `num_ctx`에서 응답 몫을 뺀 범위를 넘으면 보내지 않고 바로 실패합니다. 잘린 프롬프트로 그럴듯한 결과가 나오는 것을 막기 위해서입니다.
- 재시도 기준은 아래와 같습니다.

| 상황 | 처리 |
|---|---|
| 연결 실패, 타임아웃, 5xx, 깨진 JSON | 1초, 2초, 4초…로 간격을 늘리며 재시도 (`max_retries`) |
| 400, 401, 403, 404, 405, 413, 422 | 다시 보내도 같으니 바로 실패. 404면 `ollama list`, `ollama pull` 안내를 붙임 |
| 400 "does not support thinking" | `think` 옵션을 빼고 한 번 다시 보내고, 이후 호출에서도 뺌 (재시도 횟수는 쓰지 않음) |

- `think: false`가 기본값입니다. qwen3.5, gemma4 같은 생각 모델이 JSON 앞에 긴 추론을 하느라 응답 길이를 다 써 버리는 것을 막습니다.
- 요청은 작업 스레드에서 보내고, 호출한 쪽은 0.2초 간격으로 기다립니다. 이렇게 해야 Windows에서 응답을 기다리는 중에도 Ctrl+C가 바로 먹고, 중단할 때 연결을 닫아 Ollama의 생성도 멈춥니다.

**MockLLM** (`llm/mock.py`, `llm/mock_rules.py`)
- GPU 없는 PC와 CI에서 파이프라인 전체를 돌리기 위한 규칙 기반 클라이언트입니다. `#### FR-01 제목` 형식을 읽어 `[MOCK]` 표시가 붙은 TC를 만듭니다.
- 테스트에서는 응답, 함수, 예외를 작업별로 넣어 실패 상황을 재현합니다. 처리하지 않은 작업이 들어오면 가짜 결과 대신 실패합니다.

## 6. 설계 결정과 이유

| 결정 | 이유 |
|---|---|
| LangGraph로 흐름을 그래프로 명시 | "검증 → 부족하면 다시 생성"이라는 루프와 "실패하면 중단"이라는 분기가 코드 구조에 그대로 드러납니다. 노드 단위로 테스트하기도 쉽습니다. |
| 검증은 LLM이 아니라 코드로 | 같은 입력에 같은 판정이 나와야 회차와 모델을 비교할 수 있습니다. LLM에게 자기 결과를 평가시키면 그 평가도 틀릴 수 있습니다. |
| 재생성은 부족한 요구사항만, 기존 TC 제목과 함께 | 전체를 다시 만들면 시간이 들고 이미 좋은 TC가 바뀝니다. 기존 제목을 함께 주면 겹치는 TC가 줄어듭니다. |
| TC ID는 코드가 부여 | LLM이 매기면 번호가 겹치거나 건너뜁니다. 중복으로 지운 번호를 다시 쓰지 않아야 엑셀을 비교할 때 혼동이 없습니다. |
| 실패는 실패로 기록 | 빈 칸을 그럴듯한 내용으로 채우면 QA 도구로서 신뢰를 잃습니다. 모든 실패는 `RunIssue`로 RunLog 시트와 CLI 요약에 남습니다. |
| 문서 언어에 맞춘 프롬프트와 언어 검사 | qwen2.5:7b가 한국어 문서에 중국어 TC를 80% 섞어 낸 실제 사례가 있었습니다. 번역해서 고치지 않고 결과에서 빼고 기록합니다. |
| 로컬 LLM(Ollama)만 사용 | 사내 요구사항서를 외부 API로 보내기 어려운 환경을 가정했습니다. 16GB GPU 한 장에서 돌아가는 모델을 기본값으로 고른 것도 같은 이유입니다. |
| 기본 모델은 측정으로 결정 | 6개 모델을 같은 조건에서 비교해 `gemma4:12b`를 골랐습니다. 근거는 README의 모델 비교에 있습니다. |
| 설정은 파일 → 로컬 파일 → 환경변수 순서로 덮어쓰기 | 저장소에는 Mock 기본값만 두고, PC마다 다른 모델과 타임아웃은 git에 올라가지 않는 `config/local.yaml`에 둡니다. |

## 7. 실제로 겪은 실패와 대응

| 증상 | 원인 | 대응 |
|---|---|---|
| 모델 이름이 틀렸는데 같은 요청을 계속 재시도함 | 404도 재시도 대상이었음 | 재시도하지 않을 상태 코드를 정하고, 404에는 설치 안내를 붙임 |
| CPU에서 수십 분 동안 아무 출력이 없음 | 진행 로그가 없었고, JSON 모드에서 모델이 공백을 끝없이 출력하기도 함 | 호출마다 진행 로그를 남기고, `num_predict`로 응답 길이에 상한을 둠 |
| 한국어 문서에 중국어 TC 47/59개 | 영어 프롬프트와 모델 성향 | 한국어 프롬프트, 한자 금지 규칙, 언어 검사 |
| 상태는 ok인데 요구사항 14개 중 13개가 사라짐 | 모델이 `ambiguity: null`을 보냈고, 스키마 오류가 조용히 버려짐 | null은 기본값으로 처리하고, 추출 스키마 오류가 있으면 `partial`로 표시 |
| 경계값 TC가 중복으로 지워짐 | 문자열 유사도만으로 판정함 | 숫자·따옴표 값이 다르면 중복이 아닌 것으로 봄 |
| Windows에서 Ctrl+C로 멈추지 않음 | 응답을 기다리는 동안 메인 스레드가 신호를 받지 못함 | 작업 스레드에서 요청하고, 0.2초 간격으로 기다림 |
| qwen3.5, gemma4가 재시도 끝에 모두 실패 | 생각 모델이 추론에 응답 길이를 다 씀 | `think: false` 기본값, 지원하지 않는 모델은 자동으로 옵션을 뺌 |
| 1.5b 모델이 요구사항 4개를 놓쳤는데 상태는 ok | 정답 목록이 없어서 누락을 알 수 없음 | 벤치마크에 정답 ID 기준 재현율을 추가 |
| 요구사항을 복사만 하는 Mock 템플릿이 커버율 88% | 많은 정답 포인트가 요구사항 문장 자체에 들어 있음 | 요구사항 문장으로 맞출 수 없는 "심화 포인트"를 따로 집계 |
| 요구사항 14개 추출 응답이 3회 모두 중간에 잘림 | 응답 길이 제한(`num_predict` 2048)에 걸렸는데, 같은 한도로 재시도함 | `done_reason: length`를 감지해 오류에 밝히고, 다음 시도에서 컨텍스트 안에서 한도를 2배로 늘림 |
| gemma4:12b가 주차 문서의 마지막 요구사항(REQ-014)을 6회 중 3회 놓침, 상태는 ok | 긴 출력 끝부분을 빠뜨리는데, 누락을 확인하는 단계가 없었음 | 제목 줄 ID와 추출 결과를 비교해 빠진 블록만 다시 추출, 그래도 없으면 `partial` |
| 한 문서에서만 요구사항 14개 중 13개가 스키마 오류 | 처음엔 "(우선순위: 상)" 표기 탓으로 추정했으나, RunLog를 보니 모델이 REQ-002부터 `title`을 빠뜨림 | title이 없으면 다른 키 → 문서 제목 줄 → 설명 앞부분 순으로 채우고 `schema_repaired`로 기록. 추정으로 넣은 한글 표기 변환은 방어 코드로 둠 |

## 8. 모듈 구조

```
src/srs_qa_agent/
├── __main__.py      CLI: 실행, 요약 출력, Ctrl+C 처리
├── benchmark.py     모델 × 문서 × 재생성 on/off 비교, 이어서 실행
├── config.py        설정 모델, YAML·환경변수 병합
├── graph.py         LangGraph 노드와 분기, run_pipeline
├── parsing.py       md/txt/docx 읽기, docx → 마크다운, 청크 분할
├── language.py      언어 감지, 한자 검사
├── prompts.py       추출·생성·재생성 프롬프트 (ko/en)
├── schemas.py       Requirement, TestCase, RunIssue, LLMCallRecord
├── validation.py    중복 판정, 커버리지 검사, 근거 없는 숫자
├── grading.py       정답 테스트 포인트 기반 자동 채점
├── excel.py         엑셀 3시트 출력
└── llm/
    ├── base.py      공통 인터페이스, 오류, 프롬프트 길이 검사
    ├── ollama.py    재시도·타임아웃·think·Ctrl+C 처리
    ├── mock.py      테스트용 클라이언트
    └── mock_rules.py  규칙 기반 Mock (GPU 없는 PC, CI)
app/streamlit_app.py  화면
tests/                pytest 131개 (CI: Ubuntu·Windows × Python 3.11·3.12)
├── test_grading_regression.py  Mock 기준선 채점 회귀 검사
└── conftest.py       Allure 보고서용 기능 분류
scripts/mock_grade_summary.py  Mock 채점 표 (Actions 실행 요약)
```

## 9. CI

| 작업 | 하는 일 |
|---|---|
| `test` | Ubuntu·Windows × Python 3.11·3.12에서 pytest. 실제 LLM 없이 Mock과 가짜 응답만 씁니다. |
| `report` | Mock 채점 표를 실행 요약에 붙이고, pytest 결과로 Allure 보고서를 만들어 artifact로 올립니다. |
| `real-llm` (별도 워크플로) | 주 1회·수동 실행. Ollama + `qwen2.5:1.5b`로 샘플 1개를 끝까지 돌리고 채점합니다. LLM 호출이 끝내 실패하면 작업 실패, 품질 수치는 기록만 합니다. |
| `deploy-report` | main push 때만 Allure 보고서를 GitHub Pages(https://titanglow.github.io/srs-qa-agent/)에 배포합니다. |

채점 회귀 검사는 Mock 모드의 채점 결과(요구사항 수, 테스트 포인트, 심화 포인트, 근거 없는 숫자)를 기준선과 비교합니다. Mock은 결정적이라, 숫자가 바뀌면 채점 규칙이나 파이프라인이 바뀐 것입니다. 의도한 변경이면 기준선을 고치고 README에 이유를 적습니다.
