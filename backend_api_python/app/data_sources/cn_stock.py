"""A-share data source backed by the market-domain orchestrator."""

from __future__ import annotations

from typing import Dict, List, Any, Optional

from app.data_sources.base import BaseDataSource
from app.market_domains.a_share import AShareOrchestrator
from app.utils.logger import get_logger

logger = get_logger(__name__)


class CNStockDataSource(BaseDataSource):
    """A-share data source with provider orchestration."""

    name = "CNStock/orchestrated"

    def __init__(self):
        self.orchestrator = AShareOrchestrator()

    def get_ticker(self, symbol: str) -> Dict[str, Any]:
        ticker = self.orchestrator.get_quote(symbol)
        return {
            "last": ticker.get("last", 0),
            "change": ticker.get("change", 0),
            "changePercent": ticker.get("changePercent", 0),
            "high": ticker.get("high", 0),
            "low": ticker.get("low", 0),
            "open": ticker.get("open", 0),
            "previousClose": ticker.get("previousClose", 0),
            "name": ticker.get("name", ""),
            "symbol": ticker.get("symbol", symbol),
            "amount": ticker.get("amount"),
            "turnoverRate": ticker.get("turnoverRate"),
            "highLimit": ticker.get("highLimit"),
            "lowLimit": ticker.get("lowLimit"),
            "paused": ticker.get("paused"),
            "isST": ticker.get("isST"),
            "source": ticker.get("source", "none"),
        }

    def get_kline(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        before_time: Optional[int] = None,
        after_time: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        lim = max(int(limit or 300), 1)
        rows = self.orchestrator.get_kline(
            symbol=symbol,
            timeframe=timeframe,
            limit=lim,
            before_time=before_time,
            after_time=after_time,
        )
        return self.filter_and_limit(
            rows,
            limit=lim,
            before_time=before_time,
            after_time=after_time,
            truncate=(after_time is None),
        )
