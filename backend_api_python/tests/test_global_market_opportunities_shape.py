from app.routes import global_market as gm


def test_shape_trading_opportunities_strips_factor_snapshot_by_default():
    rows = [
        {
            "symbol": "600519",
            "market": "CNStock",
            "factor_snapshot": {"overall_score": 12.3},
            "opportunity_context": {"overall_factor_score": 12.3},
        }
    ]
    out = gm._shape_trading_opportunities(rows, include_context=False)
    assert "factor_snapshot" not in out[0]
    assert out[0]["opportunity_context"]["overall_factor_score"] == 12.3


def test_shape_trading_opportunities_keeps_factor_snapshot_when_requested():
    rows = [
        {
            "symbol": "600519",
            "market": "CNStock",
            "factor_snapshot": {"overall_score": 12.3},
            "opportunity_context": {"overall_factor_score": 12.3},
        }
    ]
    out = gm._shape_trading_opportunities(rows, include_context=True)
    assert out[0]["factor_snapshot"]["overall_score"] == 12.3
