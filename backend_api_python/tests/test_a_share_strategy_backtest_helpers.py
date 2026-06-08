from app.routes.strategy import _extract_cnstock_symbol, _build_a_share_strategy_context, _postprocess_a_share_strategy_code
from app.routes.backtest import _validate_a_share_backtest_request, _build_a_share_backtest_context, _build_a_share_backtest_diagnostics


def test_extract_cnstock_symbol_from_prompt():
    assert _extract_cnstock_symbol("请帮我分析 600519 的 A股策略") == "600519"
    assert _extract_cnstock_symbol("看看 SZ300750 是否适合趋势策略") == "SZ300750"
    assert _extract_cnstock_symbol("AAPL strategy") == ""


def test_validate_a_share_backtest_request_rejects_short_and_leverage():
    assert "long" in _validate_a_share_backtest_request("CNStock", "short", 1, lang="en-US").lower()
    assert "1 倍" in _validate_a_share_backtest_request("CNStock", "long", 2, lang="zh-CN")
    assert _validate_a_share_backtest_request("CNStock", "long", 1, lang="zh-CN") == ""
    assert _validate_a_share_backtest_request("USStock", "short", 3, lang="zh-CN") == ""


def test_build_a_share_strategy_context_mentions_constraints(monkeypatch):
    class _FakeOrchestrator:
        def get_market_context(self, symbol):
            assert symbol == "600519"
            return {
                "board": "MainBoard",
                "industry": "白酒",
                "turnover_rate": 5.4,
                "volume_ratio": 1.87,
                "is_st": False,
                "paused": False,
            }

    class _FakeCollector:
        def _build_a_share_factor_snapshot(self, symbol, price_data, indicators, fundamental, market_context):
            return {"overall_score": 16.8, "board": "MainBoard", "industry": "白酒"}

    monkeypatch.setattr(
        "app.market_domains.a_share.orchestrator.AShareOrchestrator",
        _FakeOrchestrator,
    )
    monkeypatch.setattr(
        "app.services.market_data_collector.get_market_data_collector",
        lambda: _FakeCollector(),
    )

    text = _build_a_share_strategy_context(
        market="CNStock",
        symbol="600519",
        prompt="帮我生成贵州茅台策略",
        analysis_result={
            "decision": "HOLD",
            "confidence": 58,
            "trading_plan": {"entry_price": 1500, "stop_loss": 1420, "take_profit": 1650},
        },
        lang="zh-CN",
    )
    assert "A股策略上下文" in text
    assert "T+1" in text
    assert "因子总分" in text
    assert "减少默认做空假设" in text


def test_build_a_share_backtest_context_returns_compact_fields(monkeypatch):
    class _FakeOrchestrator:
        def get_market_context(self, symbol):
            assert symbol == "300750"
            return {
                "board": "ChiNext",
                "industry": "新能源",
                "turnover_rate": 8.1,
                "volume_ratio": 2.05,
                "is_st": False,
                "paused": False,
            }

    class _FakeCollector:
        def _build_a_share_factor_snapshot(self, symbol, price_data, indicators, fundamental, market_context):
            return {"overall_score": 22.5, "board": "ChiNext", "industry": "新能源"}

    monkeypatch.setattr(
        "app.market_domains.a_share.orchestrator.AShareOrchestrator",
        _FakeOrchestrator,
    )
    monkeypatch.setattr(
        "app.services.market_data_collector.get_market_data_collector",
        lambda: _FakeCollector(),
    )

    ctx = _build_a_share_backtest_context("300750", lang="zh-CN")
    assert ctx["board"] == "ChiNext"
    assert ctx["industry"] == "新能源"
    assert ctx["overall_factor_score"] == 22.5
    assert "T+1" in ctx["market_rules"]


def test_build_a_share_backtest_diagnostics_summary():
    diag = _build_a_share_backtest_diagnostics(
        {
            "a_share_diagnostics": {
                "t_plus_one_block_count": 2,
                "limit_up_block_count": 1,
                "limit_down_block_count": 3,
                "paused_block_count": 0,
            }
        },
        lang="zh-CN",
    )
    assert diag["t_plus_one_block_count"] == 2
    assert "T+1" in diag["summary"]
    assert "跌停拦截卖出 3 次" in diag["summary"]


def test_postprocess_a_share_strategy_code_prepends_guardrails():
    code, meta = _postprocess_a_share_strategy_code(
        "def on_init(ctx):\n    pass\n\ndef on_bar(ctx, bar):\n    pass",
        market="CNStock",
        prompt="给我 600519 的策略",
        symbol="600519",
    )
    assert code.startswith("# A-share guardrails:")
    assert meta["market"] == "CNStock"
    assert meta["long_only_hint"] is True
