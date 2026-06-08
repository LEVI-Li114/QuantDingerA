"""Domain models for A-share market data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class AShareQuote:
    symbol: str
    name: str = ""
    last: float = 0.0
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    previous_close: Optional[float] = None
    change: Optional[float] = None
    change_percent: Optional[float] = None
    volume: Optional[float] = None
    amount: Optional[float] = None
    turnover_rate: Optional[float] = None
    high_limit: Optional[float] = None
    low_limit: Optional[float] = None
    paused: Optional[bool] = None
    is_st: Optional[bool] = None
    source: str = ""

    def to_legacy_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "name": self.name,
            "last": self.last,
            "open": self.open or 0,
            "high": self.high or self.last,
            "low": self.low or self.last,
            "previousClose": self.previous_close or 0,
            "change": self.change or 0,
            "changePercent": self.change_percent or 0,
            "volume": self.volume or 0,
            "amount": self.amount,
            "turnoverRate": self.turnover_rate,
            "highLimit": self.high_limit,
            "lowLimit": self.low_limit,
            "paused": self.paused,
            "isST": self.is_st,
            "source": self.source,
        }


@dataclass
class AShareBar:
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: Optional[float] = None
    turnover_rate: Optional[float] = None
    high_limit: Optional[float] = None
    low_limit: Optional[float] = None
    paused: Optional[bool] = None
    adj_factor: Optional[float] = None
    source: str = ""

    def to_legacy_dict(self) -> Dict[str, Any]:
        return {
            "time": self.time,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "amount": self.amount,
            "turnoverRate": self.turnover_rate,
            "highLimit": self.high_limit,
            "lowLimit": self.low_limit,
            "paused": self.paused,
            "adjFactor": self.adj_factor,
            "source": self.source,
        }


@dataclass
class AShareFundamental:
    symbol: str
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    ps_ratio: Optional[float] = None
    roe: Optional[float] = None
    roa: Optional[float] = None
    gross_margin: Optional[float] = None
    profit_margin: Optional[float] = None
    revenue_growth: Optional[float] = None
    earnings_growth: Optional[float] = None
    debt_to_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    free_cash_flow: Optional[float] = None
    market_cap: Optional[float] = None
    source: str = ""
    raw: Optional[Dict[str, Any]] = None

    def to_legacy_dict(self) -> Dict[str, Any]:
        out = {
            "symbol": self.symbol,
            "pe_ratio": self.pe_ratio,
            "pb_ratio": self.pb_ratio,
            "ps_ratio": self.ps_ratio,
            "roe": self.roe,
            "roa": self.roa,
            "gross_margin": self.gross_margin,
            "profit_margin": self.profit_margin,
            "revenue_growth": self.revenue_growth,
            "earnings_growth": self.earnings_growth,
            "debt_to_equity": self.debt_to_equity,
            "current_ratio": self.current_ratio,
            "free_cash_flow": self.free_cash_flow,
            "market_cap": self.market_cap,
            "source": self.source,
        }
        if self.raw:
            out.update(self.raw)
        return out
