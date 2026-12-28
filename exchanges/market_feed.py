"""
Public Exchange Market Feed (Binance & Bitkub REST — Zero API Key Needed!)
with seamless deterministic offline fallback so scanning, charting, and
backtesting ALWAYS work cleanly even offline or rate-limited.
"""

from __future__ import annotations

import asyncio
import math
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

BINANCE_KLINES_URLS = (
    "https://api.binance.com/api/v3/klines",
    "https://data-api.binance.vision/api/v3/klines",
)
BINANCE_KLINES_URL = BINANCE_KLINES_URLS[0]
BITKUB_HISTORY_URL = "https://api.bitkub.com/tradingview/history"
MAX_LIVE_STALE_SEC = 14 * 86400  # Reject delisted/halted pairs frozen >14 days in the past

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
        timeout_sec: float = 6.0,
        prefer_offline: bool = False,
    ) -> None:
        self.cache_ttl_sec = cache_ttl_sec
        self.timeout_sec = timeout_sec
        self.prefer_offline = prefer_offline
        # Cache key: (source_pref, symbol, timeframe, limit) -> (expires_at, source_used, candles)
        self._cache: Dict[Tuple[str, str, str, int], Tuple[float, str, List[Dict[str, Any]]]] = {}
        self._last_network_fail_ts: float = 0.0
        self._consecutive_net_errors: int = 0
        self._network_cooldown_sec: float = 60.0

    def clear_cache(self) -> None:
        self._cache.clear()
        self._last_network_fail_ts = 0.0
        self._consecutive_net_errors = 0

    def _record_net_success(self) -> None:
        self._consecutive_net_errors = 0

    def _record_net_failure(self, rate_limited: bool = False) -> None:
        if rate_limited:
            self._last_network_fail_ts = time.monotonic()
            return
        self._consecutive_net_errors += 1
        if self._consecutive_net_errors >= 3:
            self._last_network_fail_ts = time.monotonic()

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 260,
        exchange: str = "auto",
        force_offline: bool = False,
        client: Optional[httpx.AsyncClient] = None,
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

        # If recent live calls timed out globally (or hit rate limit), avoid hanging every symbol
        if self._last_network_fail_ts and (now - self._last_network_fail_ts) < self._network_cooldown_sec:
            candles = list(generate_ohlcv_series(sym, tf, bars=lim, for_backtest=False))
            return candles, "offline_sim"

        candles: Optional[List[Dict[str, Any]]] = None
        source_used = "offline_sim"

        if ex in ("auto", "binance"):
            candles = await self._fetch_binance(sym, tf, lim, client=client)
            if candles and len(candles) >= 60:
                source_used = "binance"

        if not candles and ex in ("auto", "bitkub"):
            spec = COIN_MAP.get(sym)
            if spec is None or spec.bitkub_supported:
                candles = await self._fetch_bitkub(sym, tf, lim, client=client)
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
        concurrency: int = 12,
    ) -> Dict[str, Tuple[List[Dict[str, Any]], str]]:
        """Fetch OHLCV concurrently across multiple symbols sharing a single pooled HTTP client."""
        sem = asyncio.Semaphore(concurrency)
        ex = (exchange or "auto").lower()
        need_http = not (force_offline or self.prefer_offline or ex == "offline")

        async def _worker(sym: str, shared_client: Optional[httpx.AsyncClient]) -> Tuple[str, Tuple[List[Dict[str, Any]], str]]:
            async with sem:
                res = await self.fetch_ohlcv(
                    sym,
                    timeframe=timeframe,
                    limit=limit,
                    exchange=exchange,
                    force_offline=force_offline,
                    client=shared_client,
                )
                return sym, res

        if not need_http:
            pairs = await asyncio.gather(*[_worker(s, None) for s in symbols])
            return dict(pairs)

        limits = httpx.Limits(max_connections=16, max_keepalive_connections=16)
        async with httpx.AsyncClient(timeout=self.timeout_sec, limits=limits) as shared_client:
            pairs = await asyncio.gather(*[_worker(s, shared_client) for s in symbols])
            return dict(pairs)

    async def _fetch_binance(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        client: Optional[httpx.AsyncClient] = None,
    ) -> Optional[List[Dict[str, Any]]]:
        pair = f"{symbol}USDT"
        params = {"symbol": pair, "interval": timeframe, "limit": limit}
        last_failed_net = False

        for url in BINANCE_KLINES_URLS:
            try:
                if client is not None:
                    resp = await client.get(url, params=params)
                else:
                    async with httpx.AsyncClient(timeout=self.timeout_sec) as own_client:
                        resp = await own_client.get(url, params=params)
                if resp.status_code in (418, 429):
                    self._record_net_failure(rate_limited=True)
                    continue
                if resp.status_code == 451:
                    # Region geo-block on primary endpoint -> try public data-api mirror
                    continue
                if resp.status_code != 200:
                    return None
                raw = resp.json()
                if not isinstance(raw, list) or len(raw) < 60:
                    return None
                candles: List[Dict[str, Any]] = []
                for row in raw:
                    if not isinstance(row, (list, tuple)) or len(row) < 6:
                        continue
                    ts_ms = int(row[0])
                    o, h, l, c, v = float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5])
                    if not (
                        math.isfinite(o)
                        and math.isfinite(h)
                        and math.isfinite(l)
                        and math.isfinite(c)
                        and math.isfinite(v)
                        and c > 0.0
                        and v >= 0.0
                    ):
                        continue
                    dt_th = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).astimezone(THAILAND_TZ)
                    candles.append(
                        {
                            "timestamp": ts_ms,
                            "time_iso": dt_th.strftime("%Y-%m-%d %H:%M"),
                            "open": o,
                            "high": h,
                            "low": l,
                            "close": c,
                            "volume": v,
                        }
                    )
                if len(candles) < 60:
                    return None
                # Reject delisted/halted pairs whose latest candle is frozen far in the past
                latest_sec = candles[-1]["timestamp"] / 1000.0
                if (time.time() - latest_sec) > MAX_LIVE_STALE_SEC:
                    return None
                self._record_net_success()
                return candles
            except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError):
                last_failed_net = True
                continue

        if last_failed_net:
            self._record_net_failure(rate_limited=False)
        return None

    async def _fetch_bitkub(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
        client: Optional[httpx.AsyncClient] = None,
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
            if client is not None:
                resp = await client.get(BITKUB_HISTORY_URL, params=params)
            else:
                async with httpx.AsyncClient(timeout=self.timeout_sec) as own_client:
                    resp = await own_client.get(BITKUB_HISTORY_URL, params=params)
            if resp.status_code in (418, 429):
                self._record_net_failure(rate_limited=True)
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
                fo, fh, fl, fc, fv = float(o), float(h), float(l), float(c), float(v)
                if not (
                    math.isfinite(fo)
                    and math.isfinite(fh)
                    and math.isfinite(fl)
                    and math.isfinite(fc)
                    and math.isfinite(fv)
                    and fc > 0.0
                    and fv >= 0.0
                ):
                    continue
                ts_ms = int(t_s) * 1000
                dt_th = datetime.fromtimestamp(int(t_s), tz=timezone.utc).astimezone(THAILAND_TZ)
                candles.append(
                    {
                        "timestamp": ts_ms,
                        "time_iso": dt_th.strftime("%Y-%m-%d %H:%M"),
                        "open": fo,
                        "high": fh,
                        "low": fl,
                        "close": fc,
                        "volume": fv,
                    }
                )
            if len(candles) < 60:
                return None
            self._record_net_success()
            return candles
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError):
            self._record_net_failure(rate_limited=False)
            return None
