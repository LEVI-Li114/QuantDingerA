from app.market_domains.a_share.normalizers import (
    infer_board,
    infer_exchange,
    normalize_symbol,
    to_tencent_symbol,
    to_tushare_symbol,
    to_yfinance_symbol,
)


def test_normalize_symbol_variants():
    assert normalize_symbol("600519") == "600519.SH"
    assert normalize_symbol("600519.SH") == "600519.SH"
    assert normalize_symbol("SH600519") == "600519.SH"
    assert normalize_symbol("000001") == "000001.SZ"
    assert normalize_symbol("SZ000001") == "000001.SZ"


def test_provider_symbol_converters():
    assert to_tencent_symbol("600519") == "SH600519"
    assert to_tencent_symbol("000001.SZ") == "SZ000001"
    assert to_tushare_symbol("SH600519") == "600519.SH"
    assert to_yfinance_symbol("600519") == "600519.SS"


def test_exchange_and_board_inference():
    assert infer_exchange("600519") == "SSE"
    assert infer_exchange("000001") == "SZSE"
    assert infer_board("688001") == "STAR"
    assert infer_board("300750") == "ChiNext"
    assert infer_board("600519") == "MainBoard"
