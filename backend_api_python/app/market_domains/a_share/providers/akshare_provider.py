"""AkShare-backed A-share provider."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.data_sources.asia_stock_kline import (
    fetch_akshare_minute_klines,
    fetch_akshare_weekly_klines,
    normalize_chart_timeframe,
)
from app.data_sources.cn_hk_fundamentals import (
    fetch_cn_company_extras,
    fetch_cn_financial_indicators,
    fetch_cn_financial_statements,
    fetch_cn_fundamental_akshare,
)
from app.market_domains.a_share.models import AShareBar, AShareFundamental
from app.market_domains.a_share.normalizers import to_tencent_symbol


class AkshareAShareProvider:
    name = "akshare"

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
        code = to_tencent_symbol(symbol)
        tf = normalize_chart_timeframe(timeframe)
        if tf in ("1m", "5m", "15m", "30m", "1H", "4H"):
            rows = fetch_akshare_minute_klines(
                is_hk=False,
                tencent_code=code,
                timeframe=tf,
                limit=max(int(limit or 0), 1),
                before_time=before_time,
            )
        elif tf == "1W":
            rows = fetch_akshare_weekly_klines(
                is_hk=False,
                tencent_code=code,
                limit=max(int(limit or 0), 1),
                before_time=before_time,
            )
        else:
            rows = []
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
        code = to_tencent_symbol(symbol)
        raw = fetch_cn_fundamental_akshare(code) or {}
        indicators = fetch_cn_financial_indicators(code) or {}
        statements = fetch_cn_financial_statements(code) or {}
        if not raw and not indicators and not statements:
            return None
        merged: Dict[str, Any] = {}
        merged.update(raw)
        for key, value in indicators.items():
            if merged.get(key) is None:
                merged[key] = value
        if statements:
            merged["financial_statements"] = statements
        return AShareFundamental(
            symbol=code,
            pe_ratio=merged.get("pe_ratio"),
            pb_ratio=merged.get("pb_ratio"),
            ps_ratio=merged.get("ps_ratio"),
            roe=merged.get("roe"),
            roa=merged.get("roa"),
            gross_margin=merged.get("gross_margin"),
            profit_margin=merged.get("profit_margin"),
            revenue_growth=merged.get("revenue_growth"),
            earnings_growth=merged.get("earnings_growth"),
            debt_to_equity=merged.get("debt_to_equity"),
            current_ratio=merged.get("current_ratio"),
            free_cash_flow=merged.get("free_cash_flow"),
            market_cap=merged.get("market_cap"),
            source=self.name,
            raw=merged,
        )

    def get_company(self, symbol: str) -> Optional[Dict[str, Any]]:
        code = to_tencent_symbol(symbol)
        extras = fetch_cn_company_extras(code) or {}
        if not extras:
            return None
        return {
            "symbol": code,
            "name": extras.get("full_name") or code,
            "industry": extras.get("industry"),
            "website": extras.get("website"),
            "ipo_date": extras.get("ipo_date"),
            "country": "CN",
            "exchange": "SSE" if code.upper().startswith("SH") else "SZSE",
            "source": self.name,
        }
