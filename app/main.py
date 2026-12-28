"""
StupidBot Radar (v1.1.0) — FastAPI Backend & Live WebSocket Scanner Hub.

Exposes:
  - Clean & Bright 5-Tab Dashboard (`/`, `/static/*`, `/brand/*`)
  - Full REST API (`/api/health`, `/api/scan`, `/api/coin/{symbol}`,
    `/api/backtest`, `/api/analytics`, `/api/alerts`, `/api/alerts/export.csv`,
    `/api/watchlist`, `/api/settings`, `/api/notify/test`,
    `/api/scanner/start|stop|tick|status`)
  - Live WebSocket `/ws/radar` for real-time pulsing scans & alert pushes
"""

from __future__ import annotations

import asyncio
import contextlib
import math
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.database import (
    BRAND_DIR,
    DEFAULT_DB_PATH,
    ENV_FILE_PATH,
    STATIC_DIR,
    RadarDatabase,
)
from app.models import (
    BacktestRequest,
    NotifyTestRequest,
    ScannerTickRequest,
    SettingsUpdateRequest,
    WatchlistUpdateRequest,
)
from data.market_data import (
    ALL_SYMBOLS,
    COIN_MAP,
    SUPPORTED_TIMEFRAMES,
    THAILAND_TZ,
    list_all_coins,
    normalize_symbol,
)
from engine.backtester import run_180d_backtest
from engine.notifier import AlertNotifier, validate_telegram_bot_token, validate_webhook_url
from engine.scanner import RadarScanner
from exchanges.market_feed import MarketFeed

APP_VERSION = "1.1.0"

# Load optional local .env alongside executable / repo root without overwriting OS env
if ENV_FILE_PATH.exists():
    load_dotenv(ENV_FILE_PATH, override=False)

try:
    import certifi

    _ca_bundle = certifi.where()
    if _ca_bundle and os.path.exists(_ca_bundle):
        os.environ.setdefault("SSL_CERT_FILE", _ca_bundle)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", _ca_bundle)
except Exception:
    pass


def _json_safe_error_value(obj: Any) -> Any:
    """Recursively sanitize NaN/Infinity and non-JSON-safe objects for clean HTTP 422 responses."""
    if isinstance(obj, float):
        return str(obj) if not math.isfinite(obj) else obj
    if isinstance(obj, dict):
        return {str(k): _json_safe_error_value(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe_error_value(v) for v in obj]
    if isinstance(obj, (str, int, bool)) or obj is None:
        return obj
    return str(obj)


class RadarWebSocketHub:
    """Tracks connected WebSocket clients and broadcasts JSON scan/alert events."""

    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        for ws in list(self._clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._clients.discard(ws)


class RadarServiceState:
    """Holds live scanner loop state, latest scan snapshot, DB, and notifier."""

    def __init__(self, db_path: Optional[Path | str] = None, prefer_offline: bool = False) -> None:
        self.db = RadarDatabase(db_path=db_path)
        self.feed = MarketFeed(prefer_offline=prefer_offline)
        self.scanner = RadarScanner(feed=self.feed)
        self.notifier = AlertNotifier(db=self.db)
        self.ws_hub = RadarWebSocketHub()

        self.auto_running: bool = False
        self.scan_count: int = 0
        self.last_scan: Optional[Dict[str, Any]] = None
        self.last_tick_at: Optional[str] = None
        self._bg_task: Optional[asyncio.Task[Any]] = None
        self._tick_lock = asyncio.Lock()

    async def run_tick(
        self,
        timeframe: Optional[str] = None,
        dispatch_alerts: bool = False,
        force_offline: bool = False,
    ) -> Dict[str, Any]:
        async with self._tick_lock:
            cfg = self.db.get_settings()
            tf = timeframe if timeframe in SUPPORTED_TIMEFRAMES else str(cfg.get("timeframe", "1h"))
            symbols = self.db.get_enabled_symbols()

            scan_res = await self.scanner.scan_market(
                symbols=symbols,
                timeframe=tf,
                exchange=str(cfg.get("exchange", "auto")),
                rsi_oversold=float(cfg.get("rsi_oversold", 30.0)),
                rsi_overbought=float(cfg.get("rsi_overbought", 70.0)),
                volume_spike_threshold=float(cfg.get("volume_spike_threshold", 1.8)),
                force_offline=force_offline,
            )
            self.scan_count += 1
            self.last_scan = scan_res
            self.last_tick_at = datetime.now(THAILAND_TZ).strftime("%Y-%m-%d %H:%M:%S ICT")

            triggered_alerts: List[Dict[str, Any]] = []
            if dispatch_alerts:
                triggered_alerts = await self.notifier.evaluate_scan_alerts(scan_res, settings=cfg)

            payload = {
                "event": "scan_update",
                "auto_running": self.auto_running,
                "scan_count": self.scan_count,
                "triggered_alerts": triggered_alerts,
                "scan": scan_res,
            }
            await self.ws_hub.broadcast(payload)
            return payload

    async def start_auto_scanner(self) -> Dict[str, Any]:
        if not self.auto_running or self._bg_task is None or self._bg_task.done():
            self.auto_running = True
            self._bg_task = asyncio.create_task(self._scanner_loop())
        await self.ws_hub.broadcast({"event": "scanner_status", "auto_running": True})
        return self.get_status()

    async def stop_auto_scanner(self) -> Dict[str, Any]:
        self.auto_running = False
        if self._bg_task is not None and not self._bg_task.done():
            self._bg_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._bg_task
        self._bg_task = None
        await self.ws_hub.broadcast({"event": "scanner_status", "auto_running": False})
        return self.get_status()

    async def _scanner_loop(self) -> None:
        while self.auto_running:
            try:
                await self.run_tick(dispatch_alerts=True)
            except Exception:
                pass
            cfg = self.db.get_settings()
            interval = max(10, int(cfg.get("scan_interval_sec", 60)))
            try:
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break

    def get_status(self) -> Dict[str, Any]:
        cfg = self.db.get_settings()
        return {
            "auto_running": self.auto_running,
            "scan_count": self.scan_count,
            "last_tick_at": self.last_tick_at,
            "ws_clients": self.ws_hub.client_count,
            "timeframe": cfg.get("timeframe", "1h"),
            "scan_interval_sec": cfg.get("scan_interval_sec", 60),
            "enabled_coins": len(self.db.get_enabled_symbols()),
        }


SUPPORTED_EXCHANGES = ("auto", "binance", "bitkub", "offline")
SECRET_MASK_MARKER = "••••"


def _validate_timeframe(timeframe: Optional[str], default_tf: str) -> str:
    if timeframe is None:
        return default_tf
    if timeframe not in SUPPORTED_TIMEFRAMES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported timeframe: {timeframe}. Supported: {', '.join(SUPPORTED_TIMEFRAMES)}",
        )
    return timeframe


def _validate_exchange(exchange: Optional[str], default_ex: str) -> str:
    ex = exchange if exchange is not None else default_ex
    if ex not in SUPPORTED_EXCHANGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported exchange: {ex}. Supported: {', '.join(SUPPORTED_EXCHANGES)}",
        )
    return ex


def _validate_symbol(symbol: str) -> str:
    norm = normalize_symbol(symbol)
    if norm not in COIN_MAP:
        raise HTTPException(status_code=404, detail=f"Unknown symbol: {symbol}")
    return norm


def _mask_secret_token(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return SECRET_MASK_MARKER
    return f"{s[:4]}{SECRET_MASK_MARKER}{s[-4:]}"


def _mask_webhook_url(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    parsed = urlsplit(s)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2:
            masked_tail = f"{SECRET_MASK_MARKER}{parts[-1][-4:]}" if len(parts[-1]) > 4 else SECRET_MASK_MARKER
            prefix_path = "/".join(parts[:-1])
            return f"{parsed.scheme}://{parsed.netloc}/{prefix_path}/{masked_tail}"
        return f"{parsed.scheme}://{parsed.netloc}/{SECRET_MASK_MARKER}"
    return _mask_secret_token(s)


def _sanitize_settings_for_api(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Never expose raw Telegram bot tokens or webhook secret URLs in HTTP API responses."""
    out = dict(cfg)
    raw_tg = str(cfg.get("telegram_bot_token") or "").strip()
    raw_dc = str(cfg.get("discord_webhook_url") or "").strip()
    raw_wh = str(cfg.get("generic_webhook_url") or "").strip()

    out["telegram_bot_token"] = _mask_secret_token(raw_tg)
    out["discord_webhook_url"] = _mask_webhook_url(raw_dc)
    out["generic_webhook_url"] = _mask_webhook_url(raw_wh)
    out["has_telegram_bot_token"] = bool(raw_tg)
    out["has_discord_webhook_url"] = bool(raw_dc)
    out["has_generic_webhook_url"] = bool(raw_wh)
    return out


def create_app(
    db_path: Optional[Path | str] = None,
    prefer_offline: Optional[bool] = None,
) -> FastAPI:
    """Create a configured FastAPI application instance."""
    offline_flag = (
        os.environ.get("STUPIDBOT_RADAR_OFFLINE", "").lower() in ("1", "true", "yes")
        if prefer_offline is None
        else bool(prefer_offline)
    )
    state = RadarServiceState(db_path=db_path or DEFAULT_DB_PATH, prefer_offline=offline_flag)

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        await state.stop_auto_scanner()

    application = FastAPI(
        title="StupidBot Radar API",
        version=APP_VERSION,
        description="Open-Source Multi-Coin Crypto Technical Scanner & Alert Studio",
        lifespan=lifespan,
    )
    application.state.radar = state

    application.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = _json_safe_error_value(exc.errors())
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    if BRAND_DIR.exists():
        application.mount("/brand", StaticFiles(directory=str(BRAND_DIR)), name="brand")

    # ---- Frontend Entry ----
    @application.get("/", include_in_schema=False)
    async def serve_dashboard() -> FileResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="Dashboard index.html not found")
        return FileResponse(
            str(index_path),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    # ---- Health ----
    @application.get("/api/health")
    async def api_health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "app": "StupidBot Radar",
            "version": APP_VERSION,
            "time_ict": datetime.now(THAILAND_TZ).strftime("%Y-%m-%d %H:%M:%S ICT"),
            "db_path": str(state.db.db_path),
            "scanner": state.get_status(),
        }

    # ---- Multi-Coin Radar Scan ----
    @application.get("/api/scan")
    async def api_scan(
        timeframe: Optional[str] = Query(default=None),
        exchange: Optional[str] = Query(default=None),
        offline: bool = Query(default=False),
    ) -> Dict[str, Any]:
        cfg = state.db.get_settings()
        tf = _validate_timeframe(timeframe, str(cfg.get("timeframe", "1h")))
        ex = _validate_exchange(exchange, str(cfg.get("exchange", "auto")))
        symbols = state.db.get_enabled_symbols()

        res = await state.scanner.scan_market(
            symbols=symbols,
            timeframe=tf,
            exchange=ex,
            rsi_oversold=float(cfg.get("rsi_oversold", 30.0)),
            rsi_overbought=float(cfg.get("rsi_overbought", 70.0)),
            volume_spike_threshold=float(cfg.get("volume_spike_threshold", 1.8)),
            force_offline=offline,
        )
        state.last_scan = res
        state.scan_count += 1
        state.last_tick_at = res["scanned_at"]
        return res

    # ---- Single-Coin Deep Inspector ----
    @application.get("/api/coin/{symbol:path}")
    async def api_coin_detail(
        symbol: str,
        timeframe: Optional[str] = Query(default=None),
        exchange: Optional[str] = Query(default=None),
        offline: bool = Query(default=False),
        bars: int = Query(default=160, ge=60, le=260),
    ) -> Dict[str, Any]:
        norm_sym = _validate_symbol(symbol)
        cfg = state.db.get_settings()
        tf = _validate_timeframe(timeframe, str(cfg.get("timeframe", "1h")))
        ex = _validate_exchange(exchange, str(cfg.get("exchange", "auto")))
        return await state.scanner.inspect_coin(
            symbol=norm_sym,
            timeframe=tf,
            exchange=ex,
            rsi_oversold=float(cfg.get("rsi_oversold", 30.0)),
            rsi_overbought=float(cfg.get("rsi_overbought", 70.0)),
            volume_spike_threshold=float(cfg.get("volume_spike_threshold", 1.8)),
            force_offline=offline,
            bars_to_show=bars,
        )

    # ---- 180-Day 4-Strategy Backtester ----
    @application.get("/api/backtest")
    async def api_backtest_get(
        symbol: str = Query(default="BTC"),
        use_ema200_filter: bool = Query(default=True),
        use_volume_filter: bool = Query(default=True),
        use_rsi_filter: bool = Query(default=True),
        volume_spike_threshold: float = Query(default=1.8, ge=1.0, le=5.0, allow_inf_nan=False),
        rsi_oversold: float = Query(default=30.0, ge=10.0, le=45.0, allow_inf_nan=False),
        rsi_overbought: float = Query(default=70.0, ge=55.0, le=90.0, allow_inf_nan=False),
    ) -> Dict[str, Any]:
        norm_sym = _validate_symbol(symbol)
        if not (
            math.isfinite(volume_spike_threshold)
            and math.isfinite(rsi_oversold)
            and math.isfinite(rsi_overbought)
        ):
            raise HTTPException(status_code=422, detail="Numeric parameters must be finite numbers")
        if rsi_oversold >= rsi_overbought:
            raise HTTPException(status_code=400, detail="rsi_oversold must be less than rsi_overbought")
        return await asyncio.to_thread(
            run_180d_backtest,
            symbol=norm_sym,
            use_ema200_filter=use_ema200_filter,
            use_volume_filter=use_volume_filter,
            use_rsi_filter=use_rsi_filter,
            volume_spike_threshold=volume_spike_threshold,
            rsi_oversold=rsi_oversold,
            rsi_overbought=rsi_overbought,
        )

    @application.post("/api/backtest")
    async def api_backtest_post(req: BacktestRequest) -> Dict[str, Any]:
        norm_sym = _validate_symbol(req.symbol)
        return await asyncio.to_thread(
            run_180d_backtest,
            symbol=norm_sym,
            use_ema200_filter=req.use_ema200_filter,
            use_volume_filter=req.use_volume_filter,
            use_rsi_filter=req.use_rsi_filter,
            volume_spike_threshold=req.volume_spike_threshold,
            rsi_oversold=req.rsi_oversold,
            rsi_overbought=req.rsi_overbought,
        )

    # ---- Analytics (5-Chart Bundle + Top-6 Basket Summary) ----
    @application.get("/api/analytics")
    async def api_analytics(symbol: str = Query(default="BTC")) -> Dict[str, Any]:
        norm_sym = _validate_symbol(symbol)
        basket_syms = ["BTC", "ETH", "SOL", "BNB", "LINK", "AVAX"]
        bt, *basket_results = await asyncio.gather(
            asyncio.to_thread(run_180d_backtest, symbol=norm_sym),
            *[asyncio.to_thread(run_180d_backtest, symbol=s) for s in basket_syms],
        )
        basket_rows = []
        for s, b in zip(basket_syms, basket_results):
            w = b["winner"]
            basket_rows.append(
                {
                    "symbol": s,
                    "radar_pro_return_pct": w["net_return_pct"],
                    "profit_factor": w["profit_factor"],
                    "sharpe_ratio": w["sharpe_ratio"],
                    "false_avoided_pct": w["false_avoided_pct"],
                    "win_rate_pct": w["win_rate_pct"],
                }
            )
        return {
            "primary_symbol": bt["symbol"],
            "period_days": bt["period_days"],
            "bars_analyzed": bt["bars_analyzed"],
            "winner": bt["winner"],
            "strategies": bt["strategies"],
            "charts": bt["charts"],
            "basket_benchmark": basket_rows,
        }

    # ---- Alerts & CSV Export ----
    @application.get("/api/alerts")
    async def api_alerts(
        limit: int = Query(default=100, ge=1, le=500),
        symbol: Optional[str] = Query(default=None),
        signal_type: Optional[str] = Query(default=None),
        search: Optional[str] = Query(default=None),
    ) -> Dict[str, Any]:
        rows = state.db.list_alerts(
            limit=limit,
            symbol=symbol,
            signal_type=signal_type,
            search=search,
        )
        return {"count": len(rows), "alerts": rows}

    @application.get("/api/alerts/export.csv")
    async def api_alerts_csv() -> Response:
        csv_body = await asyncio.to_thread(state.db.export_alerts_csv)
        csv_text = "\ufeff" + csv_body
        return Response(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="stupidbot_radar_alerts.csv"'
            },
        )

    # ---- Watchlist ----
    @application.get("/api/watchlist")
    async def api_watchlist_get() -> Dict[str, Any]:
        wl = state.db.get_watchlist()
        meta_map = {c["symbol"]: c for c in list_all_coins()}
        enriched = []
        for item in wl:
            meta = meta_map.get(
                item["symbol"],
                {"symbol": item["symbol"], "name": item["symbol"], "category": "Custom", "bitkub_supported": False},
            )
            enriched.append({**meta, "enabled": item["enabled"]})
        return {
            "total": len(enriched),
            "enabled_count": sum(1 for x in enriched if x["enabled"]),
            "coins": enriched,
        }

    @application.put("/api/watchlist")
    async def api_watchlist_put(req: WatchlistUpdateRequest) -> Dict[str, Any]:
        normalized: List[str] = []
        invalid: List[str] = []
        seen: Set[str] = set()
        for raw in req.enabled_symbols:
            norm = normalize_symbol(raw)
            if not norm:
                continue
            if norm not in COIN_MAP:
                invalid.append(raw)
                continue
            if norm not in seen:
                seen.add(norm)
                normalized.append(norm)
        if invalid:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported watchlist symbol(s): {', '.join(invalid[:5])}",
            )
        if not normalized:
            raise HTTPException(
                status_code=400,
                detail="Watchlist must include at least one valid supported symbol",
            )
        state.db.update_watchlist(normalized)
        return await api_watchlist_get()

    # ---- Settings ----
    @application.get("/api/settings")
    async def api_settings_get() -> Dict[str, Any]:
        return _sanitize_settings_for_api(state.db.get_settings())

    @application.put("/api/settings")
    async def api_settings_put(req: SettingsUpdateRequest) -> Dict[str, Any]:
        updates = req.model_dump(exclude_none=True)
        if "timeframe" in updates:
            _validate_timeframe(updates["timeframe"], "1h")
        if "exchange" in updates:
            _validate_exchange(updates["exchange"], "auto")

        current_cfg = state.db.get_settings()
        eff_oversold = float(updates.get("rsi_oversold", current_cfg.get("rsi_oversold", 30.0)))
        eff_overbought = float(updates.get("rsi_overbought", current_cfg.get("rsi_overbought", 70.0)))
        if eff_oversold >= eff_overbought:
            raise HTTPException(status_code=400, detail="rsi_oversold must be strictly less than rsi_overbought")

        # Preserve existing secrets if frontend sends back the masked sentinel value
        for secret_key in ("telegram_bot_token", "discord_webhook_url", "generic_webhook_url"):
            if secret_key in updates:
                val = str(updates[secret_key]).strip()
                if SECRET_MASK_MARKER in val:
                    updates.pop(secret_key, None)
                else:
                    if val:
                        if secret_key == "telegram_bot_token":
                            ok_tok, tok_err = validate_telegram_bot_token(val)
                            if not ok_tok:
                                raise HTTPException(status_code=400, detail=tok_err)
                        else:
                            ok_url, url_err = validate_webhook_url(val, resolve_dns=False)
                            if not ok_url:
                                raise HTTPException(status_code=400, detail=url_err)
                    updates[secret_key] = val

        updated = state.db.update_settings(updates)
        return _sanitize_settings_for_api(updated)

    # ---- Test Notification & Dry-Run Preview ----
    @application.post("/api/notify/test")
    async def api_notify_test(req: NotifyTestRequest) -> Dict[str, Any]:
        norm_sym = _validate_symbol(req.symbol)
        cfg = state.db.get_settings()
        tf = _validate_timeframe(req.timeframe, str(cfg.get("timeframe", "1h")))
        detail = await state.scanner.inspect_coin(
            symbol=norm_sym,
            timeframe=tf,
            exchange=str(cfg.get("exchange", "auto")),
            rsi_oversold=float(cfg.get("rsi_oversold", 30.0)),
            rsi_overbought=float(cfg.get("rsi_overbought", 70.0)),
            volume_spike_threshold=float(cfg.get("volume_spike_threshold", 1.8)),
        )
        signal_snapshot = {
            "symbol": detail["symbol"],
            "quote_currency": detail.get("quote_currency", "USDT"),
            "timeframe": tf,
            **detail["latest"],
        }
        result = await state.notifier.dispatch_signal(
            signal_snapshot,
            settings=cfg,
            force_send=True,
            dry_run_override=req.dry_run,
        )
        return result

    # ---- Background Scanner Controls ----
    @application.get("/api/scanner/status")
    async def api_scanner_status() -> Dict[str, Any]:
        return state.get_status()

    @application.post("/api/scanner/start")
    async def api_scanner_start() -> Dict[str, Any]:
        return await state.start_auto_scanner()

    @application.post("/api/scanner/stop")
    async def api_scanner_stop() -> Dict[str, Any]:
        return await state.stop_auto_scanner()

    @application.post("/api/scanner/tick")
    async def api_scanner_tick(req: Optional[ScannerTickRequest] = None) -> Dict[str, Any]:
        body = req or ScannerTickRequest()
        cfg = state.db.get_settings()
        tf = _validate_timeframe(body.timeframe, str(cfg.get("timeframe", "1h")))
        return await state.run_tick(
            timeframe=tf,
            dispatch_alerts=body.dispatch_alerts,
            force_offline=body.offline,
        )

    # ---- WebSocket Live Radar Feed ----
    @application.websocket("/ws/radar")
    async def ws_radar(ws: WebSocket) -> None:
        await state.ws_hub.connect(ws)
        try:
            await ws.send_json(
                {
                    "event": "connected",
                    "status": state.get_status(),
                    "has_snapshot": state.last_scan is not None,
                }
            )
            while True:
                msg = await ws.receive_text()
                if msg.strip().lower() == "ping":
                    await ws.send_json({"event": "pong", "status": state.get_status()})
                elif msg.strip().lower() == "tick":
                    await state.run_tick(dispatch_alerts=False)
        except WebSocketDisconnect:
            state.ws_hub.disconnect(ws)
        except Exception:
            state.ws_hub.disconnect(ws)

    return application


app = create_app()
