"""Symbol normalizers for A-share providers."""

from __future__ import annotations


def normalize_symbol(symbol: str) -> str:
    s = (symbol or "").strip().upper()
    if not s:
        return s
    if s.startswith("SH") and len(s) == 8 and s[2:].isdigit():
        return s[2:] + ".SH"
    if s.startswith("SZ") and len(s) == 8 and s[2:].isdigit():
        return s[2:] + ".SZ"
    if s.endswith(".SS"):
        return s[:-3] + ".SH"
    if s.endswith(".SH") or s.endswith(".SZ"):
        return s
    if s.isdigit() and len(s) == 6:
        return s + (".SH" if s.startswith("6") else ".SZ")
    return s


def infer_exchange(symbol: str) -> str:
    s = normalize_symbol(symbol)
    if s.endswith(".SH"):
        return "SSE"
    if s.endswith(".SZ"):
        return "SZSE"
    return ""


def infer_board(symbol: str) -> str:
    s = normalize_symbol(symbol)
    digits = s[:6]
    if digits.startswith("688"):
        return "STAR"
    if digits.startswith("300"):
        return "ChiNext"
    if digits.startswith(("600", "601", "603", "605")):
        return "MainBoard"
    if digits.startswith(("000", "001", "002", "003")):
        return "MainBoard"
    return "Unknown"


def to_tencent_symbol(symbol: str) -> str:
    s = normalize_symbol(symbol)
    if s.endswith(".SH"):
        return "SH" + s[:6]
    if s.endswith(".SZ"):
        return "SZ" + s[:6]
    return s


def to_tushare_symbol(symbol: str) -> str:
    return normalize_symbol(symbol)


def to_yfinance_symbol(symbol: str) -> str:
    s = normalize_symbol(symbol)
    if s.endswith(".SH"):
        return s[:6] + ".SS"
    return s
