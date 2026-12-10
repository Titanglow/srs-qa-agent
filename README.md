# SRS QA Agent

[![CI](https://github.com/Titanglow/srs-qa-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Titanglow/srs-qa-agent/actions/workflows/ci.yml)

요구사항 명세서(SRS)를 넣으면 로컬 LLM이 요구사항을 추출하고, 테스트케이스(TC)를 생성·검증해 엑셀로 내보내는 LangGraph 에이전트입니다.

> 현재 상태: **1단계(뼈대) 완료**. 아직 요구사항 추출과 TC 생성은 동작하지 않습니다.

## 무엇을

- SRS 문서(md, docx)에서 요구사항을 구조화된 데이터로 추출
- 요구사항별 테스트케이스 생성 (정상 / 예외 / 경계값 / 비기능)
- 커버리지·중복 검증 후, 기준에 못 미치면 부족한 부분만 재생성
- 결과를 엑셀 TC 양식으로 내보내기 ([양식](docs/tc_template.md))

## 왜

- TC 초안 작성은 요구사항을 한 줄씩 읽고 옮기는 반복 작업이라 시간이 많이 들고, 빠뜨린 요구사항을 찾기 어렵습니다.
- 사내 문서를 외부 API로 보내기 어려운 환경을 가정해 **로컬 LLM(Ollama)** 만 사용합니다.
- LLM 출력을 그대로 믿지 않고, **검증 → 재생성 분기**를 그래프로 명시해 품질 기준을 코드로 관리합니다.
- LLM 호출이 실패하면 실패로 기록합니다. 그럴듯한 가짜 결과로 덮지 않습니다.

## 결과 (수치)

아직 측정 전입니다. 4단계에서 아래 지표를 모델별로 측정해 채웁니다.

| 모델 | 요구사항 커버리지 | 중복률 | 스키마 실패율 | 평균 재생성 횟수 | 소요 시간 |
|---|---|---|---|---|---|
| (측정 전) | - | - | - | - | - |

## 설계 (계획)

```mermaid
flowchart LR
    A[문서 파싱] --> B[요구사항 추출]
    B --> C[TC 생성]
    C --> D[커버리지·중복 검증]
    D -- 기준 충족 --> E[엑셀 내보내기]
    D -- 기준 미달, 횟수 남음 --> C
    D -- 기준 미달, 횟수 소진 --> F[미달 항목 표시 후 내보내기]
```

## 실행

```bash
git clone https://github.com/Titanglow/srs-qa-agent.git
cd srs-qa-agent
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -e ".[dev]"
pytest
```

### 설정

기본값은 [`config/default.yaml`](config/default.yaml)이며 **Mock 모드**라 GPU 없이 돌아갑니다.

Ollama를 쓰려면 [`config/ollama.example.yaml`](config/ollama.example.yaml)을 `config/local.yaml`로 복사한 뒤:

```bash
set SRS_QA_CONFIG=config/local.yaml      # Windows cmd
$env:SRS_QA_CONFIG="config/local.yaml"   # PowerShell
```

개별 값은 환경변수로도 덮어쓸 수 있습니다: `SRS_QA_LLM__MODEL=qwen3:8b`, `SRS_QA_LLM__NUM_CTX=16384`.

LLM 호출 관리:
- 요청 전에 프롬프트 길이를 추정해 `num_ctx`를 넘으면 호출하지 않고 오류로 처리
- 타임아웃·연결 오류·잘못된 JSON 응답은 지수 백오프로 재시도, 끝내 실패하면 `LLMError`

## 로드맵

- [x] 1단계: 저장소 구조, 설정, Mock/Ollama 클라이언트, TC 스키마, 샘플 SRS, 테스트·CI
- [ ] 2단계: md 입력 → 요구사항 추출 → TC 생성 → 엑셀 출력 (LangGraph 직선 흐름)
- [ ] 3단계: 커버리지·중복 검증과 재생성 분기, docx 입력, Streamlit UI
- [ ] 4단계: 모델별 비교 실험과 결과 수치

## 데이터

회사 코드·문서·데이터는 사용하지 않습니다. 직접 만든 가상 SRS와 공개 데이터셋(PURE, CC BY 4.0)만 사용합니다. 자세한 출처는 [data/README.md](data/README.md)에 있습니다.

## 라이선스

MIT
