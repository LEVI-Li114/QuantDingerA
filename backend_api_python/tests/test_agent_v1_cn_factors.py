from app.routes.agent_v1 import markets as markets_module
from app.utils import agent_auth


class _FakeCollector:
    def _get_fundamental(self, market, symbol):
        assert market == "CNStock"
        return {"revenue_growth": 12.5, "profit_margin": 14.0, "pe_ratio": 18.2, "pb_ratio": 3.8}

    def _get_a_share_market_context(self, symbol):
        return {
            "symbol": symbol,
            "exchange": "SZSE",
            "board": "ChiNext",
            "industry": "新能源",
            "turnover_rate": 7.3,
            "paused": False,
            "is_st": False,
        }

    def _build_a_share_factor_snapshot(self, symbol, price_data, indicators, fundamental, market_context):
        assert price_data["price"] > 0
        assert market_context["board"] == "ChiNext"
        return {
            "symbol": symbol,
            "overall_score": 11.4,
            "liquidity": {"score": 5.2},
            "quality": {"score": 4.7},
        }


def _fake_token_row() -> dict:
    return {
        "id": 101,
        "user_id": 7,
        "name": "reader",
        "scopes": "R",
        "markets": "*",
        "instruments": "*",
        "paper_only": True,
        "rate_limit_per_min": 60,
        "status": "active",
        "expires_at": None,
    }


def _bearer() -> dict:
    return {"Authorization": "Bearer qd_agent_TESTTOKEN12345"}


def test_agent_v1_cn_factors_route(client, monkeypatch):
    agent_auth._schema_ready = True
    monkeypatch.setattr(agent_auth, "_lookup_token", lambda raw: _fake_token_row())
    monkeypatch.setattr(agent_auth, "_touch_token_last_used", lambda *_: None)
    monkeypatch.setattr(agent_auth, "_audit", lambda *a, **kw: None)
    monkeypatch.setattr(markets_module, "get_market_data_collector", lambda: _FakeCollector())
    monkeypatch.setattr(
        markets_module._kline_service,
        "get_realtime_price",
        lambda market, symbol: {"price": 24.6, "changePercent": 3.1},
    )

    resp = client.get("/api/agent/v1/markets/cn/factors?symbol=300750", headers=_bearer())
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == 0
    assert payload["data"]["market"] == "CNStock"
    assert payload["data"]["market_context"]["board"] == "ChiNext"
    assert payload["data"]["factor_snapshot"]["overall_score"] == 11.4


def test_agent_v1_cn_factors_rejects_missing_symbol(client, monkeypatch):
    agent_auth._schema_ready = True
    monkeypatch.setattr(agent_auth, "_lookup_token", lambda raw: _fake_token_row())
    monkeypatch.setattr(agent_auth, "_touch_token_last_used", lambda *_: None)
    monkeypatch.setattr(agent_auth, "_audit", lambda *a, **kw: None)

    resp = client.get("/api/agent/v1/markets/cn/factors", headers=_bearer())
    assert resp.status_code == 400
    payload = resp.get_json()
    assert payload["code"] == 400
    assert "symbol" in payload["message"]


def test_agent_v1_cn_factors_batch_route(client, monkeypatch):
    agent_auth._schema_ready = True
    monkeypatch.setattr(agent_auth, "_lookup_token", lambda raw: _fake_token_row())
    monkeypatch.setattr(agent_auth, "_touch_token_last_used", lambda *_: None)
    monkeypatch.setattr(agent_auth, "_audit", lambda *a, **kw: None)
    monkeypatch.setattr(markets_module, "get_market_data_collector", lambda: _FakeCollector())
    monkeypatch.setattr(
        markets_module._kline_service,
        "get_realtime_price",
        lambda market, symbol: {"price": 24.6 if symbol == "300750" else 18.8, "changePercent": 3.1},
    )

    resp = client.get(
        "/api/agent/v1/markets/cn/factors/batch?symbols=300750,000001,300750",
        headers=_bearer(),
    )
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == 0
    assert payload["data"]["market"] == "CNStock"
    assert payload["data"]["count"] == 2
    assert payload["data"]["items"][0]["symbol"] == "300750"
    assert payload["data"]["items"][1]["symbol"] == "000001"
