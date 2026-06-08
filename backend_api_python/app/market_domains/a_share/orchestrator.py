"""Provider orchestration for A-share market data."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.market_domains.a_share.models import AShareBar, AShareFundamental, AShareQuote
from app.market_domains.a_share.normalizers import infer_board, infer_exchange, normalize_symbol
from app.market_domains.a_share.providers import (
    AkshareAShareProvider,
    TencentAShareProvider,
    TushareAShareProvider,
    YFinanceAShareProvider,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)


class AShareOrchestrator:
    """Coordinate multiple A-share providers while preserving old data-source APIs."""

    def __init__(self):
        self.tushare = TushareAShareProvider()
        self.tencent = TencentAShareProvider()
        self.akshare = AkshareAShareProvider()
        self.yfinance = YFinanceAShareProvider()

    def get_quote(self, symbol: str) -> Dict[str, Any]:
        for provider in (self.tushare, self.tencent, self.akshare, self.yfinance):
            try:
                quote = provider.get_quote(symbol)
            except Exception as exc:
                logger.debug("A-share quote provider failed %s: %s", provider.name, exc)
                continue
            if quote and quote.last > 0:
                return quote.to_legacy_dict()
        canonical = normalize_symbol(symbol)
        return {"symbol": canonical, "last": 0, "source": "none"}

    def get_kline(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        before_time: Optional[int] = None,
        after_time: Optional[int] = None,
        adjust: str = "qfq",
    ) -> List[Dict[str, Any]]:
        providers = self._providers_for_timeframe(timeframe)
        for provider in providers:
            try:
                rows = provider.get_bars(
                    symbol=symbol,
                    timeframe=timeframe,
                    limit=limit,
                    before_time=before_time,
                    after_time=after_time,
                    adjust=adjust,
                )
            except Exception as exc:
                logger.debug("A-share bar provider failed %s tf=%s: %s", provider.name, timeframe, exc)
                continue
            if rows:
                return [row.to_legacy_dict() for row in rows]
        return []

    def get_fundamental(self, symbol: str) -> Optional[Dict[str, Any]]:
        for provider in (self.tushare, self.akshare, self.yfinance):
            try:
                data = provider.get_fundamental(symbol)
            except Exception as exc:
                logger.debug("A-share fundamental provider failed %s: %s", provider.name, exc)
                continue
            if data:
                return data.to_legacy_dict()
        return None

    def get_company(self, symbol: str) -> Optional[Dict[str, Any]]:
        base = {
            "symbol": normalize_symbol(symbol),
            "exchange": infer_exchange(symbol),
            "board": infer_board(symbol),
            "country": "CN",
        }
        for provider in (self.tushare, self.tencent, self.akshare, self.yfinance):
            try:
                row = provider.get_company(symbol)
            except Exception as exc:
                logger.debug("A-share company provider failed %s: %s", provider.name, exc)
                continue
            if row:
                base.update({k: v for k, v in row.items() if v is not None and v != ""})
                return base
        return base

    def get_market_context(self, symbol: str) -> Dict[str, Any]:
        base = {
            "symbol": normalize_symbol(symbol),
            "exchange": infer_exchange(symbol),
            "board": infer_board(symbol),
            "trading_rules": {
                "t_plus_one": True,
                "supports_intraday_sell": False,
                "default_adjust": "qfq",
            },
        }
        quote = self.get_quote(symbol) or {}
        company = self.get_company(symbol) or {}
        fundamental = self.get_fundamental(symbol) or {}
        if quote:
            base.update(
                {
                    "name": quote.get("name", ""),
                    "amount": quote.get("amount"),
                    "turnover_rate": quote.get("turnoverRate"),
                    "high_limit": quote.get("highLimit"),
                    "low_limit": quote.get("lowLimit"),
                    "paused": quote.get("paused"),
                    "is_st": quote.get("isST"),
                }
            )
        if fundamental:
            base.update(
                {
                    "market_cap": fundamental.get("market_cap"),
                    "pe_ratio": fundamental.get("pe_ratio"),
                    "pb_ratio": fundamental.get("pb_ratio"),
                    "ps_ratio": fundamental.get("ps_ratio"),
                }
            )
            raw = fundamental.get("raw") or {}
            for src_key, dst_key in (
                ("turnover_rate", "turnover_rate"),
                ("turnover_rate_f", "turnover_rate_f"),
                ("volume_ratio", "volume_ratio"),
                ("circ_mv", "circ_mv"),
            ):
                if base.get(dst_key) in (None, "") and raw.get(src_key) not in (None, ""):
                    base[dst_key] = raw.get(src_key)
        if company:
            for key in ("industry", "sector", "name"):
                if company.get(key) and not base.get(key):
                    base[key] = company.get(key)
        return base

    def _providers_for_timeframe(self, timeframe: str):
        if timeframe in ("1D", "1W"):
            return (
                self.tushare,
                self.tencent,
                self.akshare,
                self.yfinance,
            )
        return (
            self.tushare,
            self.akshare,
            self.yfinance,
        )
