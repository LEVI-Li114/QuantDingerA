"""Tushare-backed A-share provider.

Current implementation scope:
- Daily / weekly bars
- Latest quote approximation from recent daily bars + daily_basic
- Company metadata from stock_basic
- Daily fundamentals from daily_basic

It is intentionally safe-by-default:
- If token is missing, all methods quietly fall back.
- If a Tushare permission is unavailable, the provider returns partial data.
- Intraday minute bars are left to fallback providers for now.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

from app.config import APIKeys
from app.market_domains.a_share.models import AShareBar, AShareFundamental, AShareQuote
from app.market_domains.a_share.normalizers import infer_board, infer_exchange, normalize_symbol, to_tushare_symbol
from app.utils.logger import get_logger

logger = get_logger(__name__)

_API_URL = "https://api.tushare.pro"


def _safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None or value == "":
            return default
        out = float(value)
        if out != out:  # NaN
            return default
        return out
    except Exception:
        return default


def _ts_date_from_unix(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y%m%d")


def _unix_from_trade_date(ds: str) -> int:
    return int(datetime.strptime(str(ds), "%Y%m%d").replace(tzinfo=timezone.utc).timestamp())


class TushareAShareProvider:
    name = "tushare"

    def __init__(self):
        self.token = (APIKeys.TUSHARE_TOKEN or "").strip()
        self._company_cache: Dict[str, Dict[str, Any]] = {}

    @property
    def enabled(self) -> bool:
        return bool(self.token)

    def _call(
        self,
        api_name: str,
        params: Optional[Dict[str, Any]] = None,
        fields: str = "",
    ) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []
        payload = {
            "api_name": api_name,
            "token": self.token,
            "params": params or {},
            "fields": fields or "",
        }
        try:
            resp = requests.post(_API_URL, json=payload, timeout=20)
            data = resp.json() if resp.text else {}
        except Exception as exc:
            logger.debug("Tushare request failed api=%s: %s", api_name, exc)
            return []

        if not isinstance(data, dict):
            return []
        if data.get("code") not in (0, None):
            logger.debug(
                "Tushare API error api=%s code=%s msg=%s",
                api_name,
                data.get("code"),
                data.get("msg"),
            )
            return []
        block = data.get("data") or {}
        fields_list = block.get("fields") or []
        items = block.get("items") or []
        out: List[Dict[str, Any]] = []
        for row in items:
            if isinstance(row, (list, tuple)):
                out.append({fields_list[i]: row[i] for i in range(min(len(fields_list), len(row)))})
        return out

    def _fetch_company_row(self, symbol: str) -> Optional[Dict[str, Any]]:
        ts_code = to_tushare_symbol(symbol)
        if ts_code in self._company_cache:
            return self._company_cache[ts_code]
        rows = self._call(
            "stock_basic",
            params={"ts_code": ts_code},
            fields="ts_code,symbol,name,area,industry,market,list_date,exchange",
        )
        row = rows[0] if rows else None
        if row:
            self._company_cache[ts_code] = row
        return row

    def _fetch_daily_basic_latest(self, symbol: str, end_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
        end = end_date or datetime.now(timezone.utc).strftime("%Y%m%d")
        start = (datetime.now(timezone.utc) - timedelta(days=45)).strftime("%Y%m%d")
        rows = self._call(
            "daily_basic",
            params={"ts_code": to_tushare_symbol(symbol), "start_date": start, "end_date": end},
            fields=(
                "ts_code,trade_date,close,turnover_rate,turnover_rate_f,volume_ratio,pe,pb,ps_ttm,"
                "total_mv,circ_mv"
            ),
        )
        if not rows:
            return None
        rows.sort(key=lambda x: str(x.get("trade_date") or ""), reverse=True)
        return rows[0]

    def _fetch_daily_rows(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
    ) -> List[Dict[str, Any]]:
        rows = self._call(
            "daily",
            params={"ts_code": to_tushare_symbol(symbol), "start_date": start_date, "end_date": end_date},
            fields="ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount",
        )
        rows.sort(key=lambda x: str(x.get("trade_date") or ""))
        return rows

    def _fetch_adj_factors(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
    ) -> Dict[str, float]:
        rows = self._call(
            "adj_factor",
            params={"ts_code": to_tushare_symbol(symbol), "start_date": start_date, "end_date": end_date},
            fields="ts_code,trade_date,adj_factor",
        )
        out: Dict[str, float] = {}
        for row in rows:
            td = str(row.get("trade_date") or "")
            af = _safe_float(row.get("adj_factor"))
            if td and af is not None:
                out[td] = af
        return out

    @staticmethod
    def _apply_adjustment(df: pd.DataFrame, adjust: str) -> pd.DataFrame:
        if df.empty or "adj_factor" not in df.columns:
            return df
        adj = str(adjust or "").strip().lower()
        if adj not in ("qfq", "hfq"):
            return df

        ref = None
        if adj == "qfq":
            ref = _safe_float(df["adj_factor"].iloc[-1], 1.0) or 1.0
        elif adj == "hfq":
            ref = _safe_float(df["adj_factor"].iloc[0], 1.0) or 1.0
        if not ref:
            return df

        ratio = df["adj_factor"].astype(float) / float(ref)
        for col in ("open", "high", "low", "close", "pre_close", "change"):
            if col in df.columns:
                df[col] = df[col].astype(float) * ratio
        return df

    def _fetch_daily_dataframe(self, symbol: str, start_date: str, end_date: str, adjust: str) -> pd.DataFrame:
        rows = self._fetch_daily_rows(symbol, start_date, end_date)
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows)
        if df.empty:
            return df
        for col in ("open", "high", "low", "close", "pre_close", "change", "pct_chg", "vol", "amount"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        adj_map = self._fetch_adj_factors(symbol, start_date, end_date)
        if adj_map:
            df["adj_factor"] = df["trade_date"].map(adj_map)
            df = self._apply_adjustment(df, adjust)
        else:
            df["adj_factor"] = None
        df["trade_date"] = df["trade_date"].astype(str)
        df["dt"] = pd.to_datetime(df["trade_date"], format="%Y%m%d", utc=True, errors="coerce")
        df = df.dropna(subset=["dt"]).sort_values("dt")
        return df

    @staticmethod
    def _daily_df_to_bars(df: pd.DataFrame) -> List[AShareBar]:
        out: List[AShareBar] = []
        if df.empty:
            return out
        for _, row in df.iterrows():
            ts = int(row["dt"].timestamp())
            out.append(
                AShareBar(
                    time=ts,
                    open=round(float(row["open"]), 4),
                    high=round(float(row["high"]), 4),
                    low=round(float(row["low"]), 4),
                    close=round(float(row["close"]), 4),
                    volume=round(float(row.get("vol") or 0), 2),
                    amount=round(float(row.get("amount") or 0), 2) if row.get("amount") is not None else None,
                    adj_factor=_safe_float(row.get("adj_factor")),
                    source="tushare",
                )
            )
        return out

    @staticmethod
    def _weekly_df_to_bars(df: pd.DataFrame) -> List[AShareBar]:
        if df.empty:
            return []
        weekly = (
            df.set_index("dt")
            .resample("W-FRI")
            .agg(
                {
                    "open": "first",
                    "high": "max",
                    "low": "min",
                    "close": "last",
                    "vol": "sum",
                    "amount": "sum",
                    "adj_factor": "last",
                }
            )
            .dropna(subset=["open", "high", "low", "close"])
            .reset_index()
        )
        out: List[AShareBar] = []
        for _, row in weekly.iterrows():
            out.append(
                AShareBar(
                    time=int(row["dt"].timestamp()),
                    open=round(float(row["open"]), 4),
                    high=round(float(row["high"]), 4),
                    low=round(float(row["low"]), 4),
                    close=round(float(row["close"]), 4),
                    volume=round(float(row.get("vol") or 0), 2),
                    amount=round(float(row.get("amount") or 0), 2) if row.get("amount") is not None else None,
                    adj_factor=_safe_float(row.get("adj_factor")),
                    source="tushare",
                )
            )
        return out

    def get_quote(self, symbol: str) -> Optional[AShareQuote]:
        if not self.enabled:
            return None
        company = self._fetch_company_row(symbol) or {}
        end = datetime.now(timezone.utc).strftime("%Y%m%d")
        start = (datetime.now(timezone.utc) - timedelta(days=20)).strftime("%Y%m%d")
        df = self._fetch_daily_dataframe(symbol, start, end, adjust="qfq")
        if df.empty:
            return None
        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else latest
        basic = self._fetch_daily_basic_latest(symbol, end_date=str(latest["trade_date"])) or {}
        last = _safe_float(latest.get("close"), 0.0) or 0.0
        prev_close = _safe_float(prev.get("close"), last) or last
        change = last - prev_close if prev_close is not None else None
        change_pct = ((change / prev_close) * 100.0) if prev_close else 0.0
        name = str(company.get("name") or normalize_symbol(symbol))
        return AShareQuote(
            symbol=to_tushare_symbol(symbol),
            name=name,
            last=round(last, 4),
            open=_safe_float(latest.get("open")),
            high=_safe_float(latest.get("high")),
            low=_safe_float(latest.get("low")),
            previous_close=round(prev_close, 4) if prev_close is not None else None,
            change=round(change, 4) if change is not None else None,
            change_percent=round(change_pct, 2) if change_pct is not None else None,
            amount=_safe_float(basic.get("amount"), _safe_float(latest.get("amount"))),
            turnover_rate=_safe_float(basic.get("turnover_rate")),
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
        if not self.enabled:
            return []
        tf = str(timeframe or "").strip().upper()
        if tf not in ("1D", "1W"):
            return []

        lim = max(int(limit or 1), 1)
        end_dt = datetime.now(timezone.utc)
        if before_time:
            end_dt = datetime.fromtimestamp(int(before_time), tz=timezone.utc)
        lookback_days = (lim * 3 + 40) if tf == "1D" else (lim * 10 + 50)
        start_dt = end_dt - timedelta(days=lookback_days)
        start_date = start_dt.strftime("%Y%m%d")
        end_date = end_dt.strftime("%Y%m%d")

        df = self._fetch_daily_dataframe(symbol, start_date, end_date, adjust=adjust)
        if df.empty:
            return []
        if after_time is not None:
            df = df[df["dt"] >= datetime.fromtimestamp(int(after_time), tz=timezone.utc)]
        if before_time:
            df = df[df["dt"] < datetime.fromtimestamp(int(before_time), tz=timezone.utc)]
        if df.empty:
            return []

        bars = self._daily_df_to_bars(df) if tf == "1D" else self._weekly_df_to_bars(df)
        if after_time is not None:
            bars = [bar for bar in bars if bar.time >= int(after_time)]
        if before_time:
            bars = [bar for bar in bars if bar.time < int(before_time)]
        return bars[-lim:] if len(bars) > lim else bars

    def get_fundamental(self, symbol: str) -> Optional[AShareFundamental]:
        if not self.enabled:
            return None
        basic = self._fetch_daily_basic_latest(symbol)
        if not basic:
            return None
        return AShareFundamental(
            symbol=to_tushare_symbol(symbol),
            pe_ratio=_safe_float(basic.get("pe")),
            pb_ratio=_safe_float(basic.get("pb")),
            ps_ratio=_safe_float(basic.get("ps_ttm")),
            market_cap=_safe_float(basic.get("total_mv")),
            source=self.name,
            raw={
                "trade_date": basic.get("trade_date"),
                "turnover_rate": _safe_float(basic.get("turnover_rate")),
                "turnover_rate_f": _safe_float(basic.get("turnover_rate_f")),
                "volume_ratio": _safe_float(basic.get("volume_ratio")),
                "circ_mv": _safe_float(basic.get("circ_mv")),
            },
        )

    def get_company(self, symbol: str) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        row = self._fetch_company_row(symbol)
        if not row:
            canonical = normalize_symbol(symbol)
            return {
                "symbol": canonical,
                "exchange": infer_exchange(canonical),
                "board": infer_board(canonical),
                "country": "CN",
                "source": self.name,
            }
        canonical = normalize_symbol(symbol)
        return {
            "symbol": canonical,
            "name": row.get("name") or canonical,
            "industry": row.get("industry"),
            "exchange": infer_exchange(canonical),
            "board": infer_board(canonical),
            "country": "CN",
            "list_date": row.get("list_date"),
            "source": self.name,
        }
