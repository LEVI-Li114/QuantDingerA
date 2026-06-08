from app.services.fast_analysis import FastAnalysisService
from app.services.market_data_collector import MarketDataCollector


def test_a_share_context_score_detail_contains_breakdown():
    svc = FastAnalysisService()
    detail = svc._calculate_a_share_context_score_detail(
        market_context={
            "board": "MainBoard",
            "industry": "半导体",
            "turnover_rate": 8.2,
            "turnover_rate_f": 16.5,
            "volume_ratio": 2.1,
            "high_limit": 110.0,
            "low_limit": 90.0,
            "circ_mv": 2000000.0,
            "is_st": False,
            "paused": False,
        },
        price_data={"price": 108.0},
        indicators={"volume_ratio": 1.9},
        fundamental={"revenue_growth": 22.0},
    )
    assert detail["score"] != 0
    assert isinstance(detail["breakdown"], list)
    assert any(item["group"] == "liquidity" for item in detail["breakdown"])
    assert any(item["group"] == "limit_structure" for item in detail["breakdown"])


def test_objective_score_for_cnstock_exposes_a_share_breakdown():
    svc = FastAnalysisService()
    out = svc._calculate_objective_score(
        {
            "market": "CNStock",
            "indicators": {
                "rsi": {"value": 45},
                "macd": {"signal": "bullish"},
                "moving_averages": {"trend": "uptrend"},
                "volume_ratio": 1.8,
                "trend": "uptrend",
            },
            "fundamental": {
                "pe_ratio": 20,
                "roe": 18,
                "revenue_growth": 15,
                "profit_margin": 12,
            },
            "news": [],
            "macro": {},
            "price": {"price": 108.0, "changePercent": 1.2},
            "market_context": {
                "board": "MainBoard",
                "industry": "创新药",
                "turnover_rate": 7.5,
                "turnover_rate_f": 12.0,
                "volume_ratio": 1.7,
                "high_limit": 110.0,
                "low_limit": 90.0,
                "circ_mv": 2500000.0,
                "is_st": False,
                "paused": False,
            },
        },
        current_price=108.0,
    )
    assert "a_share_context_score" in out
    assert "a_share_context_breakdown" in out
    assert isinstance(out["a_share_context_breakdown"], list)
    assert out["fundamental_score"] != 50.0


def test_a_share_factor_snapshot_builder():
    collector = MarketDataCollector()
    snapshot = collector._build_a_share_factor_snapshot(
        symbol="600519",
        price_data={"price": 108.0},
        indicators={"volume_ratio": 1.8},
        fundamental={"revenue_growth": 18.0, "profit_margin": 16.0, "pe_ratio": 24.0, "pb_ratio": 5.0},
        market_context={
            "board": "MainBoard",
            "industry": "白酒",
            "turnover_rate": 6.5,
            "turnover_rate_f": 10.2,
            "volume_ratio": 1.9,
            "amount": 300000.0,
            "circ_mv": 2000000.0,
            "market_cap": 2300000.0,
            "high_limit": 110.0,
            "low_limit": 90.0,
            "is_st": False,
            "paused": False,
            "pe_ratio": 24.0,
            "pb_ratio": 5.0,
        },
    )
    assert snapshot["symbol"] == "600519"
    assert "liquidity" in snapshot
    assert "limit_structure" in snapshot
    assert "quality" in snapshot
    assert snapshot["overall_score"] != 0


def test_summary_alignment_explains_low_confidence_hold():
    svc = FastAnalysisService()
    summary = svc._align_summary_with_final_decision(
        {
            "decision": "HOLD",
            "confidence": 58,
            "summary": "贵州茅台当前处于明确的强空头趋势中。",
            "_llm_decision_raw": "SELL",
            "_consensus_decision": "BUY",
            "_consensus_score": 38.0,
            "_decision_before_validation": "BUY",
            "_decision_adjustment_reason": "low_confidence",
            "_decision_adjustment_details": "confidence=58",
        },
        language="zh-CN",
    )
    assert "最终风控结论" in summary
    assert "SELL" in summary
    assert "BUY" in summary
    assert "HOLD" in summary


def test_summary_alignment_explains_indicator_conflict_hold():
    svc = FastAnalysisService()
    summary = svc._align_summary_with_final_decision(
        {
            "decision": "HOLD",
            "confidence": 64,
            "summary": "短线有反弹尝试。",
            "_llm_decision_raw": "BUY",
            "_consensus_decision": "BUY",
            "_consensus_score": 52.0,
            "_decision_before_validation": "BUY",
            "_decision_adjustment_reason": "indicator_conflict",
            "_decision_adjustment_details": "MACD bearish, MA trend: strong_downtrend",
        },
        language="zh-CN",
    )
    assert "技术冲突" in summary
    assert "MACD bearish" in summary
    assert "HOLD" in summary


def test_a_share_summary_highlight_contains_market_specific_metrics():
    svc = FastAnalysisService()
    highlight = svc._build_a_share_summary_highlight(
        market_context={
            "board": "MainBoard",
            "industry": "白酒",
            "turnover_rate": 6.5,
            "volume_ratio": 1.92,
            "high_limit": 110.0,
            "low_limit": 90.0,
            "is_st": False,
            "paused": False,
        },
        factor_snapshot={
            "overall_score": 14.2,
            "limit_structure": {
                "distance_to_high_limit_pct": 1.85,
                "distance_to_low_limit_pct": 16.67,
            },
        },
        price_data={"price": 108.0},
        language="zh-CN",
    )
    assert "A股要点:" in highlight
    assert "白酒" in highlight
    assert "换手6.5%" in highlight
    assert "量比1.92" in highlight
    assert "因子总分14.2" in highlight
    assert "距涨停1.85%" in highlight
    assert "非ST" in highlight
    assert "正常交易" in highlight


def test_append_a_share_summary_highlight_keeps_existing_summary():
    svc = FastAnalysisService()
    summary = svc._append_a_share_summary_highlight(
        summary="最终风控结论：当前以HOLD处理。",
        market_context={
            "board": "ChiNext",
            "industry": "新能源",
            "turnover_rate": 9.8,
            "volume_ratio": 2.3,
            "is_st": False,
            "paused": False,
        },
        factor_snapshot={"overall_score": 18.0},
        price_data={"price": 52.1},
        language="zh-CN",
    )
    assert "最终风控结论" in summary
    assert "A股要点:" in summary
    assert "ChiNext" in summary
    assert "新能源" in summary


def test_a_share_badges_are_frontend_friendly():
    svc = FastAnalysisService()
    badges = svc._build_a_share_badges(
        market_context={
            "board": "MainBoard",
            "industry": "消费",
            "turnover_rate": 4.6,
            "volume_ratio": 1.58,
            "is_st": False,
            "paused": False,
        },
        factor_snapshot={
            "overall_score": 21.5,
            "limit_structure": {
                "distance_to_high_limit_pct": 2.46,
                "distance_to_low_limit_pct": 12.4,
            },
        },
        price_data={"price": 88.0},
        language="zh-CN",
    )
    assert any(item["key"] == "board" and item["value"] == "MainBoard" for item in badges)
    assert any(item["key"] == "turnover_rate" and item["value"] == "4.6%" for item in badges)
    assert any(item["key"] == "overall_factor_score" and item["value"] == "21.5" for item in badges)
    assert any(item["key"] == "st_risk" and item["value"] == "否" for item in badges)
    assert any(item["key"] == "trading_status" and item["value"] == "正常" for item in badges)
