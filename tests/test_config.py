import pytest
from pydantic import ValidationError

from srs_qa_agent.config import load_config


def test_default_is_mock_mode():
    cfg = load_config(env={})
    assert cfg.llm.provider == "mock"
    assert cfg.llm.num_ctx > cfg.llm.reserve_output_tokens


def test_yaml_file_overrides_default(tmp_path):
    f = tmp_path / "local.yaml"
    f.write_text("llm:\n  provider: ollama\n  model: test-model\n", encoding="utf-8")
    cfg = load_config(path=f, env={})
    assert cfg.llm.provider == "ollama"
    assert cfg.llm.model == "test-model"
    assert cfg.llm.timeout_s == 120  # 지정하지 않은 값은 기본값 유지


def test_config_path_from_env(tmp_path):
    f = tmp_path / "local.yaml"
    f.write_text("pipeline:\n  max_regen_rounds: 5\n", encoding="utf-8")
    cfg = load_config(env={"SRS_QA_CONFIG": str(f)})
    assert cfg.pipeline.max_regen_rounds == 5


def test_env_vars_override_file(tmp_path):
    f = tmp_path / "local.yaml"
    f.write_text("llm:\n  model: from-file\n", encoding="utf-8")
    env = {"SRS_QA_LLM__MODEL": "from-env", "SRS_QA_LLM__NUM_CTX": "4096"}
    cfg = load_config(path=f, env=env)
    assert cfg.llm.model == "from-env"
    assert cfg.llm.num_ctx == 4096


def test_invalid_provider_rejected():
    with pytest.raises(ValidationError):
        load_config(env={"SRS_QA_LLM__PROVIDER": "openai"})
