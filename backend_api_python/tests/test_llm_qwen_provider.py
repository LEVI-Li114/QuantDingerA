import os

from app.services.llm import LLMProvider, LLMService
from app.utils import config_loader


def test_qwen_provider_selected_explicitly(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "qwen")
    monkeypatch.setenv("QWEN_API_KEY", "qwen-test-key")
    monkeypatch.setenv("QWEN_MODEL", "qwen-plus")
    monkeypatch.setenv("QWEN_BASE_URL", "https://example.qwen/v1")
    monkeypatch.setattr(config_loader, "_config_cache", None)

    svc = LLMService()
    assert svc.provider == LLMProvider.QWEN
    assert svc.get_api_key() == "qwen-test-key"
    assert svc.get_default_model() == "qwen-plus"
    assert svc.get_base_url() == "https://example.qwen/v1"


def test_qwen_model_prefix_detects_provider(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("QWEN_API_KEY", "qwen-test-key")
    monkeypatch.setattr(config_loader, "_config_cache", None)

    svc = LLMService()
    assert svc._detect_provider_from_model("qwen/qwen-plus") == LLMProvider.QWEN
    assert svc._normalize_model_for_provider("qwen/qwen-plus", LLMProvider.QWEN) == "qwen-plus"


def test_qwen_appears_in_available_providers(monkeypatch):
    monkeypatch.setenv("QWEN_API_KEY", "qwen-test-key")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setattr(config_loader, "_config_cache", None)

    providers = LLMService.get_available_providers()
    qwen = next(item for item in providers if item["id"] == "qwen")
    assert qwen["configured"] is True
    assert qwen["default_model"] == "qwen-plus"


def teardown_module():
    config_loader._config_cache = None
    for name in ("LLM_PROVIDER", "QWEN_API_KEY", "QWEN_MODEL", "QWEN_BASE_URL"):
        os.environ.pop(name, None)
