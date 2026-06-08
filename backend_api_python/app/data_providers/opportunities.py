"""Trading opportunity scanners across markets."""
from __future__ import annotations

import time as _time
from typing import Any, Dict, List

from app.utils.logger import get_logger
from app.data_providers import get_cached, set_cached, safe_float
from app.data_providers.crypto import fetch_crypto_prices
from app.data_providers.forex import fetch_forex_pairs

logger = get_logger(__name__)


def _build_opportunity_context(stock: Dict[str, Any], market: str) -> Dict[str, Any]:
    """Compact summary payload for frontend cards/lists."""
    factor_snapshot = stock.get("factor_snapshot") or {}
    if market != "CNStock" or not factor_snapshot:
        return {}

    return {
        "board": factor_snapshot.get("board"),
        "industry": factor_snapshot.get("industry"),
        "is_st": factor_snapshot.get("is_st"),
        "paused": factor_snapshot.get("paused"),
        "overall_factor_score": factor_snapshot.get("overall_score"),
        "liquidity_score": (factor_snapshot.get("liquidity") or {}).get("score"),
        "quality_score": (factor_snapshot.get("quality") or {}).get("score"),
        "limit_structure_score": (factor_snapshot.get("limit_structure") or {}).get("score"),
        "distance_to_high_limit_pct": (factor_snapshot.get("limit_structure") or {}).get("distance_to_high_limit_pct"),
        "distance_to_low_limit_pct": (factor_snapshot.get("limit_structure") or {}).get("distance_to_low_limit_pct"),
    }


# ---------------------------------------------------------------------------
# Price fetchers for opportunity scanning
# ---------------------------------------------------------------------------

def fetch_stock_opportunity_prices() -> List[Dict[str, Any]]:
    """Fetch popular US stock prices for opportunity scanning."""
    stocks = [
        {"symbol": "AAPL", "name": "Apple"}, {"symbol": "MSFT", "name": "Microsoft"},
        {"symbol": "GOOGL", "name": "Alphabet"}, {"symbol": "AMZN", "name": "Amazon"},
        {"symbol": "TSLA", "name": "Tesla"}, {"symbol": "NVDA", "name": "NVIDIA"},
        {"symbol": "META", "name": "Meta"}, {"symbol": "NFLX", "name": "Netflix"},
        {"symbol": "AMD", "name": "AMD"}, {"symbol": "CRM", "name": "Salesforce"},
        {"symbol": "COIN", "name": "Coinbase"}, {"symbol": "BABA", "name": "Alibaba"},
        {"symbol": "NIO", "name": "NIO"}, {"symbol": "PLTR", "name": "Palantir"},
        {"symbol": "INTC", "name": "Intel"},
    ]
    try:
        import yfinance as yf
        symbols = [s["symbol"] for s in stocks]
        tickers = yf.Tickers(" ".join(symbols))
        result = []
        for stock in stocks:
            try:
                ticker = tickers.tickers.get(stock["symbol"])
                if ticker:
                    hist = ticker.history(period="2d")
                    if len(hist) >= 2:
                        prev_close = float(hist["Close"].iloc[-2])
                        current = float(hist["Close"].iloc[-1])
                        change = ((current - prev_close) / prev_close) * 100
                    elif len(hist) == 1:
                        current = float(hist["Close"].iloc[-1])
                        change = 0
                    else:
                        continue
                    result.append({"symbol": stock["symbol"], "name": stock["name"], "price": round(current, 2), "change": round(change, 2)})
            except Exception as e:
                logger.debug("Failed to fetch stock %s: %s", stock["symbol"], e)
        return result
    except Exception as e:
        logger.error("Failed to fetch stock opportunity prices: %s", e)
        return []


def fetch_local_stock_opportunity_prices(market: str, limit: int = 15) -> List[Dict[str, Any]]:
    """Fetch CN/HK stock prices for opportunity scanning."""
    m = str(market or "").strip()
    if m not in ("CNStock", "HKStock"):
        return []

    _FALLBACK_SYMBOLS = {
        "CNStock": [
            {"symbol": "600519", "name": "贵州茅台"}, {"symbol": "000001", "name": "平安银行"},
            {"symbol": "300750", "name": "宁德时代"}, {"symbol": "601318", "name": "中国平安"},
            {"symbol": "600036", "name": "招商银行"}, {"symbol": "002594", "name": "比亚迪"},
            {"symbol": "600276", "name": "恒瑞医药"}, {"symbol": "601899", "name": "紫金矿业"},
            {"symbol": "000858", "name": "五粮液"}, {"symbol": "000333", "name": "美的集团"},
            {"symbol": "600900", "name": "长江电力"}, {"symbol": "601398", "name": "工商银行"},
            {"symbol": "600030", "name": "中信证券"}, {"symbol": "300059", "name": "东方财富"},
            {"symbol": "603259", "name": "药明康德"}, {"symbol": "002475", "name": "立讯精密"},
            {"symbol": "600887", "name": "伊利股份"}, {"symbol": "000568", "name": "泸州老窖"},
            {"symbol": "601012", "name": "隆基绿能"}, {"symbol": "002415", "name": "海康威视"},
        ],
        "HKStock": [
            {"symbol": "00700", "name": "腾讯控股"}, {"symbol": "09988", "name": "阿里巴巴-W"},
            {"symbol": "03690", "name": "美团-W"}, {"symbol": "01810", "name": "小米集团-W"},
            {"symbol": "01299", "name": "友邦保险"}, {"symbol": "00939", "name": "建设银行"},
            {"symbol": "02318", "name": "中国平安"}, {"symbol": "09618", "name": "京东集团-SW"},
            {"symbol": "09888", "name": "百度集团-SW"}, {"symbol": "01024", "name": "快手-W"},
            {"symbol": "02015", "name": "理想汽车-W"}, {"symbol": "09868", "name": "小鹏汽车-W"},
            {"symbol": "00388", "name": "香港交易所"}, {"symbol": "02269", "name": "药明生物"},
            {"symbol": "00005", "name": "汇丰控股"},
        ],
    }

    try:
        from app.data.market_symbols_seed import get_hot_symbols
        from app.data_sources import DataSourceFactory
        from app.market_domains.a_share import AShareOrchestrator
        from app.services.market_data_collector import get_market_data_collector
        from app.services.symbol_name import resolve_symbol_name

        symbols = get_hot_symbols(m, limit=max(int(limit or 15), 1)) or _FALLBACK_SYMBOLS.get(m, [])
        source = DataSourceFactory.get_source(m)
        a_share_orchestrator = AShareOrchestrator() if m == "CNStock" else None
        collector = get_market_data_collector() if m == "CNStock" else None

        result = []
        for item in symbols[:max(int(limit or 15), 1)]:
            try:
                symbol = str(item.get("symbol") or "").strip()
                if not symbol:
                    continue
                ticker = source.get_ticker(symbol) or {}
                last = safe_float(ticker.get("last") or ticker.get("close") or ticker.get("price"))
                if last <= 0:
                    continue
                change_pct = ticker.get("changePercent")
                if change_pct is None:
                    prev_close = safe_float(ticker.get("previousClose"))
                    change_pct = ((last - prev_close) / prev_close * 100.0) if prev_close > 0 else 0.0
                row = {
                    "symbol": symbol,
                    "name": (item.get("name") or resolve_symbol_name(m, symbol) or symbol).strip(),
                    "price": round(last, 4),
                    "change": round(safe_float(change_pct), 2),
                    "market": m,
                }
                if m == "CNStock" and a_share_orchestrator and collector:
                    market_context = a_share_orchestrator.get_market_context(symbol) or {}
                    fundamental = a_share_orchestrator.get_fundamental(symbol) or {}
                    factor_snapshot = collector._build_a_share_factor_snapshot(
                        symbol=symbol,
                        price_data={"price": last, "changePercent": round(safe_float(change_pct), 2)},
                        indicators={"volume_ratio": market_context.get("volume_ratio")},
                        fundamental=fundamental,
                        market_context=market_context,
                    )
                    if factor_snapshot:
                        row["factor_snapshot"] = factor_snapshot
                result.append(row)
            except Exception as e:
                logger.debug("Failed to fetch %s opportunity price %s: %s", m, item.get("symbol"), e)
        return result
    except Exception as e:
        logger.error("Failed to fetch %s opportunity prices: %s", m, e)
        return []


# ---------------------------------------------------------------------------
# Opportunity analysers
# ---------------------------------------------------------------------------

def analyze_opportunities_crypto(opportunities: list):
    """Scan crypto market for trading opportunities."""
    crypto_data = get_cached("crypto_prices")
    if not crypto_data:
        crypto_data = fetch_crypto_prices()
        if crypto_data:
            set_cached("crypto_prices", crypto_data)
    if not crypto_data:
        logger.warning("analyze_opportunities_crypto: No crypto data available")
        return

    for coin in (crypto_data or [])[:20]:
        change = safe_float(coin.get("change_24h", 0))
        change_7d = safe_float(coin.get("change_7d", 0))
        symbol = coin.get("symbol", "")
        name = coin.get("name", "")
        price = safe_float(coin.get("price", 0))

        signal = strength = reason = None
        impact = "neutral"

        if change > 15:
            signal, strength = "overbought", "strong"
            reason = f"24h涨幅{change:.1f}%，7日涨幅{change_7d:.1f}%，短期超买风险"
            impact = "bearish"
        elif change > 5:
            signal, strength = "bullish_momentum", "medium"
            reason = f"24h涨幅{change:.1f}%，上涨动能强劲"
            impact = "bullish"
        elif change < -15:
            signal, strength = "oversold", "strong"
            reason = f"24h跌幅{abs(change):.1f}%，可能超卖反弹"
            impact = "bullish"
        elif change < -5:
            signal, strength = "bearish_momentum", "medium"
            reason = f"24h跌幅{abs(change):.1f}%，下跌趋势明显"
            impact = "bearish"

        if signal:
            opportunities.append({
                "symbol": symbol, "name": name, "price": price,
                "change_24h": change, "change_7d": change_7d,
                "signal": signal, "strength": strength, "reason": reason,
                "impact": impact, "market": "Crypto", "timestamp": int(_time.time()),
            })


def analyze_opportunities_stocks(opportunities: list):
    """Scan US stocks for trading opportunities."""
    stock_data = get_cached("stock_opportunity_prices")
    if not stock_data:
        stock_data = fetch_stock_opportunity_prices()
        if stock_data:
            set_cached("stock_opportunity_prices", stock_data, 3600)
    if not stock_data:
        logger.warning("analyze_opportunities_stocks: No stock data available")
        return

    for stock in (stock_data or []):
        change = safe_float(stock.get("change", 0))
        symbol, name, price = stock.get("symbol", ""), stock.get("name", ""), safe_float(stock.get("price", 0))

        signal = strength = reason = None
        impact = "neutral"

        if change > 5:
            signal, strength = "overbought", "strong"
            reason = f"日涨幅{change:.1f}%，短期涨幅较大，注意回调风险"; impact = "bearish"
        elif change > 2:
            signal, strength = "bullish_momentum", "medium"
            reason = f"日涨幅{change:.1f}%，上涨动能强劲"; impact = "bullish"
        elif change < -5:
            signal, strength = "oversold", "strong"
            reason = f"日跌幅{abs(change):.1f}%，可能超卖反弹"; impact = "bullish"
        elif change < -2:
            signal, strength = "bearish_momentum", "medium"
            reason = f"日跌幅{abs(change):.1f}%，下跌趋势明显"; impact = "bearish"

        if signal:
            opportunities.append({
                "symbol": symbol, "name": name, "price": price,
                "change_24h": change, "signal": signal, "strength": strength,
                "reason": reason, "impact": impact, "market": "USStock",
                "timestamp": int(_time.time()),
            })


def analyze_opportunities_local_stocks(opportunities: list, market: str):
    """Scan CN/HK stocks for trading opportunities."""
    m = str(market or "").strip()
    if m not in ("CNStock", "HKStock"):
        return

    cache_key = "cn_stock_opportunity_prices" if m == "CNStock" else "hk_stock_opportunity_prices"
    stock_data = get_cached(cache_key)
    if not stock_data:
        stock_data = fetch_local_stock_opportunity_prices(m, limit=25)
        if stock_data:
            set_cached(cache_key, stock_data, 3600)
    if not stock_data:
        logger.warning("analyze_opportunities_local_stocks: No %s data available", m)
        return

    if m == "CNStock":
        strong_th, medium_th, mild_th = 5.0, 2.0, 1.0
    else:
        strong_th, medium_th, mild_th = 4.0, 1.5, 0.8
    market_cn = "A股" if m == "CNStock" else "港股"

    for stock in stock_data:
        change = safe_float(stock.get("change", 0))
        symbol, name, price = stock.get("symbol", ""), stock.get("name", ""), safe_float(stock.get("price", 0))
        abs_change = abs(change)

        signal = strength = reason = None
        impact = "neutral"
        factor_snapshot = stock.get("factor_snapshot") or {}
        factor_score = safe_float(factor_snapshot.get("overall_score", 0))
        opportunity_score = abs(change)

        if m == "CNStock" and factor_snapshot:
            liquidity_score = safe_float((factor_snapshot.get("liquidity") or {}).get("score", 0))
            limit_score = safe_float((factor_snapshot.get("limit_structure") or {}).get("score", 0))
            quality_score = safe_float((factor_snapshot.get("quality") or {}).get("score", 0))
            opportunity_score = round(abs(change) * 3.0 + abs(factor_score) * 0.8, 2)

            if factor_score >= 12 and change >= 0:
                signal = "bullish_quality"
                strength = "strong" if factor_score >= 18 or change >= medium_th else "medium"
                reason = (
                    f"{market_cn}{name}因子评分{factor_score:.1f}分，流动性{liquidity_score:.1f}、"
                    f"质量{quality_score:.1f}，且日涨幅{change:.1f}%显示资金承接偏强"
                )
                impact = "bullish"
            elif factor_score >= 8 and change <= -medium_th:
                signal = "oversold_quality"
                strength = "strong" if abs_change >= strong_th else "medium"
                reason = (
                    f"{market_cn}{name}回调{abs_change:.1f}%但因子评分仍有{factor_score:.1f}分，"
                    f"质量与流动性尚可，存在修复博弈"
                )
                impact = "bullish"
            elif factor_score <= -10 and change >= medium_th:
                signal = "overbought_risk"
                strength = "strong" if factor_score <= -16 or change >= strong_th else "medium"
                reason = (
                    f"{market_cn}{name}日涨幅{change:.1f}%但因子评分仅{factor_score:.1f}分，"
                    f"涨跌停结构{limit_score:.1f}显示追涨风险抬升"
                )
                impact = "bearish"
            elif factor_score <= -8 and change <= -mild_th:
                signal = "bearish_momentum"
                strength = "medium"
                reason = (
                    f"{market_cn}{name}日跌幅{abs_change:.1f}%且因子评分{factor_score:.1f}分，"
                    f"结构与流动性偏弱，下行压力仍在"
                )
                impact = "bearish"
            elif abs_change <= mild_th and abs(factor_score) >= 10:
                signal = "factor_divergence"
                strength = "medium"
                reason = (
                    f"{market_cn}{name}日内波动有限({change:+.1f}%)，但因子评分{factor_score:.1f}分，"
                    f"资金与结构信号先于价格变化"
                )
                impact = "bullish" if factor_score > 0 else "bearish"

        if signal is None:
            if change > strong_th:
                signal, strength = "overbought", "strong"
                reason = f"{market_cn}日涨幅{change:.1f}%，短期涨幅较大，注意回调风险"; impact = "bearish"
            elif change > medium_th:
                signal, strength = "bullish_momentum", "medium"
                reason = f"{market_cn}日涨幅{change:.1f}%，上涨动能较强"; impact = "bullish"
            elif change > mild_th:
                signal, strength = "bullish_momentum", "weak"
                reason = f"{market_cn}日涨幅{change:.1f}%，温和上涨"; impact = "bullish"
            elif change < -strong_th:
                signal, strength = "oversold", "strong"
                reason = f"{market_cn}日跌幅{abs_change:.1f}%，可能超卖反弹"; impact = "bullish"
            elif change < -medium_th:
                signal, strength = "bearish_momentum", "medium"
                reason = f"{market_cn}日跌幅{abs_change:.1f}%，下跌趋势明显"; impact = "bearish"
            elif change < -mild_th:
                signal, strength = "bearish_momentum", "weak"
                reason = f"{market_cn}日跌幅{abs_change:.1f}%，温和下跌"; impact = "bearish"
            elif abs_change <= mild_th:
                signal, strength = "consolidation", "weak"
                reason = f"{market_cn}{name}窄幅震荡({change:+.1f}%)，等待方向选择"; impact = "neutral"

        if signal:
            opportunities.append({
                "symbol": symbol, "name": name, "price": price,
                "change_24h": change, "signal": signal, "strength": strength,
                "reason": reason, "impact": impact, "market": m,
                "opportunity_score": round(opportunity_score, 2),
                "factor_snapshot": factor_snapshot,
                "opportunity_context": _build_opportunity_context(stock, m),
                "timestamp": int(_time.time()),
            })


def analyze_opportunities_forex(opportunities: list):
    """Scan forex pairs for trading opportunities."""
    forex_data = get_cached("forex_pairs")
    if not forex_data:
        forex_data = fetch_forex_pairs()
        if forex_data:
            set_cached("forex_pairs", forex_data, 3600)
    if not forex_data:
        logger.warning("analyze_opportunities_forex: No forex data available")
        return

    for pair in (forex_data or []):
        change = safe_float(pair.get("change", 0))
        symbol = pair.get("symbol", pair.get("name", ""))
        name = pair.get("name_cn", pair.get("name", ""))
        price = safe_float(pair.get("price", 0))

        signal = strength = reason = None
        impact = "neutral"

        if change > 1.5:
            signal, strength = "overbought", "strong"
            reason = f"日涨幅{change:.2f}%，汇率波动剧烈，注意回调"; impact = "bearish"
        elif change > 0.5:
            signal, strength = "bullish_momentum", "medium"
            reason = f"日涨幅{change:.2f}%，上涨动能较强"; impact = "bullish"
        elif change < -1.5:
            signal, strength = "oversold", "strong"
            reason = f"日跌幅{abs(change):.2f}%，汇率波动剧烈，可能反弹"; impact = "bullish"
        elif change < -0.5:
            signal, strength = "bearish_momentum", "medium"
            reason = f"日跌幅{abs(change):.2f}%，下跌趋势明显"; impact = "bearish"

        if signal:
            opportunities.append({
                "symbol": symbol, "name": name, "price": price,
                "change_24h": change, "signal": signal, "strength": strength,
                "reason": reason, "impact": impact, "market": "Forex",
                "timestamp": int(_time.time()),
            })
