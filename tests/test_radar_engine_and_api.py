"""
Comprehensive Automated Test Suite for StupidBot Radar v1.0.0.

Covers:
  - Exact CDC Action Zone V3 6-zone classification & Fresh Buy/Sell flip detection
  - Exact Wilder's RSI(14) & Bullish/Bearish RSI Divergence detection
  - Volume Spike Ratio edge cases (zero volume, short arrays, NaN safety)
  - Composite Radar Score bounds & Thai+EN verdicts
  - 24-Coin Scanner across 15m/1h/4h/1d timeframes
  - 180-Day 4-Strategy Backtester & 5-Chart Analytics (including 7x24 heatmap shape)
  - SQLite persistence across restarts, alert cooldown anti-spam & CSV export
  - PyInstaller frozen path resolution & Launcher port picker
  - Full FastAPI REST endpoints & live WebSocket `/ws/radar`
"""

from __future__ import annotations

import asyncio
import socket
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

import launcher
from app.database import RadarDatabase, resolve_app_paths
from app.main import create_app
from data.market_data import ALL_SYMBOLS, SUPPORTED_TIMEFRAMES, generate_ohlcv_series, normalize_symbol
from engine.backtester import BARS_180D_1H, run_180d_backtest
from engine.indicators import (
    CDC_ZONES,
    analyze_ohlcv,
    classify_cdc_zone,
    compute_cdc_action_zone,
    compute_composite_radar_score,
    compute_ema,
    compute_volume_spike_ratio,
    compute_wilder_rsi,
    detect_rsi_divergence,
)
from engine.notifier import AlertNotifier, build_rich_alert_payloads
from engine.scanner import RadarScanner
from exchanges.market_feed import MarketFeed


# ---------------------------------------------------------------------------
# 1. CDC Action Zone V3 & EMA Math
# ---------------------------------------------------------------------------
def test_cdc_six_zone_classification_exact():
    # Bullish: fast > slow (fast=110, slow=100)
    assert classify_cdc_zone(115.0, 110.0, 100.0) == "GREEN"
    assert classify_cdc_zone(105.0, 110.0, 100.0) == "AQUA"
    assert classify_cdc_zone(95.0, 110.0, 100.0) == "YELLOW"

    # Bearish: fast <= slow (fast=90, slow=100)
    assert classify_cdc_zone(105.0, 90.0, 100.0) == "BLUE"
    assert classify_cdc_zone(95.0, 90.0, 100.0) == "ORANGE"
    assert classify_cdc_zone(85.0, 90.0, 100.0) == "RED"


def test_cdc_fresh_buy_and_sell_flip_detection():
    # Down -> sharp V-reversal up -> sharp reversal down
    down = np.linspace(120.0, 80.0, 45)
    up = np.linspace(80.5, 135.0, 45)
    down2 = np.linspace(134.0, 75.0, 45)
    closes = np.concatenate([down, up, down2])

    cdc = compute_cdc_action_zone(closes, 12, 26)
    assert set(cdc["zones"]).issubset(set(CDC_ZONES))
    assert any(cdc["fresh_buy"][45:90]), "Expected at least one Fresh Buy flip on bullish reversal"
    assert any(cdc["fresh_sell"][90:]), "Expected at least one Fresh Sell flip on bearish reversal"

    # Verify EMA 50 and EMA 200 finite & responsive
    ema50 = compute_ema(closes, 50)
    ema200 = compute_ema(closes, 200)
    assert len(ema50) == len(closes) == len(ema200)
    assert np.all(np.isfinite(ema50)) and np.all(np.isfinite(ema200))


# ---------------------------------------------------------------------------
# 2. Wilder's RSI(14) & Bullish / Bearish Divergence
# ---------------------------------------------------------------------------
def test_wilder_rsi_extremes_and_flat_series():
    rising = np.linspace(100.0, 200.0, 60)
    falling = np.linspace(200.0, 100.0, 60)
    flat = np.full(60, 100.0)

    rsi_up = compute_wilder_rsi(rising, 14)
    rsi_dn = compute_wilder_rsi(falling, 14)
    rsi_fl = compute_wilder_rsi(flat, 14)

    assert rsi_up[-1] > 95.0
    assert rsi_dn[-1] < 5.0
    assert rsi_fl[-1] == pytest.approx(50.0, abs=0.01)
    assert np.all((rsi_up >= 0.0) & (rsi_up <= 100.0))


def test_rsi_bullish_and_bearish_divergence_detection():
    # Construct textbook Bullish Divergence: Lower Low in price, Higher Low in RSI
    # Sharp selloff #1 (deep RSI drop), bounce, gentler grind to slightly lower low #2
    p_bull = np.concatenate([
        np.linspace(110.0, 105.0, 15),
        np.linspace(105.0, 82.0, 7),    # Sharp drop -> low #1 at 82
        np.linspace(84.0, 93.0, 8),     # Bounce
        np.linspace(92.0, 80.5, 11),    # Slower grind -> lower low #2 at 80.5
        np.array([82.0, 83.5, 85.0, 86.2]),
    ])
    rsi_bull = compute_wilder_rsi(p_bull, 14)
    div_bull = detect_rsi_divergence(p_bull, rsi_bull, lookback=40, pivot_order=2)
    assert div_bull["type"] == "BULLISH"

    # Construct textbook Bearish Divergence: Higher High in price, Lower High in RSI
    p_bear = np.concatenate([
        np.linspace(90.0, 95.0, 15),
        np.linspace(95.0, 118.0, 7),    # Sharp rally -> high #1 at 118
        np.linspace(116.0, 107.0, 8),   # Pullback
        np.linspace(108.0, 120.5, 11),  # Slower grind -> higher high #2 at 120.5
        np.array([119.0, 117.5, 116.0, 114.5]),
    ])
    rsi_bear = compute_wilder_rsi(p_bear, 14)
    div_bear = detect_rsi_divergence(p_bear, rsi_bear, lookback=40, pivot_order=2)
    assert div_bear["type"] == "BEARISH"


# ---------------------------------------------------------------------------
# 3. Volume Spike Ratio Edge Cases
# ---------------------------------------------------------------------------
def test_volume_spike_ratio_edge_cases():
    # Zero volume array -> no ZeroDivisionError, finite ratio == 1.0
    zeros = np.zeros(30)
    sma_z, ratio_z = compute_volume_spike_ratio(zeros, 20)
    assert np.all(np.isfinite(ratio_z))
    assert float(ratio_z[-1]) == 1.0

    # Short 3-bar array & NaN safety
    short_arr = [100.0, np.nan, 250.0]
    _, ratio_s = compute_volume_spike_ratio(short_arr, 20)
    assert len(ratio_s) == 3
    assert np.all(np.isfinite(ratio_s))

    # Exact 2.5x breakout spike
    steady = np.full(25, 1000.0)
    steady[-1] = 2500.0
    sma, ratio = compute_volume_spike_ratio(steady, 20)
    assert sma[-1] == pytest.approx(1000.0, rel=1e-6)
    assert ratio[-1] == pytest.approx(2.5, rel=1e-6)


# ---------------------------------------------------------------------------
# 4. Composite Radar Score Bounds & Verdicts
# ---------------------------------------------------------------------------
def test_composite_radar_score_bounds_and_verdicts():
    bull_score, bull_v, bull_th, bull_tr = compute_composite_radar_score(
        cdc_zone="GREEN",
        fresh_buy=True,
        fresh_sell=False,
        close=105.0,
        ema50=102.0,
        ema200=95.0,
        rsi=58.0,
        rsi_divergence="BULLISH",
        volume_ratio=2.6,
        bar_is_green=True,
    )
    assert 0.0 <= bull_score <= 100.0
    assert bull_v == "STRONG BUY"
    assert "ซื้อแรง" in bull_th
    assert "Full Confluence" in bull_tr

    bear_score, bear_v, bear_th, _ = compute_composite_radar_score(
        cdc_zone="RED",
        fresh_buy=False,
        fresh_sell=True,
        close=80.0,
        ema50=85.0,
        ema200=95.0,
        rsi=75.0,
        rsi_divergence="BEARISH",
        volume_ratio=2.5,
        bar_is_green=False,
    )
    assert 0.0 <= bear_score <= 100.0
    assert bear_v == "STRONG SELL"
    assert "ขายแรง" in bear_th


# ---------------------------------------------------------------------------
# 5. 24-Coin Multi-Timeframe Scanner Engine
# ---------------------------------------------------------------------------
def test_scanner_24_coins_all_timeframes_offline():
    feed = MarketFeed(prefer_offline=True)
    scanner = RadarScanner(feed=feed)

    for tf in SUPPORTED_TIMEFRAMES:
        result = asyncio.run(scanner.scan_market(symbols=ALL_SYMBOLS, timeframe=tf, force_offline=True))
        assert result["total_scanned"] == 24
        assert result["timeframe"] == tf
        assert result["data_source"] == "offline_sim"
        assert len(result["coins"]) == 24
        # Ensure descending Radar Score sort
        scores = [c["radar_score"] for c in result["coins"]]
        assert scores == sorted(scores, reverse=True)
        assert all(0.0 <= s <= 100.0 for s in scores)
        assert sum(result["summary"]["zone_counts"].values()) == 24


# ---------------------------------------------------------------------------
# 6. 180-Day 4-Strategy Backtester & 5-Chart Analytics Integrity
# ---------------------------------------------------------------------------
def test_180d_backtest_integrity_and_heatmap_shape():
    bt = run_180d_backtest(symbol="BTC")
    assert bt["period_days"] == 180
    assert bt["bars_analyzed"] == BARS_180D_1H == 4320
    assert len(bt["strategies"]) == 4

    by_key = {s["key"]: s for s in bt["strategies"]}
    assert set(by_key.keys()) == {"raw_ema", "cdc_only", "rsi_reversion", "radar_pro"}

    # Radar Pro must demonstrate genuine false-signal filtering & superior Profit Factor / Sharpe
    pro = by_key["radar_pro"]
    cdc_only = by_key["cdc_only"]
    raw_ema = by_key["raw_ema"]
    assert pro["false_avoided_pct"] >= 50.0
    assert pro["profit_factor"] > raw_ema["profit_factor"]
    assert pro["profit_factor"] > cdc_only["profit_factor"]
    assert pro["sharpe_ratio"] > raw_ema["sharpe_ratio"]
    assert pro["max_drawdown_pct"] < raw_ema["max_drawdown_pct"]

    # Validate all 5 chart payloads
    charts = bt["charts"]
    assert len(charts["donut_attribution"]) == 3
    assert len(charts["pie_triggers"]) == 4
    assert all(item["value"] > 0 for item in charts["pie_triggers"])
    assert len(charts["bar_benchmark"]["labels"]) == 4
    assert len(charts["equity_curve"]["dates"]) >= 170

    # Exact 7x24 = 168 Thailand-time heatmap cells
    hm = charts["heatmap_th_time"]
    assert len(hm["days_th"]) == 7
    assert len(hm["hours"]) == 24
    assert len(hm["cells"]) == 168
    assert all(len(cell) == 4 and 0 <= cell[0] < 24 and 0 <= cell[1] < 7 for cell in hm["cells"])


# ---------------------------------------------------------------------------
# 7. SQLite Persistence Across Restarts, Cooldown Anti-Spam & CSV Export
# ---------------------------------------------------------------------------
def test_sqlite_persistence_across_restarts_and_csv(tmp_path: Path):
    db_file = tmp_path / "radar_persist.db"
    db1 = RadarDatabase(db_path=db_file)
    db1.update_settings({"timeframe": "4h", "volume_spike_threshold": 2.2, "cooldown_minutes": 45})
    db1.update_watchlist(["BTC", "ETH", "SOL"])
    alert_id = db1.log_alert(
        symbol="SOL",
        timeframe="4h",
        signal_type="STRONG BUY",
        cdc_zone="GREEN",
        price=198.5,
        rsi=61.2,
        volume_ratio=2.45,
        radar_score=91.5,
        message="SOL breakout test",
        channels="dry_run",
        delivery_status="SIMULATED",
    )
    assert alert_id > 0

    # Simulate clean restart by instantiating a brand new RadarDatabase on same SQLite file
    db2 = RadarDatabase(db_path=db_file)
    cfg = db2.get_settings()
    assert cfg["timeframe"] == "4h"
    assert cfg["volume_spike_threshold"] == 2.2
    assert cfg["cooldown_minutes"] == 45
    assert db2.get_enabled_symbols() == ["BTC", "ETH", "SOL"]

    alerts = db2.list_alerts(symbol="SOL", search="breakout test")
    assert len(alerts) == 1
    assert alerts[0]["radar_score"] == 91.5

    csv_out = db2.export_alerts_csv()
    assert "symbol,timeframe,signal_type" in csv_out
    assert "SOL breakout test" in csv_out


def test_alert_cooldown_anti_spam_and_dry_run_payloads(tmp_path: Path):
    db = RadarDatabase(db_path=tmp_path / "cooldown.db")
    db.update_settings({"cooldown_minutes": 60, "dry_run_alerts": True})
    notifier = AlertNotifier(db=db)

    signal = {
        "symbol": "AVAX",
        "timeframe": "1h",
        "verdict": "STRONG BUY",
        "verdict_th": "ซื้อแรง — สัญญาณครบ",
        "cdc_zone": "GREEN",
        "price": 39.5,
        "rsi": 59.0,
        "volume_ratio": 2.35,
        "radar_score": 88.0,
        "above_ema200": True,
        "triggers": ["CDC Green Flip", "Volume 2.4x", "Full Confluence"],
    }

    # Verify rich payloads structure
    payloads = build_rich_alert_payloads(signal)
    assert "AVAX/USDT" in payloads["telegram"]["text"]
    assert payloads["discord"]["embeds"][0]["color"] == 0x10B981
    assert payloads["webhook"]["radar_score"] == 88.0

    # 1st dispatch succeeds (SIMULATED)
    res1 = asyncio.run(notifier.dispatch_signal(signal))
    assert res1["sent"] is True
    assert res1["status"] == "SIMULATED"

    # 2nd immediate dispatch for same symbol+tf+verdict is blocked by cooldown
    res2 = asyncio.run(notifier.dispatch_signal(signal))
    assert res2["sent"] is False
    assert res2["status"] == "COOLDOWN_SKIPPED"

    # force_send=True (used by Test Notification button) bypasses cooldown
    res3 = asyncio.run(notifier.dispatch_signal(signal, force_send=True))
    assert res3["sent"] is True


# ---------------------------------------------------------------------------
# 8. Frozen PyInstaller Path Helper & Launcher CLI / Port Picker
# ---------------------------------------------------------------------------
def test_pyinstaller_frozen_path_resolution(tmp_path: Path):
    fake_meipass = tmp_path / "_MEI99999"
    fake_exe_dir = tmp_path / "StupidBotApp"
    fake_exe = fake_exe_dir / "StupidBotRadar.exe"

    bundle_dir, runtime_dir = resolve_app_paths(
        frozen=True,
        meipass=fake_meipass,
        executable=fake_exe,
    )
    assert bundle_dir == fake_meipass.resolve()
    assert runtime_dir == fake_exe_dir.resolve()
    assert bundle_dir != runtime_dir

    # Source mode resolves both to repo root
    src_bundle, src_runtime = resolve_app_paths(frozen=False)
    assert src_bundle == src_runtime
    assert (src_bundle / "launcher.py").exists()


def test_launcher_cli_args_and_busy_port_fallback():
    args = launcher.parse_args(["--host", "127.0.0.1", "--port", "8004", "--no-browser"])
    assert args.host == "127.0.0.1"
    assert args.port == 8004
    assert args.no_browser is True

    # Occupy an ephemeral port and verify pick_available_port skips it cleanly
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        busy_port = s.getsockname()[1]
        picked = launcher.pick_available_port("127.0.0.1", preferred_port=busy_port, fallback_end=busy_port + 5)
        assert picked != busy_port
        assert busy_port < picked <= busy_port + 10


# ---------------------------------------------------------------------------
# 9. Full FastAPI REST API + Static Assets + Live WebSocket `/ws/radar`
# ---------------------------------------------------------------------------
def test_fastapi_rest_endpoints_full_coverage(tmp_path: Path):
    app = create_app(db_path=tmp_path / "api_test.db", prefer_offline=True)
    with TestClient(app) as client:
        # Dashboard & static/brand assets
        assert client.get("/").status_code == 200
        assert client.get("/static/app.js").status_code == 200
        assert client.get("/static/styles.css").status_code == 200
        assert client.get("/brand/logo-horizontal.svg").status_code == 200
        assert client.get("/brand/favicon.svg").status_code == 200

        # Health
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        # Scan & Coin Inspector
        sc = client.get("/api/scan?timeframe=1h&offline=true")
        assert sc.status_code == 200
        assert sc.json()["total_scanned"] == 24

        coin = client.get("/api/coin/BTC?timeframe=1h&offline=true")
        assert coin.status_code == 200
        cj = coin.json()
        assert cj["symbol"] == "BTC"
        assert len(cj["chart"]["ema200"]) == len(cj["chart"]["close"])

        # Backtest GET & POST + Analytics
        bt_get = client.get("/api/backtest?symbol=BTC")
        assert bt_get.status_code == 200
        assert bt_get.json()["bars_analyzed"] == 4320

        bt_post = client.post(
            "/api/backtest",
            json={"symbol": "ETH", "use_ema200_filter": True, "use_volume_filter": True, "volume_spike_threshold": 1.8},
        )
        assert bt_post.status_code == 200
        assert bt_post.json()["symbol"] == "ETH"

        an = client.get("/api/analytics?symbol=BTC")
        assert an.status_code == 200
        assert len(an.json()["basket_benchmark"]) == 6

        # Watchlist & Settings PUT/GET
        wl_put = client.put("/api/watchlist", json={"enabled_symbols": ["BTC", "ETH", "SOL", "LINK"]})
        assert wl_put.status_code == 200
        assert wl_put.json()["enabled_count"] == 4

        st_put = client.put("/api/settings", json={"timeframe": "4h", "volume_spike_threshold": 2.0})
        assert st_put.status_code == 200
        assert st_put.json()["timeframe"] == "4h"

        # Notify Test + Alerts + CSV Export
        nt = client.post("/api/notify/test", json={"symbol": "BTC", "dry_run": True})
        assert nt.status_code == 200
        assert nt.json()["status"] == "SIMULATED"

        al = client.get("/api/alerts?limit=20")
        assert al.status_code == 200
        assert al.json()["count"] >= 1

        csv_resp = client.get("/api/alerts/export.csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "stupidbot_radar_alerts.csv" in csv_resp.headers["content-disposition"]

        # Scanner lifecycle: start -> tick -> stop
        assert client.post("/api/scanner/start").json()["auto_running"] is True
        tick = client.post("/api/scanner/tick", json={"timeframe": "1h", "dispatch_alerts": True, "offline": True})
        assert tick.status_code == 200
        assert tick.json()["scan"]["total_scanned"] == 4  # respects updated watchlist!
        assert client.post("/api/scanner/stop").json()["auto_running"] is False


def test_websocket_live_radar_connection(tmp_path: Path):
    app = create_app(db_path=tmp_path / "ws_test.db", prefer_offline=True)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/radar") as ws:
            hello = ws.receive_json()
            assert hello["event"] == "connected"
            assert "status" in hello

            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong["event"] == "pong"

            ws.send_text("tick")
            upd = ws.receive_json()
            assert upd["event"] == "scan_update"
            assert upd["scan"]["total_scanned"] == 24


def test_api_validation_400_404_and_symbol_normalization(tmp_path: Path):
    assert normalize_symbol("BTC/USDT") == "BTC"
    assert normalize_symbol("BTC-USDT") == "BTC"
    assert normalize_symbol("BTCUSDT") == "BTC"
    assert normalize_symbol("THB_ETH") == "ETH"
    assert normalize_symbol("SOL_THB") == "SOL"

    app = create_app(db_path=tmp_path / "validation_test.db", prefer_offline=True)
    with TestClient(app) as client:
        # Invalid timeframe -> 400 across all timeframe endpoints
        assert client.get("/api/scan?timeframe=99m").status_code == 400
        assert client.get("/api/coin/BTCUSDT?timeframe=99m").status_code == 400
        assert client.post("/api/scanner/tick", json={"timeframe": "99m"}).status_code == 400
        assert client.post("/api/notify/test", json={"symbol": "BTC", "timeframe": "99m"}).status_code == 400

        # Invalid coin symbol -> 404 across all coin/backtest/analytics/notify endpoints
        assert client.get("/api/coin/FAKECOIN").status_code == 404
        assert client.get("/api/backtest?symbol=FAKECOIN").status_code == 404
        assert client.post("/api/backtest", json={"symbol": "FAKECOIN"}).status_code == 404
        assert client.get("/api/analytics?symbol=FAKECOIN").status_code == 404
        assert client.post("/api/notify/test", json={"symbol": "FAKECOIN"}).status_code == 404

        # Valid pair formats resolve cleanly to 200
        assert client.get("/api/coin/BTCUSDT?timeframe=1h&offline=true").json()["symbol"] == "BTC"
        assert client.get("/api/coin/ETH-USDT?timeframe=1h&offline=true").json()["symbol"] == "ETH"


def test_telegram_token_scrubbed_on_http_error(tmp_path: Path):
    import httpx

    db = RadarDatabase(db_path=tmp_path / "tg_scrub.db")
    notifier = AlertNotifier(db=db)
    secret_token = "999999999:SUPER_SECRET_TOKEN_XYZ"

    class _BoomClient:
        async def post(self, url, json=None):
            raise httpx.ConnectError(f"Failed connecting to {url}")

    ok, detail = asyncio.run(
        notifier._send_telegram(_BoomClient(), secret_token, "12345", {"text": "hi"})
    )
    assert ok is False
    assert secret_token not in detail
    assert "***" in detail


def test_webhook_url_secrets_scrubbed_and_scheme_validated(tmp_path: Path):
    import httpx

    db = RadarDatabase(db_path=tmp_path / "wh_scrub.db")
    notifier = AlertNotifier(db=db)
    discord_url = "https://discord.com/api/webhooks/111222333/SUPER_SECRET_DISCORD_TOKEN_999"
    generic_url = "https://hooks.example.com/radar?api_key=MY_PRIVATE_KEY_888"

    class _BoomClient:
        async def post(self, url, json=None):
            raise httpx.ConnectError(f"Failed connecting to {url}")

    ok_dc, detail_dc = asyncio.run(notifier._send_json_post(_BoomClient(), discord_url, {"a": 1}))
    assert ok_dc is False
    assert "SUPER_SECRET_DISCORD_TOKEN_999" not in detail_dc
    assert "***" in detail_dc

    ok_wh, detail_wh = asyncio.run(notifier._send_json_post(_BoomClient(), generic_url, {"a": 1}))
    assert ok_wh is False
    assert "MY_PRIVATE_KEY_888" not in detail_wh
    assert "***" in detail_wh

    # Invalid URL scheme rejected cleanly without unhandled exception
    ok_bad, detail_bad = asyncio.run(notifier._send_json_post(_BoomClient(), "ftp://evil.example/hook", {}))
    assert ok_bad is False
    assert "Invalid webhook URL scheme" in detail_bad


def test_settings_secret_masking_and_preservation(tmp_path: Path):
    app = create_app(db_path=tmp_path / "mask_test.db", prefer_offline=True)
    tg_secret = "123456789:MY_TOP_SECRET_TG_TOKEN"
    dc_secret = "https://discord.com/api/webhooks/987654321/DISCORD_SECRET_XYZ123"
    wh_secret = "https://n8n.example.com/webhook/SECRET_PATH_TOKEN?key=QUERY_SECRET"

    with TestClient(app) as client:
        put_res = client.put(
            "/api/settings",
            json={
                "telegram_enabled": True,
                "telegram_bot_token": tg_secret,
                "discord_enabled": True,
                "discord_webhook_url": dc_secret,
                "webhook_enabled": True,
                "generic_webhook_url": wh_secret,
            },
        )
        assert put_res.status_code == 200
        assert tg_secret not in put_res.text
        assert "DISCORD_SECRET_XYZ123" not in put_res.text
        assert "QUERY_SECRET" not in put_res.text
        pj = put_res.json()
        assert pj["has_telegram_bot_token"] is True
        assert pj["has_discord_webhook_url"] is True
        assert pj["has_generic_webhook_url"] is True

        # GET /api/settings also masks secrets
        get_res = client.get("/api/settings")
        assert get_res.status_code == 200
        assert tg_secret not in get_res.text
        assert "DISCORD_SECRET_XYZ123" not in get_res.text
        assert "QUERY_SECRET" not in get_res.text

        # Sending masked values back while updating timeframe preserves stored raw secrets in SQLite
        gj = get_res.json()
        upd2 = client.put(
            "/api/settings",
            json={
                "timeframe": "4h",
                "telegram_bot_token": gj["telegram_bot_token"],
                "discord_webhook_url": gj["discord_webhook_url"],
                "generic_webhook_url": gj["generic_webhook_url"],
            },
        )
        assert upd2.status_code == 200
        raw_cfg = app.state.radar.db.get_settings()
        assert raw_cfg["timeframe"] == "4h"
        assert raw_cfg["telegram_bot_token"] == tg_secret
        assert raw_cfg["discord_webhook_url"] == dc_secret
        assert raw_cfg["generic_webhook_url"] == wh_secret

        # Explicitly sending empty string clears the secret
        clr = client.put("/api/settings", json={"telegram_bot_token": ""})
        assert clr.status_code == 200
        assert clr.json()["has_telegram_bot_token"] is False
        assert app.state.radar.db.get_settings()["telegram_bot_token"] == ""


def test_watchlist_validation_xss_rejection_and_normalization(tmp_path: Path):
    app = create_app(db_path=tmp_path / "wl_val.db", prefer_offline=True)
    with TestClient(app) as client:
        # Empty / whitespace-only / unknown / XSS symbols must be rejected
        assert client.put("/api/watchlist", json={"enabled_symbols": []}).status_code == 422
        assert client.put("/api/watchlist", json={"enabled_symbols": ["   ", ""]}).status_code == 400
        assert client.put("/api/watchlist", json={"enabled_symbols": ["FAKECOIN", "<img src=x>"]}).status_code == 400

        # Ensure DB was NOT polluted by rejected symbols
        wl_after_bad = client.get("/api/watchlist").json()
        assert wl_after_bad["total"] == 24
        assert all("<" not in c["symbol"] for c in wl_after_bad["coins"])

        # Pair formats & duplicates normalize cleanly
        ok_wl = client.put("/api/watchlist", json={"enabled_symbols": ["btc", "BTC/USDT", "eth-usdt", "ETH"]})
        assert ok_wl.status_code == 200
        enabled_syms = [c["symbol"] for c in ok_wl.json()["coins"] if c["enabled"]]
        assert sorted(enabled_syms) == ["BTC", "ETH"]
        assert ok_wl.json()["enabled_count"] == 2


def test_slash_pair_coin_route_exchange_validation_and_alerts_csv_safety(tmp_path: Path):
    app = create_app(db_path=tmp_path / "edge_api.db", prefer_offline=True)
    with TestClient(app) as client:
        # Slash-pair route works for valid coins & rejects invalid exchange with 400
        r_slash = client.get("/api/coin/eth/usdt?timeframe=1h&offline=true")
        assert r_slash.status_code == 200
        assert r_slash.json()["symbol"] == "ETH"

        r_bad_ex = client.get("/api/coin/BTC?timeframe=1h&exchange=invalid_ex")
        assert r_bad_ex.status_code == 400

        # Alerts symbol filter normalizes pair formats
        r_al = client.get("/api/alerts?symbol=btc/usdt")
        assert r_al.status_code == 200
        assert r_al.json()["count"] >= 1
        assert all(a["symbol"] == "BTC" for a in r_al.json()["alerts"])

        # CSV formula injection neutralization
        app.state.radar.db.log_alert(
            symbol="BTC",
            timeframe="1h",
            signal_type="STRONG BUY",
            cdc_zone="GREEN",
            price=90000.0,
            rsi=60.0,
            volume_ratio=2.2,
            radar_score=85.0,
            message="=HYPERLINK(\"http://evil\",\"click\")",
            channels="dry_run",
            delivery_status="SIMULATED",
        )
        csv_text = client.get("/api/alerts/export.csv").text
        assert "'=HYPERLINK" in csv_text


def test_require_ema200_filter_blocks_countertrend_buy_alerts(tmp_path: Path):
    db = RadarDatabase(db_path=tmp_path / "ema200_alert.db")
    db.update_settings({"require_ema200_filter": True, "dry_run_alerts": True, "cooldown_minutes": 0})
    notifier = AlertNotifier(db=db)

    fake_scan = {
        "coins": [
            {
                "symbol": "XRP",
                "timeframe": "1h",
                "verdict": "STRONG BUY",
                "verdict_th": "ซื้อแรง",
                "cdc_zone": "GREEN",
                "price": 2.4,
                "rsi": 55.0,
                "volume_ratio": 2.3,
                "volume_spike": True,
                "radar_score": 82.0,
                "fresh_buy": True,
                "fresh_sell": False,
                "above_ema200": False,
                "triggers": ["CDC Green Flip"],
            }
        ]
    }
    dispatched_blocked = asyncio.run(notifier.evaluate_scan_alerts(fake_scan))
    assert dispatched_blocked == []

    # When require_ema200_filter is disabled, the alert fires cleanly
    db.update_settings({"require_ema200_filter": False})
    dispatched_allowed = asyncio.run(notifier.evaluate_scan_alerts(fake_scan))
    assert len(dispatched_allowed) == 1
    assert dispatched_allowed[0]["symbol"] == "XRP"


