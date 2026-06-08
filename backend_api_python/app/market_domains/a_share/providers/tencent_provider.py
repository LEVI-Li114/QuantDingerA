"""Tencent-based A-share provider."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.data_sources.tencent import (
    fetch_kline,
    fetch_quote,
    parse_quote_to_ticker,
    tencent_kline_rows_to_dicts,
)
from app.market_domains.a_share.models import AShareBar, AShareFundamental, AShareQuote
from app.market_domains.a_share.normalizers import to_tencent_symbol


class TencentAShareProvider:
    name = "tencent"

    def get_quote(self, symbol: str) -> Optional[AShareQuote]:
        code = to_tencent_symbol(symbol)
        parts = fetch_quote(code)
        if not parts:
            return None
        ticker = parse_quote_to_ticker(parts)
        return AShareQuote(
            symbol=code,
            name=ticker.get("name", ""),
            last=float(ticker.get("last", 0) or 0),
            open=ticker.get("open"),
            high=ticker.get("high"),
            low=ticker.get("low"),
            previous_close=ticker.get("previousClose"),
            change=ticker.get("change"),
            change_percent=ticker.get("changePercent"),
            source=self.name,
        )

    def get_bars(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        before_time: Optional[int] = None,
        after_time: Optional[int] = None,
        adjust: str = "qfq",
    ) -> List[AShareBar]:
        if timeframe not in ("1D", "1W"):
            return []
        code = to_tencent_symbol(symbol)
        period = "day" if timeframe == "1D" else "week"
        rows = fetch_kline(code, period=period, count=max(int(limit or 0), 1), adj=adjust)
        bars = []
        for row in tencent_kline_rows_to_dicts(rows):
            ts = int(row.get("time") or 0)
            if before_time and ts >= before_time:
                continue
            if after_time is not None and ts < after_time:
                continue
            bars.append(
                AShareBar(
                    time=ts,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]),
                    source=self.name,
                )
            )
        return bars[-limit:] if limit and len(bars) > limit else bars

    def get_fundamental(self, symbol: str) -> Optional[AShareFundamental]:
        return None

    def get_company(self, symbol: str) -> Optional[Dict[str, Any]]:
        quote = self.get_quote(symbol)
        if not quote:
            return None
        return {
            "symbol": quote.symbol,
            "name": quote.name or quote.symbol,
            "exchange": "SSE" if quote.symbol.upper().startswith("SH") else "SZSE",
            "country": "CN",
            "source": self.name,
        }
