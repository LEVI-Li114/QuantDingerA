"""Base protocol for A-share providers."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Protocol

from app.market_domains.a_share.models import AShareBar, AShareFundamental, AShareQuote


class AShareProvider(Protocol):
    name: str

    def get_quote(self, symbol: str) -> Optional[AShareQuote]:
        ...

    def get_bars(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        before_time: Optional[int] = None,
        after_time: Optional[int] = None,
        adjust: str = "qfq",
    ) -> List[AShareBar]:
        ...

    def get_fundamental(self, symbol: str) -> Optional[AShareFundamental]:
        ...

    def get_company(self, symbol: str) -> Optional[Dict[str, Any]]:
        ...
