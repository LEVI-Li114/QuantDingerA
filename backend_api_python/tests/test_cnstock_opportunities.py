from app.data_providers import opportunities as opp


def test_analyze_opportunities_local_stocks_uses_factor_snapshot(monkeypatch):
    monkeypatch.setattr(opp, "get_cached", lambda key: None)
    monkeypatch.setattr(opp, "set_cached", lambda key, value, ttl=3600: None)
    monkeypatch.setattr(
        opp,
        "fetch_local_stock_opportunity_prices",
        lambda market, limit=25: [
            {
                "symbol": "600519",
                "name": "贵州茅台",
                "price": 1680.0,
                "change": 1.8,
                "market": "CNStock",
                "factor_snapshot": {
                    "overall_score": 16.0,
                    "liquidity": {"score": 7.0},
                    "limit_structure": {"score": -1.0},
                    "quality": {"score": 8.0},
                },
            }
        ],
    )

    out = []
    opp.analyze_opportunities_local_stocks(out, "CNStock")
    assert len(out) == 1
    assert out[0]["signal"] == "bullish_quality"
    assert out[0]["opportunity_score"] > abs(out[0]["change_24h"])
    assert "因子评分" in out[0]["reason"]
    assert out[0]["opportunity_context"]["overall_factor_score"] == 16.0
    assert out[0]["opportunity_context"]["liquidity_score"] == 7.0


def test_analyze_opportunities_local_stocks_falls_back_without_factor(monkeypatch):
    monkeypatch.setattr(opp, "get_cached", lambda key: None)
    monkeypatch.setattr(opp, "set_cached", lambda key, value, ttl=3600: None)
    monkeypatch.setattr(
        opp,
        "fetch_local_stock_opportunity_prices",
        lambda market, limit=25: [
            {
                "symbol": "000001",
                "name": "平安银行",
                "price": 12.0,
                "change": -3.2,
                "market": "CNStock",
            }
        ],
    )

    out = []
    opp.analyze_opportunities_local_stocks(out, "CNStock")
    assert len(out) == 1
    assert out[0]["signal"] in ("oversold", "bearish_momentum")
    assert "factor_snapshot" in out[0]
    assert out[0]["opportunity_context"] == {}
