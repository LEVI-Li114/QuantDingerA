from app.market_domains.a_share.models import AShareBar, AShareQuote
from app.market_domains.a_share.orchestrator import AShareOrchestrator


class _EmptyProvider:
    name = "empty"

    def get_quote(self, symbol):
        return None

    def get_bars(self, symbol, timeframe, limit, before_time=None, after_time=None, adjust="qfq"):
        return []

    def get_fundamental(self, symbol):
        return None

    def get_company(self, symbol):
        return None


class _QuoteProvider(_EmptyProvider):
    name = "quote"

    def get_quote(self, symbol):
        return AShareQuote(symbol="SH600519", name="贵州茅台", last=123.45, source=self.name)


class _BarProvider(_EmptyProvider):
    name = "bars"

    def get_bars(self, symbol, timeframe, limit, before_time=None, after_time=None, adjust="qfq"):
        return [
            AShareBar(time=1, open=1, high=2, low=0.5, close=1.5, volume=100, source=self.name)
        ]


def test_orchestrator_quote_fallback():
    o = AShareOrchestrator()
    o.tencent = _EmptyProvider()
    o.akshare = _QuoteProvider()
    o.yfinance = _EmptyProvider()

    out = o.get_quote("600519")
    assert out["last"] == 123.45
    assert out["source"] == "quote"


def test_orchestrator_bar_fallback(monkeypatch):
    o = AShareOrchestrator()
    o.tencent = _EmptyProvider()
    o.akshare = _BarProvider()
    o.yfinance = _EmptyProvider()

    monkeypatch.setattr(o, "_providers_for_timeframe", lambda timeframe: (o.tencent, o.akshare, o.yfinance))
    out = o.get_kline("600519", "1m", 10)
    assert len(out) == 1
    assert out[0]["close"] == 1.5
    assert out[0]["source"] == "bars"


def test_orchestrator_market_context_merges_layers(monkeypatch):
    o = AShareOrchestrator()
    monkeypatch.setattr(
        o,
        "get_quote",
        lambda symbol: {
            "name": "贵州茅台",
            "amount": 123456.0,
            "turnoverRate": 2.3,
            "highLimit": 1800.0,
            "lowLimit": 1500.0,
            "paused": False,
            "isST": False,
        },
    )
    monkeypatch.setattr(
        o,
        "get_company",
        lambda symbol: {"industry": "白酒", "name": "贵州茅台"},
    )
    monkeypatch.setattr(
        o,
        "get_fundamental",
        lambda symbol: {
            "market_cap": 20000.0,
            "pe_ratio": 25.0,
            "raw": {"volume_ratio": 1.9, "circ_mv": 18000.0, "turnover_rate_f": 2.8},
        },
    )

    ctx = o.get_market_context("600519")
    assert ctx["name"] == "贵州茅台"
    assert ctx["industry"] == "白酒"
    assert ctx["turnover_rate"] == 2.3
    assert ctx["turnover_rate_f"] == 2.8
    assert ctx["volume_ratio"] == 1.9
    assert ctx["circ_mv"] == 18000.0
    assert ctx["market_cap"] == 20000.0
