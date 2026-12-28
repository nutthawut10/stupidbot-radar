"""
StupidBot Radar — Pydantic v2 Request / Response Schemas.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BacktestRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    symbol: str = Field(default="BTC", min_length=2, max_length=20)
    use_ema200_filter: bool = True
    use_volume_filter: bool = True
    use_rsi_filter: bool = True
    volume_spike_threshold: float = Field(default=1.8, ge=1.0, le=5.0, allow_inf_nan=False)
    rsi_oversold: float = Field(default=30.0, ge=10.0, le=45.0, allow_inf_nan=False)
    rsi_overbought: float = Field(default=70.0, ge=55.0, le=90.0, allow_inf_nan=False)

    @model_validator(mode="after")
    def _check_rsi_bounds(self) -> "BacktestRequest":
        if self.rsi_oversold >= self.rsi_overbought:
            raise ValueError("rsi_oversold must be strictly less than rsi_overbought")
        return self


class SettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    timeframe: Optional[str] = None
    exchange: Optional[str] = None
    scan_interval_sec: Optional[int] = Field(default=None, ge=10, le=3600)
    rsi_oversold: Optional[float] = Field(default=None, ge=10.0, le=45.0, allow_inf_nan=False)
    rsi_overbought: Optional[float] = Field(default=None, ge=55.0, le=90.0, allow_inf_nan=False)
    volume_spike_threshold: Optional[float] = Field(default=None, ge=1.1, le=5.0, allow_inf_nan=False)
    min_alert_score: Optional[float] = Field(default=None, ge=50.0, le=95.0, allow_inf_nan=False)
    cooldown_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    require_ema200_filter: Optional[bool] = None
    alert_on_strong_buy: Optional[bool] = None
    alert_on_strong_sell: Optional[bool] = None
    alert_on_fresh_cdc_flip: Optional[bool] = None
    alert_on_volume_spike: Optional[bool] = None
    dry_run_alerts: Optional[bool] = None
    telegram_enabled: Optional[bool] = None
    telegram_bot_token: Optional[str] = Field(default=None, max_length=256)
    telegram_chat_id: Optional[str] = Field(default=None, max_length=128)
    discord_enabled: Optional[bool] = None
    discord_webhook_url: Optional[str] = Field(default=None, max_length=512)
    webhook_enabled: Optional[bool] = None
    generic_webhook_url: Optional[str] = Field(default=None, max_length=512)

    @model_validator(mode="after")
    def _check_rsi_bounds(self) -> "SettingsUpdateRequest":
        if (
            self.rsi_oversold is not None
            and self.rsi_overbought is not None
            and self.rsi_oversold >= self.rsi_overbought
        ):
            raise ValueError("rsi_oversold must be strictly less than rsi_overbought")
        return self


class WatchlistUpdateRequest(BaseModel):
    enabled_symbols: List[str] = Field(min_length=1, max_length=60)


class NotifyTestRequest(BaseModel):
    symbol: str = Field(default="BTC", min_length=2, max_length=20)
    timeframe: Optional[str] = None
    dry_run: Optional[bool] = None


class ScannerTickRequest(BaseModel):
    timeframe: Optional[str] = None
    dispatch_alerts: bool = True
    offline: bool = False
