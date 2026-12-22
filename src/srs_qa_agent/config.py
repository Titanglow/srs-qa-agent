"""설정 로딩.

우선순위 (뒤가 앞을 덮어씀):
1. config/default.yaml
2. SRS_QA_CONFIG 환경변수가 가리키는 YAML 파일 (선택)
3. SRS_QA_<섹션>__<키> 형식의 환경변수 (예: SRS_QA_LLM__PROVIDER=ollama)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal, Mapping

import yaml
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "default.yaml"
ENV_PREFIX = "SRS_QA_"
ENV_CONFIG_PATH = "SRS_QA_CONFIG"


class LLMConfig(BaseModel):
    provider: Literal["mock", "ollama"] = "mock"
    model: str = "gemma4:12b"
    base_url: str = "http://localhost:11434"
    num_ctx: int = Field(8192, gt=0)
    timeout_s: float = Field(120, gt=0)
    max_retries: int = Field(2, ge=0)
    temperature: float = Field(0.2, ge=0, le=2)
    chars_per_token: float = Field(2.0, gt=0)
    reserve_output_tokens: int = Field(2048, ge=0)
    # 생각(thinking) 모델(qwen3 계열 등)이 답 전에 긴 추론을 하지 않게 한다.
    # None 이면 Ollama 에 보내지 않고 모델 기본 동작을 따른다.
    think: bool | None = False


class PipelineConfig(BaseModel):
    max_regen_rounds: int = Field(2, ge=0)
    min_coverage: float = Field(1.0, ge=0, le=1)
    duplicate_similarity: float = Field(0.9, ge=0, le=1)
    check_invented_numbers: bool = True
    recover_missing_requirements: bool = True


class AppConfig(BaseModel):
    llm: LLMConfig = LLMConfig()
    pipeline: PipelineConfig = PipelineConfig()


def _deep_merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"설정 파일 최상위는 매핑이어야 합니다: {path}")
    return data


def _env_overrides(env: Mapping[str, str]) -> dict[str, Any]:
    """SRS_QA_LLM__MODEL=x -> {"llm": {"model": "x"}}. 값은 YAML 규칙으로 해석한다."""
    result: dict[str, Any] = {}
    for name, raw in env.items():
        if not name.startswith(ENV_PREFIX) or name == ENV_CONFIG_PATH:
            continue
        parts = name[len(ENV_PREFIX):].lower().split("__")
        if len(parts) != 2 or not all(parts):
            continue
        section, key = parts
        result.setdefault(section, {})[key] = yaml.safe_load(raw)
    return result


def load_config(
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> AppConfig:
    env = os.environ if env is None else env
    data = _read_yaml(DEFAULT_CONFIG_PATH)

    extra = path or env.get(ENV_CONFIG_PATH)
    if extra:
        data = _deep_merge(data, _read_yaml(Path(extra)))

    data = _deep_merge(data, _env_overrides(env))
    return AppConfig.model_validate(data)
