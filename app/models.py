"""
StupidBot Radar — Pydantic v2 Request / Response Schemas.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class BacktestRequest(BaseModel):
    symbol: str = Field(default="BTC", min_length=2, max_length=16)
    use_ema200_filter: bool = True
    use_volume_filter: bool = True
    use_rsi_filter: bool = True
    volume_spike_threshold: float = Field(default=1.8, ge=1.0, le=5.0)
    rsi_oversold: float = Field(default=30.0, ge=10.0, le=45.0)
    rsi_overbought: float = Field(default=70.0, ge=55.0, le=90.0)


class SettingsUpdateRequest(BaseModel):
    timeframe: Optional[str] = None
    exchange: Optional[str] = None
    scan_interval_sec: Optional[int] = Field(default=None, ge=10, le=3600)
    rsi_oversold: Optional[float] = Field(default=None, ge=10.0, le=45.0)
    rsi_overbought: Optional[float] = Field(default=None, ge=55.0, le=90.0)
    volume_spike_threshold: Optional[float] = Field(default=None, ge=1.1, le=5.0)
    min_alert_score: Optional[float] = Field(default=None, ge=50.0, le=95.0)
    cooldown_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    require_ema200_filter: Optional[bool] = None
    alert_on_strong_buy: Optional[bool] = None
    alert_on_strong_sell: Optional[bool] = None
    alert_on_fresh_cdc_flip: Optional[bool] = None
    alert_on_volume_spike: Optional[bool] = None
    dry_run_alerts: Optional[bool] = None
    telegram_enabled: Optional[bool] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    discord_enabled: Optional[bool] = None
    discord_webhook_url: Optional[str] = None
    webhook_enabled: Optional[bool] = None
    generic_webhook_url: Optional[str] = None


class WatchlistUpdateRequest(BaseModel):
    enabled_symbols: List[str] = Field(min_length=1, max_length=60)


class NotifyTestRequest(BaseModel):
    symbol: str = Field(default="BTC", min_length=2, max_length=16)
    timeframe: Optional[str] = None
    dry_run: Optional[bool] = None


class ScannerTickRequest(BaseModel):
    timeframe: Optional[str] = None
    dispatch_alerts: bool = True
    offline: bool = False
