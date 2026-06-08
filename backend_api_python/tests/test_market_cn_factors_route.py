from app.routes import market as market_module


class _FakeCollector:
    def _get_fundamental(self, market, symbol):
        assert market == "CNStock"
        return {"revenue_growth": 18.0, "profit_margin": 15.0, "pe_ratio": 22.0, "pb_ratio": 4.5}

    def _get_a_share_market_context(self, symbol):
        return {
            "symbol": symbol,
            "exchange": "SSE",
            "board": "MainBoard",
            "industry": "白酒",
            "turnover_rate": 5.8,
            "turnover_rate_f": 8.1,
            "volume_ratio": 1.7,
            "amount": 250000.0,
            "market_cap": 2300000.0,
            "circ_mv": 1800000.0,
            "high_limit": 1800.0,
            "low_limit": 1500.0,
            "paused": False,
            "is_st": False,
        }

    def _build_a_share_factor_snapshot(self, symbol, price_data, indicators, fundamental, market_context):
        return {
            "symbol": symbol,
            "overall_score": 14.2,
            "liquidity": {"score": 6.0},
            "limit_structure": {"score": -1.0},
            "quality": {"score": 7.0},
            "board_profile": {"score": 2.0},
        }


def test_market_cn_factors_route(client, monkeypatch):
    monkeypatch.setattr(market_module, "get_market_data_collector", lambda: _FakeCollector())
    monkeypatch.setattr(
        market_module.kline_service,
        "get_realtime_price",
        lambda market, symbol: {"price": 1680.0, "changePercent": 1.6},
    )

    resp = client.get("/api/market/cn/factors?symbol=600519")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == 1
    assert payload["data"]["market"] == "CNStock"
    assert payload["data"]["market_context"]["board"] == "MainBoard"
    assert payload["data"]["factor_snapshot"]["overall_score"] == 14.2


def test_market_cn_factors_batch_route(client, monkeypatch):
    monkeypatch.setattr(market_module, "get_market_data_collector", lambda: _FakeCollector())
    monkeypatch.setattr(
        market_module.kline_service,
        "get_realtime_price",
        lambda market, symbol: {"price": 1680.0 if symbol == "600519" else 12.3, "changePercent": 1.6},
    )

    resp = client.get("/api/market/cn/factors/batch?symbols=600519,000001,600519")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == 1
    assert payload["data"]["market"] == "CNStock"
    assert payload["data"]["count"] == 2
    assert payload["data"]["items"][0]["symbol"] == "600519"
    assert payload["data"]["items"][1]["symbol"] == "000001"


def test_market_cn_factors_route_uses_cache_and_force_refresh(client, monkeypatch):
    calls = {"price": 0}
    symbol = "688001"
    cache_key = market_module._cn_factor_cache_key(symbol)
    market_module.cache.delete(cache_key)

    monkeypatch.setattr(market_module, "get_market_data_collector", lambda: _FakeCollector())

    def _price(market, req_symbol):
        calls["price"] += 1
        return {"price": 1680.0 + calls["price"], "changePercent": 1.6}

    monkeypatch.setattr(market_module.kline_service, "get_realtime_price", _price)

    try:
        resp1 = client.get(f"/api/market/cn/factors?symbol={symbol}")
        resp2 = client.get(f"/api/market/cn/factors?symbol={symbol}")
        resp3 = client.get(f"/api/market/cn/factors?symbol={symbol}&force=1")

        assert resp1.status_code == 200
        assert resp2.status_code == 200
        assert resp3.status_code == 200
        assert calls["price"] == 2

        payload1 = resp1.get_json()["data"]
        payload2 = resp2.get_json()["data"]
        payload3 = resp3.get_json()["data"]
        assert payload1["factor_snapshot"]["overall_score"] == payload2["factor_snapshot"]["overall_score"]
        assert payload3["market_context"]["symbol"] == symbol
    finally:
        market_module.cache.delete(cache_key)


def test_market_cn_universe_ranks_by_factor_score(client, monkeypatch):
    monkeypatch.setattr(
        market_module,
        "seed_get_hot_symbols",
        lambda market, limit=10: [
            {"market": "CNStock", "symbol": "600519", "name": "贵州茅台"},
            {"market": "CNStock", "symbol": "300750", "name": "宁德时代"},
        ],
    )

    def _fake_payload(symbol, force_refresh=False):
        score = 21.5 if symbol == "300750" else 14.2
        return {
            "symbol": symbol,
            "market": "CNStock",
            "market_context": {"board": "MainBoard"},
            "factor_snapshot": {"overall_score": score},
        }

    monkeypatch.setattr(market_module, "_build_cn_factor_payload", _fake_payload)

    resp = client.get("/api/market/cn/universe?limit=2")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == 1
    items = payload["data"]["items"]
    assert items[0]["symbol"] == "300750"
    assert items[1]["symbol"] == "600519"
