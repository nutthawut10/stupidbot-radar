"""
StupidBot Radar — Real Async Multi-Channel Alert Engine.

Supports:
  - Telegram Bot API (`sendMessage` with clean MarkdownV2/HTML rich card)
  - Discord Webhook (Rich Embed Card color-coded by signal verdict)
  - Generic JSON Webhook (for n8n / Make / custom bots / LINE Notify bridge)
  - Cooldown anti-spam via SQLite alert history
  - Dry-Run JSON Preview Mode (100% safe by default!)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import httpx

from app.database import RadarDatabase
from data.market_data import THAILAND_TZ


def build_rich_alert_payloads(signal: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build standardized Telegram, Discord Embed, and Generic JSON Webhook
    payloads for any scanned coin signal.
    """
    sym = str(signal.get("symbol", "BTC")).upper()
    tf = str(signal.get("timeframe", "1h"))
    verdict = str(signal.get("verdict", "STRONG BUY"))
    verdict_th = str(signal.get("verdict_th", "ซื้อแรง — สัญญาณครบ"))
    zone = str(signal.get("cdc_zone", "GREEN"))
    price = float(signal.get("price", 0.0))
    rsi = float(signal.get("rsi", 50.0))
    vol_ratio = float(signal.get("volume_ratio", 1.0))
    score = float(signal.get("radar_score", 80.0))
    triggers = signal.get("triggers") or []
    above_ema200 = bool(signal.get("above_ema200", True))
    now_th = datetime.now(THAILAND_TZ).strftime("%Y-%m-%d %H:%M:%S ICT")

    price_str = f"${price:,.6f}" if price < 0.01 else (f"${price:,.4f}" if price < 10 else f"${price:,.2f}")
    is_bull = verdict in ("STRONG BUY", "BUY WATCH")
    emoji = "🟢" if verdict == "STRONG BUY" else ("🔵" if verdict == "BUY WATCH" else ("🔴" if verdict == "STRONG SELL" else "🟠"))
    embed_color = 0x10B981 if verdict == "STRONG BUY" else (0x2563EB if verdict == "BUY WATCH" else (0xEF4444 if verdict == "STRONG SELL" else 0xF59E0B))
    trigger_line = " • ".join(triggers) if triggers else "CDC Action Zone Signal"

    summary_text = (
        f"{emoji} {sym}/USDT [{tf}] {verdict} ({score:.1f}/100) — "
        f"CDC {zone} | RSI {rsi:.1f} | Vol {vol_ratio:.2f}x | {price_str}"
    )

    telegram_text = (
        f"{emoji} <b>StupidBot Radar Alert — {sym}/USDT ({tf})</b>\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🎯 <b>สัญญาณ:</b> {verdict} ({verdict_th})\n"
        f"💰 <b>ราคา:</b> {price_str}\n"
        f"📊 <b>CDC Zone:</b> {zone} | <b>EMA200:</b> {'เหนือเส้น (ขาขึ้น)' if above_ema200 else 'ใต้เส้น (ขาลง)'}\n"
        f"⚡ <b>RSI(14):</b> {rsi:.1f} | <b>Volume:</b> {vol_ratio:.2f}x SMA20\n"
        f"🏆 <b>Radar Score:</b> {score:.1f} / 100\n"
        f"🔎 <b>เงื่อนไขที่เข้า:</b> {trigger_line}\n"
        f"🕒 {now_th}\n"
        f"<i>⚠️ Not Financial Advice — StupidBot Radar v1.0</i>"
    )

    discord_payload = {
        "username": "StupidBot Radar",
        "embeds": [
            {
                "title": f"{emoji} {sym}/USDT [{tf}] — {verdict}",
                "description": f"**{verdict_th}**\nเงื่อนไขที่เข้า: `{trigger_line}`",
                "color": embed_color,
                "fields": [
                    {"name": "ราคาปัจจุบัน", "value": price_str, "inline": True},
                    {"name": "Radar Score", "value": f"**{score:.1f} / 100**", "inline": True},
                    {"name": "CDC Zone", "value": zone, "inline": True},
                    {"name": "RSI (14)", "value": f"{rsi:.1f}", "inline": True},
                    {"name": "Volume Spike", "value": f"{vol_ratio:.2f}x SMA20", "inline": True},
                    {"name": "Macro EMA200", "value": "Above ✅" if above_ema200 else "Below ⚠️", "inline": True},
                ],
                "footer": {"text": f"StupidBot Radar v1.0 (@nutthawut10) • {now_th}"},
            }
        ],
    }

    generic_webhook_payload = {
        "source": "StupidBot Radar v1.0",
        "timestamp_ict": now_th,
        "symbol": sym,
        "pair": f"{sym}/USDT",
        "timeframe": tf,
        "verdict": verdict,
        "verdict_th": verdict_th,
        "is_bullish": is_bull,
        "price": price,
        "cdc_zone": zone,
        "above_ema200": above_ema200,
        "rsi": rsi,
        "volume_ratio": vol_ratio,
        "radar_score": score,
        "triggers": triggers,
        "summary": summary_text,
    }

    return {
        "summary": summary_text,
        "telegram": {"text": telegram_text, "parse_mode": "HTML"},
        "discord": discord_payload,
        "webhook": generic_webhook_payload,
    }


class AlertNotifier:
    """Async multi-channel dispatcher with SQLite cooldown anti-spam."""

    def __init__(self, db: RadarDatabase, timeout_sec: float = 6.0) -> None:
        self.db = db
        self.timeout_sec = timeout_sec

    async def dispatch_signal(
        self,
        signal: Dict[str, Any],
        settings: Optional[Dict[str, Any]] = None,
        force_send: bool = False,
        dry_run_override: Optional[bool] = None,
    ) -> Dict[str, Any]:
        cfg = settings or self.db.get_settings()
        sym = str(signal.get("symbol", "BTC")).upper()
        tf = str(signal.get("timeframe", cfg.get("timeframe", "1h")))
        verdict = str(signal.get("verdict", "STRONG BUY"))
        cooldown_min = int(cfg.get("cooldown_minutes", 30))

        payloads = build_rich_alert_payloads(signal)

        # Anti-spam cooldown guard
        if not force_send and self.db.is_in_cooldown(sym, tf, verdict, cooldown_min):
            return {
                "sent": False,
                "status": "COOLDOWN_SKIPPED",
                "reason": f"Skipped due to {cooldown_min}m anti-spam cooldown for {sym} {verdict}",
                "payload_preview": payloads["webhook"],
                "channel_results": {},
            }

        dry_run = bool(cfg.get("dry_run_alerts", True)) if dry_run_override is None else bool(dry_run_override)
        channels_used: List[str] = []
        channel_results: Dict[str, Any] = {}

        if dry_run:
            channels_used.append("dry_run")
            channel_results["dry_run"] = {"ok": True, "detail": "Dry-Run preview generated (no external HTTP sent)"}
            delivery_status = "SIMULATED"
        else:
            sent_any = False
            all_ok = True
            async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                if cfg.get("telegram_enabled") and cfg.get("telegram_bot_token") and cfg.get("telegram_chat_id"):
                    channels_used.append("telegram")
                    ok, detail = await self._send_telegram(
                        client,
                        str(cfg["telegram_bot_token"]).strip(),
                        str(cfg["telegram_chat_id"]).strip(),
                        payloads["telegram"],
                    )
                    channel_results["telegram"] = {"ok": ok, "detail": detail}
                    sent_any = sent_any or ok
                    all_ok = all_ok and ok

                if cfg.get("discord_enabled") and cfg.get("discord_webhook_url"):
                    channels_used.append("discord")
                    ok, detail = await self._send_json_post(
                        client,
                        str(cfg["discord_webhook_url"]).strip(),
                        payloads["discord"],
                    )
                    channel_results["discord"] = {"ok": ok, "detail": detail}
                    sent_any = sent_any or ok
                    all_ok = all_ok and ok

                if cfg.get("webhook_enabled") and cfg.get("generic_webhook_url"):
                    channels_used.append("webhook")
                    ok, detail = await self._send_json_post(
                        client,
                        str(cfg["generic_webhook_url"]).strip(),
                        payloads["webhook"],
                    )
                    channel_results["webhook"] = {"ok": ok, "detail": detail}
                    sent_any = sent_any or ok
                    all_ok = all_ok and ok

            if not channels_used:
                channels_used.append("dry_run")
                channel_results["dry_run"] = {
                    "ok": True,
                    "detail": "No external channel enabled — recorded locally in SQLite Alert Log",
                }
                delivery_status = "LOGGED_LOCAL"
            elif sent_any and all_ok:
                delivery_status = "SENT"
            elif sent_any:
                delivery_status = "PARTIAL"
            else:
                delivery_status = "FAILED"

        alert_id = self.db.log_alert(
            symbol=sym,
            timeframe=tf,
            signal_type=verdict,
            cdc_zone=str(signal.get("cdc_zone", "GREEN")),
            price=float(signal.get("price", 0.0)),
            rsi=float(signal.get("rsi", 50.0)),
            volume_ratio=float(signal.get("volume_ratio", 1.0)),
            radar_score=float(signal.get("radar_score", 50.0)),
            message=payloads["summary"],
            channels=",".join(channels_used),
            delivery_status=delivery_status,
            payload=payloads["webhook"],
        )

        return {
            "sent": delivery_status in ("SENT", "PARTIAL", "SIMULATED", "LOGGED_LOCAL"),
            "alert_id": alert_id,
            "status": delivery_status,
            "channels": channels_used,
            "channel_results": channel_results,
            "payload_preview": payloads,
        }

    async def evaluate_scan_alerts(
        self,
        scan_result: Dict[str, Any],
        settings: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Evaluate scanned coins against user thresholds and trigger qualifying alerts."""
        cfg = settings or self.db.get_settings()
        min_score = float(cfg.get("min_alert_score", 72.0))
        require_ema200 = bool(cfg.get("require_ema200_filter", True))
        dispatched: List[Dict[str, Any]] = []

        for coin in scan_result.get("coins", []):
            verdict = coin["verdict"]
            above_ema200 = bool(coin.get("above_ema200", False))
            bull_ema_ok = (not require_ema200) or above_ema200
            should_alert = False

            if cfg.get("alert_on_strong_buy", True) and verdict == "STRONG BUY" and coin["radar_score"] >= min_score and bull_ema_ok:
                should_alert = True
            elif cfg.get("alert_on_strong_sell", True) and verdict == "STRONG SELL" and coin["radar_score"] <= (100.0 - min_score):
                should_alert = True
            elif cfg.get("alert_on_fresh_cdc_flip", True) and (
                (coin["fresh_buy"] and bull_ema_ok) or coin["fresh_sell"]
            ):
                should_alert = True
            elif cfg.get("alert_on_volume_spike", True) and coin["volume_spike"] and coin["radar_score"] >= 68.0 and bull_ema_ok:
                should_alert = True

            if should_alert:
                res = await self.dispatch_signal(coin, settings=cfg)
                if res["status"] != "COOLDOWN_SKIPPED":
                    dispatched.append({"symbol": coin["symbol"], **res})

        return dispatched

    @staticmethod
    def _scrub_url_secrets(text: str, url: str) -> str:
        """Ensure webhook URLs, Discord webhook tokens, and query secrets never leak in error strings."""
        safe = str(text)
        raw_url = str(url or "").strip()
        if not raw_url:
            return safe
        parsed = urlsplit(raw_url)
        masked_host = f"{parsed.scheme}://{parsed.netloc}/***" if parsed.scheme and parsed.netloc else "***"
        safe = safe.replace(raw_url, masked_host)
        if parsed.query:
            safe = safe.replace(parsed.query, "***")
        if parsed.path and parsed.path not in ("/", ""):
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) >= 2:
                # Scrub trailing path token (e.g., Discord /api/webhooks/<id>/<token>)
                safe = safe.replace(parts[-1], "***")
            safe = safe.replace(parsed.path, "/***")
        return safe

    async def _send_telegram(
        self,
        client: httpx.AsyncClient,
        bot_token: str,
        chat_id: str,
        body: Dict[str, Any],
    ) -> tuple[bool, str]:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, **body}
        try:
            resp = await client.post(url, json=payload)
            if 200 <= resp.status_code < 300:
                return True, f"Telegram HTTP {resp.status_code}"
            safe_text = resp.text[:160].replace(bot_token, "***")
            return False, f"Telegram HTTP {resp.status_code}: {safe_text}"
        except Exception as exc:
            safe_err = str(exc).replace(bot_token, "***")
            return False, f"Telegram error: {safe_err}"

    async def _send_json_post(
        self,
        client: httpx.AsyncClient,
        url: str,
        payload: Dict[str, Any],
    ) -> tuple[bool, str]:
        parsed = urlsplit(str(url or "").strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False, "Webhook error: Invalid webhook URL scheme (must start with http:// or https://)"
        try:
            resp = await client.post(url, json=payload)
            if 200 <= resp.status_code < 300:
                return True, f"Webhook HTTP {resp.status_code}"
            safe_text = self._scrub_url_secrets(resp.text[:160], url)
            return False, f"Webhook HTTP {resp.status_code}: {safe_text}"
        except Exception as exc:
            safe_err = self._scrub_url_secrets(str(exc), url)
            return False, f"Webhook error: {safe_err}"
