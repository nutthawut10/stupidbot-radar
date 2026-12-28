"""
StupidBot Radar — Exact Quant Technical Indicator Engine.

Implements:
  1. Exponential Moving Averages: EMA 12 (fast), EMA 26 (slow), EMA 50, EMA 200
  2. CDC Action Zone V3 (6 exact zones: GREEN, BLUE, AQUA, YELLOW, ORANGE, RED)
     + Fresh Buy / Fresh Sell flip detection
  3. Wilder's RSI (14) + Oversold/Overbought + Bullish/Bearish RSI Divergence
  4. Volume Spike Ratio (current_volume / SMA20_volume, flagging >= 1.8x)
  5. Composite Radar Score (0–100) + Actionable Thai+EN Signal Verdict
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from data.market_data import TIMEFRAME_MINUTES

CDC_ZONES = ("GREEN", "BLUE", "AQUA", "YELLOW", "ORANGE", "RED")

CDC_ZONE_META: Dict[str, Dict[str, str]] = {
    "GREEN": {
        "label_th": "ขาขึ้น",
        "label_en": "Bullish Uptrend",
        "color": "#047857",
    },
    "BLUE": {
        "label_th": "เตรียมกลับตัวขึ้น",
        "label_en": "Pre-Buy Reversal",
        "color": "#1D4ED8",
    },
    "AQUA": {
        "label_th": "ย่อตัวในขาขึ้น",
        "label_en": "Buy Pullback",
        "color": "#0F766E",
    },
    "YELLOW": {
        "label_th": "เตือนพักตัว",
        "label_en": "Pre-Sell Warning",
        "color": "#B45309",
    },
    "ORANGE": {
        "label_th": "รีบาวด์ในขาลง",
        "label_en": "Bear Pullback",
        "color": "#9A3412",
    },
    "RED": {
        "label_th": "ขาลง",
        "label_en": "Bearish Downtrend",
        "color": "#B91C1C",
    },
}


def compute_ema(values: Sequence[float] | np.ndarray, period: int) -> np.ndarray:
    """Standard recursive Exponential Moving Average with SMA seed."""
    arr = np.asarray(values, dtype=np.float64)
    n = len(arr)
    out = np.zeros(n, dtype=np.float64)
    if n == 0:
        return out
    p = max(1, int(period))
    alpha = 2.0 / (p + 1.0)

    if n < p:
        # Running EMA fallback for very short arrays
        out[0] = arr[0]
        for i in range(1, n):
            out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
        return out

    # Seed with exact SMA of first p values; warm-fill earlier bars smoothly
    out[0] = arr[0]
    for i in range(1, p - 1):
        out[i] = float(np.mean(arr[: i + 1]))
    out[p - 1] = float(np.mean(arr[:p]))
    for i in range(p, n):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def classify_cdc_zone(close: float, fast_ema: float, slow_ema: float) -> str:
    """
    Exact CDC Action Zone V3 6-zone classification:
      Bullish (fast > slow):
        - close >= fast        -> GREEN  (Bullish)
        - slow <= close < fast -> AQUA   (Buy Pullback)
        - close < slow         -> YELLOW (Pre-Sell)
      Bearish (fast <= slow):
        - close > slow         -> BLUE   (Pre-Buy)
        - fast < close <= slow -> ORANGE (Bear Pullback)
        - close <= fast        -> RED    (Bearish)
    """
    if fast_ema > slow_ema:
        if close >= fast_ema:
            return "GREEN"
        if close >= slow_ema:
            return "AQUA"
        return "YELLOW"
    else:
        if close > slow_ema:
            return "BLUE"
        if close > fast_ema:
            return "ORANGE"
        return "RED"


def compute_cdc_action_zone(
    closes: Sequence[float] | np.ndarray,
    fast_period: int = 12,
    slow_period: int = 26,
) -> Dict[str, Any]:
    """
    Compute full CDC Action Zone V3 series:
      - fast (EMA 12), slow (EMA 26)
      - zones: list of exact 6-zone names per bar
      - fresh_buy: bool array (True on first GREEN flip / golden cross entry)
      - fresh_sell: bool array (True on first RED flip / death cross exit)
    """
    arr = np.asarray(closes, dtype=np.float64)
    n = len(arr)
    fast = compute_ema(arr, fast_period)
    slow = compute_ema(arr, slow_period)
    zones: List[str] = [classify_cdc_zone(float(arr[i]), float(fast[i]), float(slow[i])) for i in range(n)]

    fresh_buy = np.zeros(n, dtype=bool)
    fresh_sell = np.zeros(n, dtype=bool)

    for i in range(1, n):
        prev_z = zones[i - 1]
        cur_z = zones[i]
        prev_bull = fast[i - 1] > slow[i - 1]
        cur_bull = fast[i] > slow[i]

        # Fresh Buy: First GREEN bar after non-GREEN OR fresh Bullish fast>slow cross while GREEN
        if cur_z == "GREEN" and (prev_z != "GREEN" or not prev_bull):
            fresh_buy[i] = True
        elif cur_bull and not prev_bull and arr[i] >= fast[i]:
            fresh_buy[i] = True

        # Fresh Sell: First RED bar after non-RED OR fresh Bearish fast<=slow cross while RED
        if cur_z == "RED" and (prev_z != "RED" or prev_bull):
            fresh_sell[i] = True
        elif not cur_bull and prev_bull and arr[i] <= fast[i]:
            fresh_sell[i] = True

    return {
        "fast": fast,
        "slow": slow,
        "zones": zones,
        "fresh_buy": fresh_buy,
        "fresh_sell": fresh_sell,
    }


def compute_wilder_rsi(closes: Sequence[float] | np.ndarray, period: int = 14) -> np.ndarray:
    """
    Exact Wilder's RSI(14) using Wilder smoothing:
      avg_gain[i] = (avg_gain[i-1] * (period - 1) + gain[i]) / period
      avg_loss[i] = (avg_loss[i-1] * (period - 1) + loss[i]) / period
    """
    arr = np.asarray(closes, dtype=np.float64)
    n = len(arr)
    rsi = np.full(n, 50.0, dtype=np.float64)
    p = max(2, int(period))
    if n <= p:
        return rsi

    deltas = np.diff(arr)
    gains = np.where(deltas > 0.0, deltas, 0.0)
    losses = np.where(deltas < 0.0, -deltas, 0.0)

    avg_gain = float(np.mean(gains[:p]))
    avg_loss = float(np.mean(losses[:p]))

    def _calc(g: float, l: float) -> float:
        if l <= 1e-15:
            return 100.0 if g > 1e-15 else 50.0
        rs = g / l
        return 100.0 - (100.0 / (1.0 + rs))

    rsi[p] = _calc(avg_gain, avg_loss)
    for i in range(p + 1, n):
        avg_gain = (avg_gain * (p - 1) + float(gains[i - 1])) / p
        avg_loss = (avg_loss * (p - 1) + float(losses[i - 1])) / p
        rsi[i] = _calc(avg_gain, avg_loss)

    return np.clip(rsi, 0.0, 100.0)


def detect_rsi_divergence(
    closes: Sequence[float] | np.ndarray,
    rsi: Sequence[float] | np.ndarray,
    lookback: int = 42,
    pivot_order: int = 2,
) -> Dict[str, Any]:
    """
    Detect Bullish or Bearish RSI Divergence within the recent `lookback` window.
      - BULLISH: Price makes a Lower Low while RSI makes a Higher Low (and prior low RSI < 46).
      - BEARISH: Price makes a Higher High while RSI makes a Lower High (and prior high RSI > 54).
    """
    c = np.asarray(closes, dtype=np.float64)
    r = np.asarray(rsi, dtype=np.float64)
    n = len(c)
    if n < max(20, pivot_order * 2 + 5) or len(r) != n:
        return {"type": "NONE", "label_th": "ไม่มี Divergence", "detail": ""}

    start = max(pivot_order, n - lookback)
    end = n - pivot_order

    swing_lows: List[int] = []
    swing_highs: List[int] = []

    for i in range(start, end):
        window_slice = c[i - pivot_order : i + pivot_order + 1]
        if c[i] <= float(np.min(window_slice)):
            swing_lows.append(i)
        if c[i] >= float(np.max(window_slice)):
            swing_highs.append(i)

    # Check Bullish Divergence on two most recent distinct swing lows
    if len(swing_lows) >= 2:
        i2 = swing_lows[-1]
        # Find earlier swing low at least 4 bars before i2
        candidates = [idx for idx in swing_lows[:-1] if i2 - idx >= 4]
        if candidates:
            i1 = candidates[-1]
            price_ll = c[i2] < c[i1] * 0.998
            rsi_hl = r[i2] > r[i1] + 2.0
            if price_ll and rsi_hl and min(r[i1], r[i2]) < 48.0 and (n - 1 - i2) <= 14:
                return {
                    "type": "BULLISH",
                    "label_th": "Bullish Divergence (สัญญาณกลับตัวขึ้น)",
                    "detail": f"ราคาทำจุดต่ำใหม่ แต่ RSI ยกฐาน ({r[i1]:.1f} → {r[i2]:.1f})",
                    "idx1": int(i1),
                    "idx2": int(i2),
                }

    # Check Bearish Divergence on two most recent distinct swing highs
    if len(swing_highs) >= 2:
        i2 = swing_highs[-1]
        candidates = [idx for idx in swing_highs[:-1] if i2 - idx >= 4]
        if candidates:
            i1 = candidates[-1]
            price_hh = c[i2] > c[i1] * 1.002
            rsi_lh = r[i2] < r[i1] - 2.0
            if price_hh and rsi_lh and max(r[i1], r[i2]) > 52.0 and (n - 1 - i2) <= 14:
                return {
                    "type": "BEARISH",
                    "label_th": "Bearish Divergence (เตือนแรงซื้อแผ่ว)",
                    "detail": f"ราคาทำจุดสูงใหม่ แต่ RSI กดต่ำลง ({r[i1]:.1f} → {r[i2]:.1f})",
                    "idx1": int(i1),
                    "idx2": int(i2),
                }

    return {"type": "NONE", "label_th": "ไม่มี Divergence", "detail": ""}


def compute_volume_spike_ratio(
    volumes: Sequence[float] | np.ndarray,
    sma_period: int = 20,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Compute SMA20 volume and Volume Spike Ratio (`current_volume / SMA20_volume`).
    Handles edge cases gracefully: zero volume, NaN, or short arrays never raise
    ZeroDivisionError or produce NaN/Inf.
    """
    v = np.asarray(volumes, dtype=np.float64)
    v = np.where(np.isfinite(v) & (v >= 0.0), v, 0.0)
    n = len(v)
    sma = np.zeros(n, dtype=np.float64)
    ratio = np.ones(n, dtype=np.float64)
    if n == 0:
        return sma, ratio

    p = max(1, int(sma_period))
    for i in range(n):
        if i == 0:
            avg = v[0]
        else:
            win_start = max(0, i - p)
            # Compare current bar against trailing SMA of prior bars (up to p bars)
            avg = float(np.mean(v[win_start:i]))
        sma[i] = avg
        if avg <= 1e-12:
            ratio[i] = 1.0 if v[i] <= 1e-12 else 2.5
        else:
            ratio[i] = float(np.clip(v[i] / avg, 0.0, 25.0))

    return sma, ratio


def compute_composite_radar_score(
    cdc_zone: str,
    fresh_buy: bool,
    fresh_sell: bool,
    close: float,
    ema50: float,
    ema200: float,
    rsi: float,
    rsi_divergence: str,
    volume_ratio: float,
    bar_is_green: bool,
    rsi_oversold: float = 30.0,
    rsi_overbought: float = 70.0,
    volume_spike_threshold: float = 1.8,
) -> Tuple[float, str, str, List[str]]:
    """
    Compute Composite Radar Score (0–100) + Actionable Thai+EN Signal Verdict
    + list of active trigger rule tags.
    """
    score = 50.0
    triggers: List[str] = []

    # 1. CDC Action Zone V3 contribution
    zone_weights = {
        "GREEN": 18.0,
        "BLUE": 10.0,
        "AQUA": 8.0,
        "YELLOW": -10.0,
        "ORANGE": -8.0,
        "RED": -18.0,
    }
    score += zone_weights.get(cdc_zone, 0.0)
    if fresh_buy:
        score += 9.0
        triggers.append("CDC Green Flip")
    elif cdc_zone == "GREEN":
        triggers.append("CDC Green Trend")
    if fresh_sell:
        score -= 9.0
        triggers.append("CDC Red Flip")

    # 2. Macro Trend Filter (EMA 50 & EMA 200)
    if close > ema200:
        score += 8.0
        if ema50 > ema200:
            score += 4.0
            triggers.append("Above EMA 200")
    else:
        score -= 8.0
        if ema50 < ema200:
            score -= 4.0

    # 3. Wilder's RSI(14) + Divergence
    if rsi <= rsi_oversold:
        score += 11.0
        triggers.append("RSI Oversold")
    elif 50.0 <= rsi <= 68.0 and cdc_zone in ("GREEN", "BLUE", "AQUA"):
        score += 6.0
    elif rsi >= rsi_overbought:
        score -= 11.0
        triggers.append("RSI Overbought")

    if rsi_divergence == "BULLISH":
        score += 10.0
        triggers.append("Bullish RSI Div")
    elif rsi_divergence == "BEARISH":
        score -= 10.0
        triggers.append("Bearish RSI Div")

    # 4. Volume Spike Confirmation (>= 1.8x SMA20)
    is_vol_spike = volume_ratio >= volume_spike_threshold
    if is_vol_spike:
        triggers.append(f"Volume {volume_ratio:.1f}x")
        if cdc_zone in ("GREEN", "BLUE", "AQUA") or bar_is_green:
            score += 9.0
        else:
            score -= 9.0

    # Multi-confluence bonus
    bull_confluence = (
        cdc_zone in ("GREEN", "BLUE")
        and close > ema200
        and is_vol_spike
        and rsi < rsi_overbought
    )
    if bull_confluence:
        score += 5.0
        triggers.append("Full Confluence")

    score = round(float(np.clip(score, 0.0, 100.0)), 1)

    if score >= 75.0:
        verdict = "STRONG BUY"
        verdict_th = "ซื้อแรง — สัญญาณครบ"
    elif score >= 60.0:
        verdict = "BUY WATCH"
        verdict_th = "น่าจับตาซื้อ"
    elif score <= 25.0:
        verdict = "STRONG SELL"
        verdict_th = "ขายแรง — ระวังลงต่อ"
    elif score <= 40.0:
        verdict = "SELL WATCH"
        verdict_th = "เฝ้าระวังขาย"
    else:
        verdict = "NEUTRAL"
        verdict_th = "รอดูทิศทาง"

    return score, verdict, verdict_th, triggers


def analyze_ohlcv(
    candles: List[Dict[str, Any]],
    rsi_oversold: float = 30.0,
    rsi_overbought: float = 70.0,
    volume_spike_threshold: float = 1.8,
    timeframe: str = "1h",
) -> Dict[str, Any]:
    """
    Run full indicator stack on an OHLCV candle series and return both:
      - `latest`: summary snapshot for the scanner table & alerts
      - `series`: full aligned arrays for ECharts price/CDC/EMA/RSI/Volume charts
    """
    if not candles:
        raise ValueError("OHLCV candle list must not be empty")

    closes = np.array([float(c["close"]) for c in candles], dtype=np.float64)
    opens = np.array([float(c["open"]) for c in candles], dtype=np.float64)
    highs = np.array([float(c["high"]) for c in candles], dtype=np.float64)
    lows = np.array([float(c["low"]) for c in candles], dtype=np.float64)
    volumes = np.array([float(c["volume"]) for c in candles], dtype=np.float64)

    # Guard against NaN/Inf/non-positive glitches from external exchange feeds
    valid_close = closes[np.isfinite(closes) & (closes > 0.0)]
    fallback_close = float(valid_close[-1]) if len(valid_close) else 1.0
    closes = np.where(np.isfinite(closes) & (closes > 0.0), closes, fallback_close)
    opens = np.where(np.isfinite(opens) & (opens > 0.0), opens, closes)
    highs = np.where(np.isfinite(highs) & (highs > 0.0), highs, np.maximum(opens, closes))
    lows = np.where(np.isfinite(lows) & (lows > 0.0), lows, np.minimum(opens, closes))
    volumes = np.where(np.isfinite(volumes) & (volumes >= 0.0), volumes, 0.0)

    cdc = compute_cdc_action_zone(closes, fast_period=12, slow_period=26)
    ema50 = compute_ema(closes, 50)
    ema200 = compute_ema(closes, 200)
    rsi = compute_wilder_rsi(closes, 14)
    divergence = detect_rsi_divergence(closes, rsi)
    vol_sma20, vol_ratio = compute_volume_spike_ratio(volumes, 20)

    idx = len(candles) - 1
    prev_idx = max(0, idx - 1)
    # Exact 24-hour lookback bars for the active timeframe (96 for 15m, 24 for 1h, 6 for 4h, 1 for 1d)
    step_min = TIMEFRAME_MINUTES.get(timeframe, 60)
    bars_24h = max(1, round(1440 / step_min))
    change_ref_idx = max(0, idx - bars_24h)
    ref_close = closes[change_ref_idx] if closes[change_ref_idx] > 0 else closes[prev_idx]
    change_pct = ((closes[idx] - ref_close) / ref_close * 100.0) if ref_close > 0 else 0.0

    cur_zone = cdc["zones"][idx]
    cur_fresh_buy = bool(cdc["fresh_buy"][idx])
    cur_fresh_sell = bool(cdc["fresh_sell"][idx])
    cur_rsi = round(float(rsi[idx]), 1)
    cur_vol_ratio = round(float(vol_ratio[idx]), 2)
    above_ema200 = bool(closes[idx] > ema200[idx])
    golden_macro = bool(ema50[idx] > ema200[idx])
    bar_is_green = bool(closes[idx] >= opens[idx])

    score, verdict, verdict_th, triggers = compute_composite_radar_score(
        cdc_zone=cur_zone,
        fresh_buy=cur_fresh_buy,
        fresh_sell=cur_fresh_sell,
        close=float(closes[idx]),
        ema50=float(ema50[idx]),
        ema200=float(ema200[idx]),
        rsi=cur_rsi,
        rsi_divergence=divergence["type"],
        volume_ratio=cur_vol_ratio,
        bar_is_green=bar_is_green,
        rsi_oversold=rsi_oversold,
        rsi_overbought=rsi_overbought,
        volume_spike_threshold=volume_spike_threshold,
    )

    latest = {
        "price": float(closes[idx]),
        "change_24h_pct": round(float(change_pct), 2),
        "ema12": float(cdc["fast"][idx]),
        "ema26": float(cdc["slow"][idx]),
        "ema50": float(ema50[idx]),
        "ema200": float(ema200[idx]),
        "above_ema200": above_ema200,
        "golden_macro": golden_macro,
        "cdc_zone": cur_zone,
        "cdc_zone_th": CDC_ZONE_META[cur_zone]["label_th"],
        "cdc_zone_color": CDC_ZONE_META[cur_zone]["color"],
        "fresh_buy": cur_fresh_buy,
        "fresh_sell": cur_fresh_sell,
        "rsi": cur_rsi,
        "rsi_status": (
            "OVERSOLD"
            if cur_rsi <= rsi_oversold
            else ("OVERBOUGHT" if cur_rsi >= rsi_overbought else "NEUTRAL")
        ),
        "rsi_divergence": divergence["type"],
        "rsi_divergence_th": divergence["label_th"],
        "rsi_divergence_detail": divergence["detail"],
        "volume": float(volumes[idx]),
        "volume_sma20": round(float(vol_sma20[idx]), 2),
        "volume_ratio": cur_vol_ratio,
        "volume_spike": bool(cur_vol_ratio >= volume_spike_threshold),
        "radar_score": score,
        "verdict": verdict,
        "verdict_th": verdict_th,
        "triggers": triggers,
        "last_bar_time": str(candles[idx].get("time_iso", "")),
    }

    price_ref = float(closes[idx])
    p_dec = 8 if price_ref < 0.001 else (4 if price_ref < 10 else 2)

    series = {
        "timestamps": [str(c.get("time_iso", "")) for c in candles],
        "open": [round(float(x), p_dec) for x in opens],
        "high": [round(float(x), p_dec) for x in highs],
        "low": [round(float(x), p_dec) for x in lows],
        "close": [round(float(x), p_dec) for x in closes],
        "volume": [round(float(x), 2) for x in volumes],
        "ema12": [round(float(x), p_dec) for x in cdc["fast"]],
        "ema26": [round(float(x), p_dec) for x in cdc["slow"]],
        "ema50": [round(float(x), p_dec) for x in ema50],
        "ema200": [round(float(x), p_dec) for x in ema200],
        "cdc_zones": cdc["zones"],
        "fresh_buy": [bool(x) for x in cdc["fresh_buy"]],
        "fresh_sell": [bool(x) for x in cdc["fresh_sell"]],
        "rsi": [round(float(x), 2) for x in rsi],
        "volume_ratio": [round(float(x), 2) for x in vol_ratio],
    }

    return {"latest": latest, "series": series}
