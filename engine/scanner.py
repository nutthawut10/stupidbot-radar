"""
StupidBot Radar — Multi-Coin Real-Time Scanner Engine.

Scans Top 24 Crypto Pairs concurrently across timeframes (15m, 1h, 4h, 1d),
computes CDC Action Zone V3 + EMA 50/200 + Wilder RSI(14) + Divergence +
Volume Spike Ratio + Composite Radar Score, and builds both the live scanner
table and deep single-coin ECharts inspector payloads.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from data.market_data import ALL_SYMBOLS, SUPPORTED_TIMEFRAMES, THAILAND_TZ, get_coin_spec, normalize_symbol
from engine.indicators import analyze_ohlcv
from exchanges.market_feed import MarketFeed


class RadarScanner:
    """Multi-coin crypto scanner powered by MarketFeed + Quant Indicators."""

    def __init__(self, feed: Optional[MarketFeed] = None) -> None:
        self.feed = feed or MarketFeed()

    async def scan_market(
        self,
        symbols: Optional[List[str]] = None,
        timeframe: str = "1h",
        exchange: str = "auto",
        rsi_oversold: float = 30.0,
        rsi_overbought: float = 70.0,
        volume_spike_threshold: float = 1.8,
        force_offline: bool = False,
    ) -> Dict[str, Any]:
        tf = timeframe if timeframe in SUPPORTED_TIMEFRAMES else "1h"
        target_symbols = [s.upper() for s in (symbols or ALL_SYMBOLS)]

        ohlcv_map = await self.feed.fetch_many(
            target_symbols,
            timeframe=tf,
            limit=260,
            exchange=exchange,
            force_offline=force_offline,
        )

        def _compute_scan_rows() -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
            computed_rows: List[Dict[str, Any]] = []
            computed_sources: Dict[str, int] = {}
            for sym in target_symbols:
                candles, src = ohlcv_map[sym]
                computed_sources[src] = computed_sources.get(src, 0) + 1
                analysis = analyze_ohlcv(
                    candles,
                    rsi_oversold=rsi_oversold,
                    rsi_overbought=rsi_overbought,
                    volume_spike_threshold=volume_spike_threshold,
                    timeframe=tf,
                )
                spec = get_coin_spec(sym)
                latest = analysis["latest"]

                # Compact sparkline (last 24 close prices) for sleek scanner table visuals
                closes_24 = analysis["series"]["close"][-24:]
                quote_currency = "THB" if src == "bitkub" else "USDT"

                computed_rows.append(
                    {
                        "symbol": sym,
                        "name": spec.name,
                        "category": spec.category,
                        "timeframe": tf,
                        "data_source": src,
                        "quote_currency": quote_currency,
                        "sparkline": closes_24,
                        **latest,
                    }
                )
            computed_rows.sort(key=lambda r: (r["radar_score"], r["volume_ratio"]), reverse=True)
            return computed_rows, computed_sources

        rows, source_counts = await asyncio.to_thread(_compute_scan_rows)

        zone_counts = {z: 0 for z in ("GREEN", "BLUE", "AQUA", "YELLOW", "ORANGE", "RED")}
        for r in rows:
            zone_counts[r["cdc_zone"]] = zone_counts.get(r["cdc_zone"], 0) + 1

        strong_buys = [r for r in rows if r["verdict"] == "STRONG BUY"]
        buy_watches = [r for r in rows if r["verdict"] == "BUY WATCH"]
        strong_sells = [r for r in rows if r["verdict"] == "STRONG SELL"]
        vol_spikes = [r for r in rows if r["volume_spike"]]
        rsi_alerts = [r for r in rows if r["rsi_status"] != "NEUTRAL" or r["rsi_divergence"] != "NONE"]
        fresh_flips = [r for r in rows if r["fresh_buy"] or r["fresh_sell"]]
        avg_score = round(sum(r["radar_score"] for r in rows) / len(rows), 1) if rows else 50.0

        primary_source = max(source_counts.items(), key=lambda kv: kv[1])[0] if source_counts else "offline_sim"

        return {
            "scanned_at": datetime.now(THAILAND_TZ).strftime("%Y-%m-%d %H:%M:%S ICT"),
            "timeframe": tf,
            "data_source": primary_source,
            "source_breakdown": source_counts,
            "total_scanned": len(rows),
            "summary": {
                "total_coins": len(rows),
                "strong_buy_count": len(strong_buys),
                "buy_watch_count": len(buy_watches),
                "strong_sell_count": len(strong_sells),
                "volume_spike_count": len(vol_spikes),
                "rsi_alert_count": len(rsi_alerts),
                "fresh_flip_count": len(fresh_flips),
                "green_zone_count": zone_counts["GREEN"],
                "avg_radar_score": avg_score,
                "top_opportunity": rows[0]["symbol"] if rows else "BTC",
                "top_opportunity_score": rows[0]["radar_score"] if rows else 50.0,
                "zone_counts": zone_counts,
            },
            "coins": rows,
        }

    async def inspect_coin(
        self,
        symbol: str,
        timeframe: str = "1h",
        exchange: str = "auto",
        rsi_oversold: float = 30.0,
        rsi_overbought: float = 70.0,
        volume_spike_threshold: float = 1.8,
        force_offline: bool = False,
        bars_to_show: int = 160,
    ) -> Dict[str, Any]:
        """Return deep single-coin indicator breakdown + full ECharts series."""
        sym = normalize_symbol(symbol)
        tf = timeframe if timeframe in SUPPORTED_TIMEFRAMES else "1h"

        candles, src = await self.feed.fetch_ohlcv(
            sym,
            timeframe=tf,
            limit=260,
            exchange=exchange,
            force_offline=force_offline,
        )
        analysis = await asyncio.to_thread(
            analyze_ohlcv,
            candles,
            rsi_oversold=rsi_oversold,
            rsi_overbought=rsi_overbought,
            volume_spike_threshold=volume_spike_threshold,
            timeframe=tf,
        )
        spec = get_coin_spec(sym)
        series = analysis["series"]
        n = len(series["timestamps"])
        start = max(0, n - int(bars_to_show))

        # Slice aligned chart arrays
        sliced = {k: v[start:] for k, v in series.items()}

        # Build clean BUY / SELL signal markers for ECharts markPoint
        buy_markers: List[Dict[str, Any]] = []
        sell_markers: List[Dict[str, Any]] = []
        m = len(sliced["timestamps"])
        for i in range(m):
            if sliced["fresh_buy"][i]:
                buy_markers.append(
                    {
                        "index": i,
                        "time": sliced["timestamps"][i],
                        "price": sliced["close"][i],
                        "label": "BUY",
                    }
                )
            if sliced["fresh_sell"][i]:
                sell_markers.append(
                    {
                        "index": i,
                        "time": sliced["timestamps"][i],
                        "price": sliced["close"][i],
                        "label": "SELL",
                    }
                )

        # Build contiguous GREEN / RED CDC background zones for ECharts markArea
        zone_areas: List[Dict[str, Any]] = []
        i = 0
        while i < m:
            z = sliced["cdc_zones"][i]
            if z in ("GREEN", "RED"):
                j = i
                while j + 1 < m and sliced["cdc_zones"][j + 1] == z:
                    j += 1
                zone_areas.append(
                    {
                        "zone": z,
                        "start_time": sliced["timestamps"][i],
                        "end_time": sliced["timestamps"][j],
                    }
                )
                i = j + 1
            else:
                i += 1

        return {
            "symbol": sym,
            "name": spec.name,
            "category": spec.category,
            "timeframe": tf,
            "data_source": src,
            "quote_currency": "THB" if src == "bitkub" else "USDT",
            "latest": analysis["latest"],
            "chart": {
                **sliced,
                "buy_markers": buy_markers[-16:],
                "sell_markers": sell_markers[-16:],
                "zone_areas": zone_areas,
            },
        }
