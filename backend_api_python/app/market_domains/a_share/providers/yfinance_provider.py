"""yfinance fallback provider for A-shares."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.data_sources.asia_stock_kline import fetch_yfinance_klines, normalize_chart_timeframe
from app.market_domains.a_share.models import AShareBar, AShareFundamental
from app.market_domains.a_share.normalizers import to_tencent_symbol


class YFinanceAShareProvider:
    name = "yfinance"

    def get_quote(self, symbol: str):
        return None

    def get_bars(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        before_time: Optional[int] = None,
        after_time: Optional[int] = None,
        adjust: str = "qfq",
    ) -> List[AShareBar]:
        rows = fetch_yfinance_klines(
            is_hk=False,
            tencent_code=to_tencent_symbol(symbol),
            timeframe=normalize_chart_timeframe(timeframe),
            limit=max(int(limit or 0), 1),
            before_time=before_time,
        )
        out: List[AShareBar] = []
        for row in rows:
            ts = int(row.get("time") or 0)
            if before_time and ts >= before_time:
                continue
            if after_time is not None and ts < after_time:
                continue
            out.append(
                AShareBar(
                    time=ts,
                    open=float(row.get("open") or 0),
                    high=float(row.get("high") or 0),
                    low=float(row.get("low") or 0),
                    close=float(row.get("close") or 0),
                    volume=float(row.get("volume") or 0),
                    source=self.name,
                )
            )
        return out[-limit:] if limit and len(out) > limit else out

    def get_fundamental(self, symbol: str) -> Optional[AShareFundamental]:
        return None

    def get_company(self, symbol: str) -> Optional[Dict[str, Any]]:
        return None
