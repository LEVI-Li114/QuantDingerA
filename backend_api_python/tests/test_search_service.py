from app.services.search import SearchService, reset_search_service


def test_search_service_duckduckgo_only_without_api_keys(monkeypatch):
    for key in (
        "TAVILY_API_KEYS",
        "SERPAPI_KEYS",
        "SEARCH_GOOGLE_API_KEY",
        "SEARCH_GOOGLE_CX",
        "SEARCH_BING_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)

    reset_search_service()
    svc = SearchService()
    assert svc.is_available is True
    assert svc.is_duckduckgo_only is True


def test_search_service_not_duckduckgo_only_with_tavily(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEYS", "test-key")
    reset_search_service()

    svc = SearchService()
    assert svc.is_available is True
    assert svc.is_duckduckgo_only is False

    reset_search_service()
