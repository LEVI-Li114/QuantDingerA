"""Read-class market data endpoints."""
from __future__ import annotations

import os

from app.data.market_symbols_seed import (
    get_hot_symbols as seed_get_hot_symbols,
    search_symbols as seed_search_symbols,
)
from app.services.kline import KlineService
from app.services.market_data_collector import get_market_data_collector
from app.utils.cache import CacheManager
from app.utils.agent_auth import (
    SCOPE_R, agent_required, instrument_allowed, market_allowed,
)
from app.utils.logger import get_logger
from flask import request

from . import agent_v1_bp
from ._helpers import clip_int, envelope, error

logger = get_logger(__name__)
_kline_service = KlineService()
_cache = CacheManager()


_MARKETS = [
    {"value": "USStock",  "label": "US Stocks"},
    # Exposed by default through the dynamic market catalog. Operators can still
    # disable it with SHOW_CN_STOCK=false.
    {"value": "CNStock",  "label": "China A-shares"},
    {"value": "HKStock",  "label": "HK Stocks"},
    {"value": "Crypto",   "label": "Crypto"},
    {"value": "Forex",    "label": "Forex"},
    {"value": "Futures",  "label": "Futures"},
    {"value": "MOEX",     "label": "MOEX"},
]


def _is_truthy(value: str) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _a_share_factor_cache_ttl() -> int:
    try:
        ttl = int(os.getenv("A_SHARE_FACTOR_CACHE_TTL", "45"))
        return ttl if ttl > 0 else 45
    except Exception:
        return 45


def _parse_symbol_list(raw: str, limit: int = 50) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for part in (raw or "").split(","):
        symbol = part.strip()
        if not symbol:
            continue
        normalized = symbol.upper()
        if normalized in seen:
            continue
        seen.add(normalized)
        out.append(symbol)
        if len(out) >= limit:
            break
    return out


def _cn_factor_cache_key(symbol: str) -> str:
    return f"a_share:factor_payload:{symbol.upper()}"


def _build_cn_factor_payload(symbol: str, force_refresh: bool = False) -> dict:
    cache_key = _cn_factor_cache_key(symbol)
    if not force_refresh:
        cached = _cache.get(cache_key)
        if isinstance(cached, dict) and cached:
            return cached

    collector = get_market_data_collector()
    price_data = _kline_service.get_realtime_price("CNStock", symbol) or {}
    fundamental = collector._get_fundamental("CNStock", symbol) or {}
    market_context = collector._get_a_share_market_context(symbol) or {}
    factor_snapshot = collector._build_a_share_factor_snapshot(
        symbol=symbol,
        price_data=price_data,
        indicators={},
        fundamental=fundamental,
        market_context=market_context,
    ) or {}
    payload = {
        "market": "CNStock",
        "symbol": symbol,
        "market_context": market_context,
        "factor_snapshot": factor_snapshot,
    }
    _cache.set(cache_key, payload, _a_share_factor_cache_ttl())
    return payload


@agent_v1_bp.route("/markets", methods=["GET"])
@agent_required(SCOPE_R)
def list_markets():
    """List markets the calling token is allowed to query.

    The base catalog is platform-wide; the response is filtered by the token's
    `markets` allowlist so agents can self-discover their effective surface.
    """
    show_cn_stock = str(os.getenv("SHOW_CN_STOCK", "true")).strip().lower() in ("1", "true", "yes", "on")
    visible = [m for m in _MARKETS if market_allowed(m["value"])]
    if not show_cn_stock:
        visible = [m for m in visible if m.get("value") != "CNStock"]
    return envelope(visible)


@agent_v1_bp.route("/markets/<market>/symbols", methods=["GET"])
@agent_required(SCOPE_R)
def market_symbols(market: str):
    """Search symbols within a market.

    Query params:
        keyword: substring/code to match (case-insensitive)
        limit:   1..100 (default 20)
    """
    if not market_allowed(market):
        return error(403, f"Market not allowed for this token: {market}", http=403)

    keyword = (request.args.get("keyword") or "").strip().upper()
    limit = clip_int(request.args.get("limit"), default=20, lo=1, hi=100)

    if not keyword:
        out = seed_get_hot_symbols(market=market, limit=limit) or []
    else:
        out = seed_search_symbols(market=market, keyword=keyword, limit=limit) or []
    return envelope(out)


@agent_v1_bp.route("/klines", methods=["GET"])
@agent_required(SCOPE_R)
def klines():
    """OHLCV bars.

    Query params:
        market, symbol     (required)
        timeframe          (default 1D)
        limit              1..2000 (default 300)
        before_time        unix seconds (optional, for backwards pagination)
    """
    market = (request.args.get("market") or "").strip()
    symbol = (request.args.get("symbol") or "").strip()
    timeframe = (request.args.get("timeframe") or "1D").strip()
    limit = clip_int(request.args.get("limit"), default=300, lo=1, hi=2000)
    before_raw = request.args.get("before_time") or request.args.get("beforeTime")

    if not market or not symbol:
        return error(400, "market and symbol are required")
    if not market_allowed(market):
        return error(403, f"Market not allowed: {market}", http=403)
    if not instrument_allowed(symbol):
        return error(403, f"Instrument not allowed: {symbol}", http=403)

    before_time = None
    if before_raw:
        try:
            before_time = int(before_raw)
        except Exception:
            return error(400, "before_time must be unix seconds")

    try:
        rows = _kline_service.get_kline(
            market=market,
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
            before_time=before_time,
        ) or []
    except Exception as exc:
        logger.error(f"agent_v1/klines failed: {exc}", exc_info=True)
        return error(500, "kline fetch failed", details=str(exc), retriable=True, http=502)

    return envelope({
        "market": market,
        "symbol": symbol,
        "timeframe": timeframe,
        "count": len(rows),
        "klines": rows,
    })


@agent_v1_bp.route("/price", methods=["GET"])
@agent_required(SCOPE_R)
def price():
    """Latest price for a symbol."""
    market = (request.args.get("market") or "").strip()
    symbol = (request.args.get("symbol") or "").strip()
    if not market or not symbol:
        return error(400, "market and symbol are required")
    if not market_allowed(market):
        return error(403, f"Market not allowed: {market}", http=403)
    if not instrument_allowed(symbol):
        return error(403, f"Instrument not allowed: {symbol}", http=403)
    try:
        rows = _kline_service.get_kline(market=market, symbol=symbol, timeframe="1m", limit=1) or []
        if not rows:
            return envelope({"market": market, "symbol": symbol, "price": None})
        last = rows[-1]
        # KlineService rows are typically dicts with 'close'/'c' keys.
        close = (
            last.get("close") if isinstance(last, dict) else None
        ) or (last.get("c") if isinstance(last, dict) else None)
        return envelope({
            "market": market,
            "symbol": symbol,
            "price": close,
            "raw": last,
        })
    except Exception as exc:
        logger.error(f"agent_v1/price failed: {exc}", exc_info=True)
        return error(500, "price fetch failed", details=str(exc), retriable=True, http=502)


@agent_v1_bp.route("/markets/cn/factors", methods=["GET"])
@agent_required(SCOPE_R)
def cn_factors():
    """Lightweight A-share factor snapshot for a single symbol."""
    symbol = (request.args.get("symbol") or "").strip()
    force_refresh = _is_truthy(request.args.get("force"))
    if not symbol:
        return error(400, "symbol is required")
    if not market_allowed("CNStock"):
        return error(403, "Market not allowed: CNStock", http=403)
    if not instrument_allowed(symbol):
        return error(403, f"Instrument not allowed: {symbol}", http=403)

    try:
        payload = _build_cn_factor_payload(symbol, force_refresh=force_refresh)
    except Exception as exc:
        logger.error(f"agent_v1/markets/cn/factors failed: {exc}", exc_info=True)
        return error(500, "factor snapshot fetch failed", details=str(exc), retriable=True, http=502)

    return envelope(payload)


@agent_v1_bp.route("/markets/cn/factors/batch", methods=["GET"])
@agent_required(SCOPE_R)
def cn_factors_batch():
    """Lightweight A-share factor snapshots for multiple symbols."""
    symbols = _parse_symbol_list(request.args.get("symbols") or "")
    force_refresh = _is_truthy(request.args.get("force"))
    if not symbols:
        return error(400, "symbols is required")
    if not market_allowed("CNStock"):
        return error(403, "Market not allowed: CNStock", http=403)

    blocked = [symbol for symbol in symbols if not instrument_allowed(symbol)]
    if blocked:
        return error(403, f"Instrument not allowed: {blocked[0]}", details={"blocked": blocked}, http=403)

    try:
        items = [_build_cn_factor_payload(symbol, force_refresh=force_refresh) for symbol in symbols]
    except Exception as exc:
        logger.error(f"agent_v1/markets/cn/factors/batch failed: {exc}", exc_info=True)
        return error(500, "factor snapshot fetch failed", details=str(exc), retriable=True, http=502)

    return envelope({
        "market": "CNStock",
        "count": len(items),
        "items": items,
    })
