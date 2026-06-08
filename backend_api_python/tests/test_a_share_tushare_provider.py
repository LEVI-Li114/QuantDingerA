from app.market_domains.a_share.providers.tushare_provider import TushareAShareProvider


def test_tushare_provider_company_and_fundamental_mapping(monkeypatch):
    provider = TushareAShareProvider()
    provider.token = "test-token"

    def fake_call(api_name, params=None, fields=""):
        if api_name == "stock_basic":
            return [{
                "ts_code": "600519.SH",
                "symbol": "600519",
                "name": "贵州茅台",
                "industry": "白酒",
                "market": "主板",
                "list_date": "20010827",
                "exchange": "SSE",
            }]
        if api_name == "daily_basic":
            return [{
                "ts_code": "600519.SH",
                "trade_date": "20260515",
                "close": 1666.0,
                "turnover_rate": 1.23,
                "turnover_rate_f": 1.45,
                "volume_ratio": 0.88,
                "pe": 25.5,
                "pb": 8.1,
                "ps_ttm": 10.2,
                "total_mv": 20999.0,
                "circ_mv": 18888.0,
            }]
        return []

    monkeypatch.setattr(provider, "_call", fake_call)

    company = provider.get_company("600519")
    assert company["name"] == "贵州茅台"
    assert company["board"] == "MainBoard"
    assert company["exchange"] == "SSE"

    fund = provider.get_fundamental("600519")
    assert fund is not None
    assert fund.pe_ratio == 25.5
    assert fund.pb_ratio == 8.1
    assert fund.raw["turnover_rate"] == 1.23


def test_tushare_provider_daily_and_weekly_bar_conversion(monkeypatch):
    provider = TushareAShareProvider()
    provider.token = "test-token"

    monkeypatch.setattr(
        provider,
        "_fetch_daily_dataframe",
        lambda symbol, start_date, end_date, adjust: __import__("pandas").DataFrame([
            {"trade_date": "20260512", "dt": __import__("pandas").Timestamp("2026-05-12T00:00:00Z"), "open": 10, "high": 11, "low": 9, "close": 10.5, "vol": 100, "amount": 1000, "adj_factor": 1.0},
            {"trade_date": "20260513", "dt": __import__("pandas").Timestamp("2026-05-13T00:00:00Z"), "open": 10.5, "high": 11.5, "low": 10.2, "close": 11.0, "vol": 120, "amount": 1200, "adj_factor": 1.0},
            {"trade_date": "20260514", "dt": __import__("pandas").Timestamp("2026-05-14T00:00:00Z"), "open": 11.0, "high": 11.2, "low": 10.8, "close": 10.9, "vol": 90, "amount": 950, "adj_factor": 1.0},
            {"trade_date": "20260515", "dt": __import__("pandas").Timestamp("2026-05-15T00:00:00Z"), "open": 10.9, "high": 11.8, "low": 10.7, "close": 11.7, "vol": 180, "amount": 1600, "adj_factor": 1.0},
        ]),
    )

    daily = provider.get_bars("600519", "1D", 10)
    assert len(daily) == 4
    assert daily[-1].close == 11.7

    weekly = provider.get_bars("600519", "1W", 10)
    assert len(weekly) == 1
    assert weekly[0].open == 10.0
    assert weekly[0].high == 11.8
    assert weekly[0].low == 9.0
    assert weekly[0].close == 11.7
