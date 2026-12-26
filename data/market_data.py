"""
Deterministic 24-Coin 180-Day Multi-Regime Crypto OHLCV Dataset.

Provides realistic, reproducible candle data across 15m, 1h, 4h, and 1d
timeframes so StupidBot Radar works 100% reliably offline, during exchange
rate-limits, and for deterministic 180-day (4,320-bar) strategy backtesting.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Dict, List, Optional

import numpy as np

THAILAND_TZ = timezone(timedelta(hours=7))

TIMEFRAME_MINUTES: Dict[str, int] = {
    "15m": 15,
    "1h": 60,
    "4h": 240,
    "1d": 1440,
}

SUPPORTED_TIMEFRAMES = ("15m", "1h", "4h", "1d")


@dataclass(frozen=True)
class CoinSpec:
    symbol: str
    name: str
    category: str
    base_price: float
    volatility: float
    base_volume: float
    seed: int
    end_regime: str  # Controls realistic current-edge mix across 24 coins
    bitkub_supported: bool = True


TOP_24_COINS: List[CoinSpec] = [
    CoinSpec("BTC", "Bitcoin", "Layer 1", 92400.0, 0.0115, 2150.0, 1031, "strong_breakout", True),
    CoinSpec("ETH", "Ethereum", "Layer 1", 3280.0, 0.0135, 18500.0, 1002, "uptrend_green", True),
    CoinSpec("SOL", "Solana", "Layer 1", 196.0, 0.0185, 240000.0, 1003, "strong_breakout", True),
    CoinSpec("BNB", "BNB Chain", "Exchange", 675.0, 0.0125, 42000.0, 1004, "pullback_aqua", True),
    CoinSpec("XRP", "Ripple", "Payment", 2.38, 0.0175, 48000000.0, 1005, "pre_buy_blue", True),
    CoinSpec("ADA", "Cardano", "Layer 1", 0.88, 0.0180, 62000000.0, 1006, "pullback_aqua", True),
    CoinSpec("DOGE", "Dogecoin", "Meme", 0.345, 0.0210, 410000000.0, 1007, "overbought_warn", True),
    CoinSpec("AVAX", "Avalanche", "Layer 1", 39.5, 0.0190, 520000.0, 1008, "uptrend_green", True),
    CoinSpec("LINK", "Chainlink", "Oracle", 22.8, 0.0170, 980000.0, 1009, "strong_breakout", True),
    CoinSpec("DOT", "Polkadot", "Layer 0", 7.45, 0.0175, 2100000.0, 1010, "bear_red", True),
    CoinSpec("POL", "Polygon", "Layer 2", 0.52, 0.0190, 29000000.0, 1011, "oversold_div", True),
    CoinSpec("UNI", "Uniswap", "DeFi", 13.6, 0.0185, 1450000.0, 1012, "pre_buy_blue", True),
    CoinSpec("SUI", "Sui Network", "Layer 1", 4.18, 0.0225, 18500000.0, 1013, "strong_breakout", True),
    CoinSpec("ARB", "Arbitrum", "Layer 2", 0.84, 0.0195, 22000000.0, 1014, "bear_pullback_orange", True),
    CoinSpec("OP", "Optimism", "Layer 2", 1.92, 0.0200, 9800000.0, 1015, "bear_red", True),
    CoinSpec("NEAR", "NEAR Protocol", "AI / L1", 5.65, 0.0205, 4200000.0, 1016, "uptrend_green", True),
    CoinSpec("ATOM", "Cosmos", "Layer 0", 7.10, 0.0170, 1850000.0, 1017, "pre_sell_yellow", True),
    CoinSpec("LTC", "Litecoin", "Payment", 112.0, 0.0145, 165000.0, 1018, "pullback_aqua", True),
    CoinSpec("BCH", "Bitcoin Cash", "Payment", 468.0, 0.0160, 48000.0, 1019, "pre_sell_yellow", True),
    CoinSpec("TON", "Toncoin", "Layer 1", 5.42, 0.0165, 3600000.0, 1020, "oversold_div", True),
    CoinSpec("AAVE", "Aave", "DeFi", 318.0, 0.0185, 58000.0, 1021, "uptrend_green", True),
    CoinSpec("PEPE", "Pepe", "Meme", 0.0000192, 0.0265, 2200000000000.0, 1022, "bear_sell_flush", False),
    CoinSpec("RENDER", "Render", "AI / GPU", 7.85, 0.0220, 3100000.0, 1023, "strong_breakout", False),
    CoinSpec("FET", "ASI Alliance", "AI Agent", 1.54, 0.0225, 14500000.0, 1024, "bear_pullback_orange", False),
]

COIN_MAP: Dict[str, CoinSpec] = {c.symbol: c for c in TOP_24_COINS}
ALL_SYMBOLS: List[str] = [c.symbol for c in TOP_24_COINS]


def normalize_symbol(symbol: str) -> str:
    """
    Normalize common pair formats ('BTC/USDT', 'BTC-USDT', 'BTCUSDT',
    'THB_BTC', 'BTC_THB', 'btc') into canonical base symbol ('BTC').
    """
    s = str(symbol or "").strip().upper()
    for sep_suffix in ("/USDT", "-USDT", "_USDT", "/THB", "-THB", "_THB"):
        if s.endswith(sep_suffix):
            s = s[: -len(sep_suffix)]
            break
    for prefix in ("THB_", "THB-", "USDT_", "USDT-"):
        if s.startswith(prefix):
            s = s[len(prefix) :]
            break
    if s.endswith("USDT") and len(s) > 4:
        s = s[:-4]
    return s.strip()


def is_supported_symbol(symbol: str) -> bool:
    return normalize_symbol(symbol) in COIN_MAP

# Fixed reference anchor so 180-day backtest metrics are 100% deterministic
ANCHOR_UTC = datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone.utc)


def _session_activity_multiplier(hour_th: int, weekday_th: int) -> float:
    """
    Model realistic global crypto liquidity mapped to Thailand time (UTC+7).
    Peak activity: US open (20:00-23:00 ICT) & Asian morning (08:00-11:00 ICT).
    Quiet chop: 03:00-06:00 ICT and Sunday afternoons.
    """
    if 20 <= hour_th <= 23:
        mult = 1.48
    elif 14 <= hour_th <= 17:
        mult = 1.22  # EU / London session
    elif 8 <= hour_th <= 11:
        mult = 1.26  # Asian open
    elif 3 <= hour_th <= 6:
        mult = 0.68  # Quiet pre-dawn chop
    else:
        mult = 0.96

    if weekday_th in (1, 2, 3):  # Tue-Thu highest institutional trend flow
        mult *= 1.08
    elif weekday_th == 6:  # Sunday quieter
        mult *= 0.86
    return mult


def _apply_tail_regime(
    closes: np.ndarray,
    volumes: np.ndarray,
    regime: str,
    vol_scale: float,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Shape the final ~60 bars cleanly so live scanning across 24 coins exhibits
    a realistic cross-section of all 6 CDC zones, fresh flips, RSI divergences,
    and institutional volume breakouts.
    """
    n = len(closes)
    if n < 70:
        return closes, volumes

    tail = closes.copy()
    vols = volumes.copy()
    base = float(tail[-65])

    if regime == "strong_breakout":
        # Macro uptrend -> tight base -> fresh CDC green breakout + 2.3x volume spike
        path = np.concatenate([
            np.linspace(0.92, 0.99, 25),
            np.linspace(0.99, 0.965, 18),
            np.linspace(0.965, 0.985, 14),
            np.array([0.992, 1.004, 1.018, 1.031, 1.044, 1.058, 1.074, 1.092]),
        ])
        tail[-65:] = base * path
        vols[-3:] *= np.array([1.75, 2.15, 2.55])

    elif regime == "uptrend_green":
        # Clean bullish trend above EMA200 with healthy momentum
        x = np.linspace(0.90, 1.08, 65)
        wave = 0.008 * np.sin(np.linspace(0, 4.2 * np.pi, 65))
        tail[-65:] = base * (x + wave)
        vols[-2:] *= np.array([1.35, 1.55])

    elif regime == "pullback_aqua":
        # Bullish fast > slow, but price pulls back softly between EMA12 and EMA26
        path = np.concatenate([
            np.linspace(0.88, 1.09, 52),
            np.linspace(1.09, 1.052, 13),
        ])
        tail[-65:] = base * path
        vols[-2:] *= np.array([0.95, 1.15])

    elif regime == "pre_buy_blue":
        # Downtrend where price suddenly reclaims both fast & slow EMA before golden cross
        path = np.concatenate([
            np.linspace(1.10, 0.92, 54),
            np.array([0.925, 0.932, 0.941, 0.952, 0.964, 0.976, 0.988, 0.999, 1.010, 1.022, 1.034]),
        ])
        tail[-65:] = base * path
        vols[-2:] *= np.array([1.85, 2.20])

    elif regime == "pre_sell_yellow":
        # Uptrend losing momentum: fast still > slow, close just cracked below slow
        path = np.concatenate([
            np.linspace(0.88, 1.11, 56),
            np.array([1.102, 1.088, 1.072, 1.054, 1.038, 1.022, 1.006, 0.992, 0.978]),
        ])
        tail[-65:] = base * path
        vols[-2:] *= np.array([1.45, 1.92])

    elif regime == "bear_pullback_orange":
        # Bearish trend (fast < slow), temporary relief bounce inside EMA ribbon
        path = np.concatenate([
            np.linspace(1.14, 0.90, 56),
            np.linspace(0.90, 0.945, 9),
        ])
        tail[-65:] = base * path

    elif regime == "bear_red":
        # Clean downtrend below EMA200 & both CDC EMAs
        x = np.linspace(1.14, 0.87, 65)
        wave = 0.007 * np.sin(np.linspace(0, 3.5 * np.pi, 65))
        tail[-65:] = base * (x + wave)
        vols[-1] *= 1.45

    elif regime == "bear_sell_flush":
        # Sharp breakdown with heavy sell volume spike
        path = np.concatenate([
            np.linspace(1.06, 1.01, 48),
            np.linspace(1.01, 0.96, 10),
            np.array([0.945, 0.928, 0.910, 0.892, 0.875, 0.858, 0.840]),
        ])
        tail[-65:] = base * path
        vols[-3:] *= np.array([1.70, 2.10, 2.65])

    elif regime == "overbought_warn":
        # Parabolic surge pushing RSI >= 74 (overbought alert)
        path = np.concatenate([
            np.linspace(0.94, 1.00, 40),
            np.linspace(1.00, 1.24, 25),
        ])
        tail[-65:] = base * path
        vols[-2:] *= np.array([1.95, 2.30])

    elif regime == "oversold_div":
        # Classic Bullish RSI Divergence: Lower Low in price, Higher Low in RSI
        path = np.concatenate([
            np.linspace(1.12, 0.96, 20),
            # First sharp dump (deep low #1 -> very low RSI)
            np.linspace(0.96, 0.835, 12),
            # Bounce
            np.linspace(0.835, 0.905, 12),
            # Slower grind to slightly lower low #2 (shallow loss -> higher RSI)
            np.linspace(0.905, 0.822, 16),
            # Early turn-up
            np.array([0.828, 0.836, 0.845, 0.853, 0.861]),
        ])
        tail[-65:] = base * path
        vols[-2:] *= np.array([1.60, 1.98])

    # Tiny deterministic micro-jitter so no flat synthetic steps
    jitter = np.sin(np.arange(65) * 1.37) * vol_scale * 0.12
    tail[-65:] = np.maximum(tail[-65:] * (1.0 + jitter), base * 0.05)
    return tail, vols


@lru_cache(maxsize=128)
def generate_ohlcv_series(
    symbol: str,
    timeframe: str = "1h",
    bars: int = 360,
    for_backtest: bool = False,
) -> List[Dict[str, float | int | str]]:
    """
    Generate deterministic OHLCV bars for any Top-24 coin and timeframe.

    When `for_backtest=True` and `timeframe='1h'`, default 4,320 bars (180 days)
    span multiple realistic crypto regimes:
      1. Bull Expansion (strong trend follow-through)
      2. Sideways Whipsaw Chop (high false-signal trap for raw EMA crosses)
      3. Bear Correction below EMA200 (tests macro filter discipline)
      4. Recovery Accumulation & Divergence Bottom
      5. Breakout Trend Rally with Institutional Volume Surges
    """
    sym = normalize_symbol(symbol)
    spec = COIN_MAP.get(sym, TOP_24_COINS[0])
    tf = timeframe if timeframe in TIMEFRAME_MINUTES else "1h"
    step_minutes = TIMEFRAME_MINUTES[tf]
    n = max(60, int(bars))

    seed_offset = {"15m": 11, "1h": 23, "4h": 37, "1d": 53}[tf]
    rng = np.random.default_rng(spec.seed * 100 + seed_offset + (777 if for_backtest else 0))

    # Build timestamps ending at ANCHOR_UTC
    step_delta = timedelta(minutes=step_minutes)
    start_dt = ANCHOR_UTC - step_delta * (n - 1)
    timestamps_dt = [start_dt + step_delta * i for i in range(n)]

    # Scale bar volatility by sqrt(timeframe / 60m)
    tf_scale = float(np.sqrt(step_minutes / 60.0))
    sigma = spec.volatility * tf_scale

    # Multi-regime drift & trend persistence schedule across normalized timeline [0..1]
    t_norm = np.linspace(0.0, 1.0, n)
    log_returns = np.zeros(n, dtype=np.float64)
    volumes = np.zeros(n, dtype=np.float64)

    # Pre-compute realistic 180-day multi-regime crypto cycle:
    # Alternating strong institutional trend expansions (above EMA200, high volume at launch)
    # with noisy low-volume sideways whipsaw ranges and bear shakeouts below EMA200.
    # Also ensure US Open (20-23 ICT) & Asian Open (08-11 ICT) sessions carry stronger
    # institutional breakout follow-through than pre-dawn dead zones (03-06 ICT).
    prev_ret = 0.0
    osc_phase = float(rng.uniform(0.0, 2.0 * np.pi))

    for i in range(n):
        u = t_norm[i]
        dt_th = timestamps_dt[i].astimezone(THAILAND_TZ)
        sess_mult = _session_activity_multiplier(dt_th.hour, dt_th.weekday())

        noise = float(rng.normal(0.0, sigma))
        vol_base = spec.base_volume * tf_scale * sess_mult * float(rng.lognormal(0.0, 0.25))

        if u < 0.14:
            # Bull Leg 1: clean uptrend with volume surges on breakouts
            drift = 0.00026 * tf_scale
            ret = drift + 0.16 * prev_ret + noise * 0.72
            if ret > 0.85 * sigma:
                vol_base *= float(rng.uniform(1.95, 3.0))
        elif u < 0.32:
            # Sideways Whipsaw Chop #1: frequent false EMA crosses on LOW volume
            chop_wave = 0.0036 * tf_scale * np.sin(osc_phase + i * 0.19)
            ret = chop_wave - 0.14 * prev_ret + noise * 0.98
            vol_base *= 0.68
        elif u < 0.50:
            # Bear Market below EMA 200 with dead-cat bull traps
            trap_wave = 0.0024 * tf_scale * np.sin(osc_phase + i * 0.14)
            drift = -0.00048 * tf_scale
            ret = drift + trap_wave + noise * 0.88
            if ret < -1.1 * sigma:
                vol_base *= float(rng.uniform(1.80, 2.6))
            elif ret > 0:
                vol_base *= 0.72  # Weak volume on bear-market dead-cat bounces
        elif u < 0.60:
            # Accumulation base & oversold mean-reversion sweeps
            wave = 0.0018 * tf_scale * np.sin(osc_phase + i * 0.15)
            drift = 0.00010 * tf_scale
            ret = drift + wave + noise * 0.80
            if wave > 0.0010 * tf_scale and sess_mult >= 1.15:
                vol_base *= float(rng.uniform(1.80, 2.5))
        elif u < 0.76:
            # Institutional Breakout Trend #2 (strongest high-volume bull leg!)
            drift = 0.00040 * tf_scale
            ret = drift + 0.20 * prev_ret + noise * 0.70
            if ret > 0.75 * sigma and sess_mult >= 1.05:
                vol_base *= float(rng.uniform(2.15, 3.3))
        elif u < 0.89:
            # Sideways Whipsaw Chop #2 (low-volume fakeouts)
            chop_wave = 0.0034 * tf_scale * np.sin(osc_phase + i * 0.22)
            ret = chop_wave - 0.14 * prev_ret + noise * 0.96
            vol_base *= 0.70
        else:
            # Late Bull Expansion #3
            drift = 0.00032 * tf_scale
            ret = drift + 0.18 * prev_ret + noise * 0.72
            if ret > 0.80 * sigma and sess_mult >= 1.05:
                vol_base *= float(rng.uniform(1.95, 2.95))

        # Session-correlated breakout quality (realistic ICT Peak vs Dead-Zone)
        if sess_mult >= 1.22 and ret > 0:
            ret *= 1.18
        elif sess_mult <= 0.75 and ret > 0:
            ret *= 0.65

        log_returns[i] = float(np.clip(ret, -0.14, 0.14))
        volumes[i] = max(vol_base, 1.0)
        prev_ret = log_returns[i]

    # Construct close price path scaled to realistic spec.base_price at the end
    raw_path = np.exp(np.cumsum(log_returns))
    closes = raw_path * (spec.base_price / raw_path[-1])

    # Apply realistic current-edge regime only for live scanner snapshots (not full backtest)
    if not for_backtest:
        closes, volumes = _apply_tail_regime(closes, volumes, spec.end_regime, sigma)

    # Synthesize realistic Open, High, Low around Close
    opens = np.empty(n, dtype=np.float64)
    opens[0] = closes[0] * (1.0 - log_returns[0] * 0.5)
    opens[1:] = closes[:-1]

    wick_up = np.abs(rng.normal(0.0, sigma * 0.42, size=n))
    wick_dn = np.abs(rng.normal(0.0, sigma * 0.42, size=n))
    highs = np.maximum(opens, closes) * (1.0 + wick_up)
    lows = np.minimum(opens, closes) * np.maximum(1.0 - wick_dn, 0.01)

    decimals = 8 if spec.base_price < 0.001 else (4 if spec.base_price < 10 else 2)
    candles: List[Dict[str, float | int | str]] = []
    for i in range(n):
        ts_ms = int(timestamps_dt[i].timestamp() * 1000)
        candles.append(
            {
                "timestamp": ts_ms,
                "time_iso": timestamps_dt[i].astimezone(THAILAND_TZ).strftime("%Y-%m-%d %H:%M"),
                "open": round(float(opens[i]), decimals),
                "high": round(float(highs[i]), decimals),
                "low": round(float(lows[i]), decimals),
                "close": round(float(closes[i]), decimals),
                "volume": round(float(volumes[i]), 2),
            }
        )
    return candles


def get_coin_spec(symbol: str) -> CoinSpec:
    sym = normalize_symbol(symbol)
    return COIN_MAP.get(sym, TOP_24_COINS[0])


def list_all_coins() -> List[Dict[str, object]]:
    return [
        {
            "symbol": c.symbol,
            "name": c.name,
            "category": c.category,
            "base_price": c.base_price,
            "bitkub_supported": c.bitkub_supported,
        }
        for c in TOP_24_COINS
    ]
