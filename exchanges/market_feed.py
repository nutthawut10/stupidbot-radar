"""
Public Exchange Market Feed (Binance & Bitkub REST — Zero API Key Needed!)
with seamless deterministic offline fallback so scanning, charting, and
backtesting ALWAYS work cleanly even offline or rate-limited.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from data.market_data import (
    COIN_MAP,
    SUPPORTED_TIMEFRAMES,
    THAILAND_TZ,
    TIMEFRAME_MINUTES,
    generate_ohlcv_series,
    normalize_symbol,
)

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
BITKUB_HISTORY_URL = "https://api.bitkub.com/tradingview/history"

BITKUB_RESOLUTION_MAP = {
    "15m": "15",
    "1h": "60",
    "4h": "240",
    "1d": "1D",
}


class MarketFeed:
    """
    Async public market feed client supporting Binance USDT pairs, Bitkub THB
    pairs, and automatic deterministic offline fallback.
    """

    def __init__(
        self,
        cache_ttl_sec: float = 45.0,
        timeout_sec: float = 4.0,
        prefer_offline: bool = False,
    ) -> None:
        self.cache_ttl_sec = cache_ttl_sec
        self.timeout_sec = timeout_sec
        self.prefer_offline = prefer_offline
        # Cache key: (source_pref, symbol, timeframe, limit) -> (expires_at, source_used, candles)
        self._cache: Dict[Tuple[str, str, str, int], Tuple[float, str, List[Dict[str, Any]]]] = {}
        self._last_network_fail_ts: float = 0.0
        self._network_cooldown_sec: float = 60.0

    def clear_cache(self) -> None:
        self._cache.clear()
        self._last_network_fail_ts = 0.0

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 260,
        exchange: str = "auto",
        force_offline: bool = False,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Return `(candles, source_used)` where `source_used` is one of:
        `'binance'`, `'bitkub'`, or `'offline_sim'`.
        """
        sym = normalize_symbol(symbol)
        tf = timeframe if timeframe in SUPPORTED_TIMEFRAMES else "1h"
        lim = max(60, min(int(limit), 1000))
        ex = (exchange or "auto").lower()

        if force_offline or self.prefer_offline or ex == "offline":
            return list(generate_ohlcv_series(sym, tf, bars=lim, for_backtest=False)), "offline_sim"

        cache_key = (ex, sym, tf, lim)
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[2], cached[1]

        # If recent live calls timed out globally, avoid hanging every symbol
        if self._last_network_fail_ts and (now - self._last_network_fail_ts) < self._network_cooldown_sec:
            candles = list(generate_ohlcv_series(sym, tf, bars=lim, for_backtest=False))
            return candles, "offline_sim"

        candles: Optional[List[Dict[str, Any]]] = None
        source_used = "offline_sim"

        if ex in ("auto", "binance"):
            candles = await self._fetch_binance(sym, tf, lim)
            if candles and len(candles) >= 60:
                source_used = "binance"

        if not candles and ex in ("auto", "bitkub"):
            spec = COIN_MAP.get(sym)
            if spec is None or spec.bitkub_supported:
                candles = await self._fetch_bitkub(sym, tf, lim)
                if candles and len(candles) >= 60:
                    source_used = "bitkub"

        if not candles:
            candles = list(generate_ohlcv_series(sym, tf, bars=lim, for_backtest=False))
            source_used = "offline_sim"
        else:
            self._cache[cache_key] = (now + self.cache_ttl_sec, source_used, candles)

        return candles, source_used

    async def fetch_many(
        self,
        symbols: List[str],
        timeframe: str = "1h",
        limit: int = 260,
        exchange: str = "auto",
        force_offline: bool = False,
        concurrency: int = 8,
    ) -> Dict[str, Tuple[List[Dict[str, Any]], str]]:
        """Fetch OHLCV concurrently across multiple symbols with bounded semaphore."""
        sem = asyncio.Semaphore(concurrency)

        async def _worker(sym: str) -> Tuple[str, Tuple[List[Dict[str, Any]], str]]:
            async with sem:
                res = await self.fetch_ohlcv(
                    sym,
                    timeframe=timeframe,
                    limit=limit,
                    exchange=exchange,
                    force_offline=force_offline,
                )
                return sym, res

        pairs = await asyncio.gather(*[_worker(s) for s in symbols])
        return dict(pairs)

    async def _fetch_binance(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
    ) -> Optional[List[Dict[str, Any]]]:
        pair = f"{symbol}USDT"
        params = {"symbol": pair, "interval": timeframe, "limit": limit}
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.get(BINANCE_KLINES_URL, params=params)
                if resp.status_code in (418, 429):
                    self._last_network_fail_ts = time.monotonic()
                    return None
                if resp.status_code != 200:
                    return None
                raw = resp.json()
                if not isinstance(raw, list) or len(raw) < 60:
                    return None
                candles: List[Dict[str, Any]] = []
                for row in raw:
                    ts_ms = int(row[0])
                    dt_th = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).astimezone(THAILAND_TZ)
                    candles.append(
                        {
                            "timestamp": ts_ms,
                            "time_iso": dt_th.strftime("%Y-%m-%d %H:%M"),
                            "open": float(row[1]),
                            "high": float(row[2]),
                            "low": float(row[3]),
                            "close": float(row[4]),
                            "volume": float(row[5]),
                        }
                    )
                return candles
        except (httpx.HTTPError, ValueError, KeyError, OSError):
            self._last_network_fail_ts = time.monotonic()
            return None

    async def _fetch_bitkub(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
    ) -> Optional[List[Dict[str, Any]]]:
        resolution = BITKUB_RESOLUTION_MAP.get(timeframe, "60")
        now_sec = int(time.time())
        step_sec = TIMEFRAME_MINUTES.get(timeframe, 60) * 60
        from_sec = now_sec - step_sec * (limit + 5)
        params = {
            "symbol": f"{symbol}_THB",
            "resolution": resolution,
            "from": from_sec,
            "to": now_sec,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                resp = await client.get(BITKUB_HISTORY_URL, params=params)
                if resp.status_code in (418, 429):
                    self._last_network_fail_ts = time.monotonic()
                    return None
                if resp.status_code != 200:
                    return None
                data = resp.json()
                if not isinstance(data, dict) or data.get("s") != "ok":
                    return None
                ts_list = data.get("t", [])
                if len(ts_list) < 60:
                    return None
                candles: List[Dict[str, Any]] = []
                for t_s, o, h, l, c, v in zip(
                    ts_list[-limit:],
                    data.get("o", [])[-limit:],
                    data.get("h", [])[-limit:],
                    data.get("l", [])[-limit:],
                    data.get("c", [])[-limit:],
                    data.get("v", [])[-limit:],
                ):
                    ts_ms = int(t_s) * 1000
                    dt_th = datetime.fromtimestamp(int(t_s), tz=timezone.utc).astimezone(THAILAND_TZ)
                    candles.append(
                        {
                            "timestamp": ts_ms,
                            "time_iso": dt_th.strftime("%Y-%m-%d %H:%M"),
                            "open": float(o),
                            "high": float(h),
                            "low": float(l),
                            "close": float(c),
                            "volume": float(v),
                        }
                    )
                return candles
        except (httpx.HTTPError, ValueError, KeyError, OSError):
            self._last_network_fail_ts = time.monotonic()
            return None
