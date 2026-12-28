"""
StupidBot Radar — SQLite Persistence & PyInstaller-Safe Path Resolution.

Path Resolution Policy (Frozen-Safe from Day 1):
  - Read-only bundled assets (`static/`, `brand/`):
      `Path(sys._MEIPASS)` when frozen, else repository root.
  - Writable runtime files (`data/radar.db`, `.env`):
      `Path(sys.executable).resolve().parent` when frozen, else repository root.
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from data.market_data import ALL_SYMBOLS, COIN_MAP, THAILAND_TZ, normalize_symbol


def resolve_app_paths(
    frozen: Optional[bool] = None,
    meipass: Optional[str | Path] = None,
    executable: Optional[str | Path] = None,
) -> Tuple[Path, Path]:
    """
    Resolve `(bundle_dir, runtime_dir)` safely for both source execution and
    PyInstaller standalone `.exe` execution. Parameters allow deterministic testing.
    """
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else bool(frozen)
    if is_frozen:
        mp = meipass if meipass is not None else getattr(sys, "_MEIPASS", None)
        exe = executable if executable is not None else sys.executable
        runtime_dir = Path(exe).resolve().parent
        bundle_dir = Path(mp).resolve() if mp else runtime_dir
        return bundle_dir, runtime_dir

    repo_root = Path(__file__).resolve().parent.parent
    return repo_root, repo_root


BUNDLE_DIR, RUNTIME_DIR = resolve_app_paths()
STATIC_DIR = BUNDLE_DIR / "static"
BRAND_DIR = BUNDLE_DIR / "brand"
DEFAULT_DB_PATH = RUNTIME_DIR / "data" / "radar.db"
ENV_FILE_PATH = RUNTIME_DIR / ".env"

DEFAULT_SETTINGS: Dict[str, Any] = {
    "timeframe": "1h",
    "exchange": "auto",  # auto | binance | bitkub | offline
    "scan_interval_sec": 60,
    "rsi_oversold": 30.0,
    "rsi_overbought": 70.0,
    "volume_spike_threshold": 1.8,
    "min_alert_score": 72.0,
    "cooldown_minutes": 30,
    "require_ema200_filter": True,
    "alert_on_strong_buy": True,
    "alert_on_strong_sell": True,
    "alert_on_fresh_cdc_flip": True,
    "alert_on_volume_spike": True,
    "dry_run_alerts": True,
    "telegram_enabled": False,
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "discord_enabled": False,
    "discord_webhook_url": "",
    "webhook_enabled": False,
    "generic_webhook_url": "",
}


class RadarDatabase:
    """Thread-safe SQLite store for settings, watchlist, and alert history."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS watchlist (
                    symbol TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alert_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    signal_type TEXT NOT NULL,
                    cdc_zone TEXT NOT NULL,
                    price REAL NOT NULL,
                    rsi REAL NOT NULL,
                    volume_ratio REAL NOT NULL,
                    radar_score REAL NOT NULL,
                    message TEXT NOT NULL,
                    channels TEXT NOT NULL,
                    delivery_status TEXT NOT NULL,
                    payload_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_alert_symbol_signal
                    ON alert_logs(symbol, timeframe, signal_type, created_at);
                """
            )
            now_iso = datetime.now(THAILAND_TZ).isoformat(timespec="seconds")

            # Seed defaults if missing
            for k, v in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value_json, updated_at) VALUES (?, ?, ?)",
                    (k, json.dumps(v), now_iso),
                )

            # Seed Top 24 watchlist if empty
            cur = conn.execute("SELECT COUNT(*) AS cnt FROM watchlist")
            if int(cur.fetchone()["cnt"]) == 0:
                for idx, sym in enumerate(ALL_SYMBOLS):
                    conn.execute(
                        "INSERT OR IGNORE INTO watchlist(symbol, enabled, sort_order, updated_at) VALUES (?, 1, ?, ?)",
                        (sym, idx, now_iso),
                    )

            # Seed 6 realistic initial demo alert logs if empty so Alert Log tab has immediate value
            cur_a = conn.execute("SELECT COUNT(*) AS cnt FROM alert_logs")
            if int(cur_a.fetchone()["cnt"]) == 0:
                self._seed_initial_alerts(conn)
            conn.commit()

    def _seed_initial_alerts(self, conn: sqlite3.Connection) -> None:
        base_dt = datetime.now(THAILAND_TZ) - timedelta(hours=4)
        samples = [
            (
                (base_dt + timedelta(minutes=15)).isoformat(timespec="seconds"),
                "BTC", "1h", "STRONG BUY", "GREEN", 92400.0, 61.4, 2.55, 92.0,
                "BTC/USDT [1h] STRONG BUY — CDC แท่งเขียวแรก + Volume พุ่ง 2.55x + ยืนเหนือ EMA200",
                "dry_run", "SIMULATED",
            ),
            (
                (base_dt + timedelta(minutes=52)).isoformat(timespec="seconds"),
                "SOL", "1h", "STRONG BUY", "GREEN", 196.0, 63.8, 2.48, 90.0,
                "SOL/USDT [1h] STRONG BUY — Breakout ครบ 3 ชั้น (CDC Green + Vol 2.48x + EMA200)",
                "dry_run", "SIMULATED",
            ),
            (
                (base_dt + timedelta(minutes=105)).isoformat(timespec="seconds"),
                "LINK", "4h", "STRONG BUY", "GREEN", 22.8, 59.2, 2.31, 88.5,
                "LINK/USDT [4h] STRONG BUY — แรงซื้อสถาบันเข้า Volume 2.31x เหนือ EMA200",
                "dry_run", "SIMULATED",
            ),
            (
                (base_dt + timedelta(minutes=145)).isoformat(timespec="seconds"),
                "TON", "1h", "BUY WATCH", "BLUE", 5.42, 28.6, 1.98, 69.0,
                "TON/USDT [1h] BUY WATCH — พบ Bullish RSI Divergence (RSI 28.6) + Volume 1.98x",
                "dry_run", "SIMULATED",
            ),
            (
                (base_dt + timedelta(minutes=185)).isoformat(timespec="seconds"),
                "DOGE", "1h", "SELL WATCH", "GREEN", 0.345, 76.2, 2.30, 39.5,
                "DOGE/USDT [1h] OVERBOUGHT — RSI สูงถึง 76.2 ระวังแรงขายทำกำไรระยะสั้น",
                "dry_run", "SIMULATED",
            ),
            (
                (base_dt + timedelta(minutes=220)).isoformat(timespec="seconds"),
                "PEPE", "1h", "STRONG SELL", "RED", 0.0000192, 29.4, 2.65, 16.0,
                "PEPE/USDT [1h] STRONG SELL — CDC แดง + Volume เทขาย 2.65x หลุดใต้ EMA200",
                "dry_run", "SIMULATED",
            ),
        ]
        for row in samples:
            conn.execute(
                """
                INSERT INTO alert_logs (
                    created_at, symbol, timeframe, signal_type, cdc_zone, price,
                    rsi, volume_ratio, radar_score, message, channels, delivery_status, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*row, json.dumps({"seeded": True})),
            )

    # ---- Settings ----
    def get_settings(self) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
            out = dict(DEFAULT_SETTINGS)
            for r in rows:
                try:
                    out[r["key"]] = json.loads(r["value_json"])
                except json.JSONDecodeError:
                    out[r["key"]] = r["value_json"]
            return out

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        now_iso = datetime.now(THAILAND_TZ).isoformat(timespec="seconds")
        with self._lock, self._connect() as conn:
            for k, v in updates.items():
                if k in DEFAULT_SETTINGS:
                    conn.execute(
                        """
                        INSERT INTO settings(key, value_json, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET
                            value_json = excluded.value_json,
                            updated_at = excluded.updated_at
                        """,
                        (k, json.dumps(v), now_iso),
                    )
            conn.commit()
        return self.get_settings()

    # ---- Watchlist ----
    def get_watchlist(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, enabled, sort_order FROM watchlist ORDER BY sort_order ASC, symbol ASC"
            ).fetchall()
            return [
                {"symbol": r["symbol"], "enabled": bool(r["enabled"]), "sort_order": int(r["sort_order"])}
                for r in rows
            ]

    def get_enabled_symbols(self) -> List[str]:
        wl = self.get_watchlist()
        enabled = [item["symbol"] for item in wl if item["enabled"]]
        return enabled if enabled else list(ALL_SYMBOLS)

    def update_watchlist(self, enabled_symbols: List[str]) -> List[Dict[str, Any]]:
        enabled_set: set[str] = set()
        for raw in enabled_symbols:
            norm = normalize_symbol(raw)
            if norm and norm in COIN_MAP:
                enabled_set.add(norm)
        if not enabled_set:
            raise ValueError("At least one valid supported symbol must be enabled in the watchlist")
        now_iso = datetime.now(THAILAND_TZ).isoformat(timespec="seconds")
        with self._lock, self._connect() as conn:
            # Prune any legacy unsupported/corrupt rows and ensure all canonical symbols exist
            placeholders = ",".join("?" for _ in ALL_SYMBOLS)
            conn.execute(f"DELETE FROM watchlist WHERE symbol NOT IN ({placeholders})", tuple(ALL_SYMBOLS))
            existing = {r["symbol"] for r in conn.execute("SELECT symbol FROM watchlist").fetchall()}
            for idx, sym in enumerate(ALL_SYMBOLS):
                if sym not in existing:
                    conn.execute(
                        "INSERT OR IGNORE INTO watchlist(symbol, enabled, sort_order, updated_at) VALUES (?, ?, ?, ?)",
                        (sym, 1 if sym in enabled_set else 0, idx, now_iso),
                    )
                else:
                    conn.execute(
                        "UPDATE watchlist SET enabled = ?, updated_at = ? WHERE symbol = ?",
                        (1 if sym in enabled_set else 0, now_iso, sym),
                    )
            conn.commit()
        return self.get_watchlist()

    # ---- Alerts & Cooldown ----
    def is_in_cooldown(
        self,
        symbol: str,
        timeframe: str,
        signal_type: str,
        cooldown_minutes: int,
    ) -> bool:
        if cooldown_minutes <= 0:
            return False
        cutoff = (datetime.now(THAILAND_TZ) - timedelta(minutes=cooldown_minutes)).isoformat(timespec="seconds")
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT id FROM alert_logs
                WHERE symbol = ? AND timeframe = ? AND signal_type = ? AND created_at >= ?
                  AND delivery_status != 'COOLDOWN_SKIPPED'
                ORDER BY id DESC LIMIT 1
                """,
                (symbol.upper(), timeframe, signal_type, cutoff),
            ).fetchone()
            return row is not None

    def log_alert(
        self,
        symbol: str,
        timeframe: str,
        signal_type: str,
        cdc_zone: str,
        price: float,
        rsi: float,
        volume_ratio: float,
        radar_score: float,
        message: str,
        channels: str,
        delivery_status: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> int:
        now_iso = datetime.now(THAILAND_TZ).isoformat(timespec="seconds")
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO alert_logs (
                    created_at, symbol, timeframe, signal_type, cdc_zone, price,
                    rsi, volume_ratio, radar_score, message, channels, delivery_status, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now_iso,
                    symbol.upper(),
                    timeframe,
                    signal_type,
                    cdc_zone,
                    float(price),
                    float(rsi),
                    float(volume_ratio),
                    float(radar_score),
                    message,
                    channels,
                    delivery_status,
                    json.dumps(payload or {}, ensure_ascii=False),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_alerts(
        self,
        limit: int = 100,
        symbol: Optional[str] = None,
        signal_type: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        if symbol:
            norm_sym = normalize_symbol(symbol)
            if norm_sym:
                clauses.append("symbol = ?")
                params.append(norm_sym)
        if signal_type and signal_type.upper() != "ALL":
            clauses.append("signal_type = ?")
            params.append(signal_type.upper())
        if search:
            clauses.append("(symbol LIKE ? OR message LIKE ? OR cdc_zone LIKE ? OR signal_type LIKE ?)")
            like = f"%{search.strip()}%"
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM alert_logs {where_sql} ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 1000)))

        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                quote_ccy = "USDT"
                try:
                    pj = json.loads(r["payload_json"] or "{}")
                    if isinstance(pj, dict) and pj.get("quote_currency"):
                        quote_ccy = str(pj["quote_currency"]).upper()
                    elif "/THB" in str(r["message"] or ""):
                        quote_ccy = "THB"
                except json.JSONDecodeError:
                    if "/THB" in str(r["message"] or ""):
                        quote_ccy = "THB"
                out.append(
                    {
                        "id": int(r["id"]),
                        "created_at": r["created_at"],
                        "symbol": r["symbol"],
                        "quote_currency": quote_ccy,
                        "timeframe": r["timeframe"],
                        "signal_type": r["signal_type"],
                        "cdc_zone": r["cdc_zone"],
                        "price": float(r["price"]),
                        "rsi": float(r["rsi"]),
                        "volume_ratio": float(r["volume_ratio"]),
                        "radar_score": float(r["radar_score"]),
                        "message": r["message"],
                        "channels": r["channels"],
                        "delivery_status": r["delivery_status"],
                    }
                )
            return out

    @staticmethod
    def _neutralize_csv_cell(val: Any) -> Any:
        if not isinstance(val, str) or not val:
            return val
        stripped = val.lstrip(" \t\r\n")
        if val[0] in ("=", "+", "-", "@", "\t", "\r") or (stripped and stripped[0] in ("=", "+", "-", "@")):
            return "'" + val
        return val

    def export_alerts_csv(self) -> str:
        alerts = self.list_alerts(limit=1000)
        buf = io.StringIO()
        fieldnames = [
            "id",
            "created_at",
            "symbol",
            "timeframe",
            "signal_type",
            "cdc_zone",
            "price",
            "rsi",
            "volume_ratio",
            "radar_score",
            "channels",
            "delivery_status",
            "message",
        ]
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for row in alerts:
            safe_row: Dict[str, Any] = {
                k: self._neutralize_csv_cell(row.get(k, "")) for k in fieldnames
            }
            writer.writerow(safe_row)
        return buf.getvalue()
