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

import ipaddress
import re
import socket
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

import httpx

from app.database import RadarDatabase
from data.market_data import THAILAND_TZ

_BLOCKED_HOSTS = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
        "0.0.0.0",
        "broadcasthost",
    }
)
_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")
_SAFE_TG_TOKEN_RE = re.compile(r"^[A-Za-z0-9:_-]{8,180}$")


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_webhook_url(url: str, *, resolve_dns: bool = False) -> Tuple[bool, str]:
    """
    Validate webhook URL scheme and block SSRF targets (loopback, RFC1918 private,
    link-local / cloud metadata 169.254.169.254, IPv6 ULA/link-local, .local/.internal,
    obfuscated numeric/octal/hex IPv4, and userinfo credential injection).
    """
    raw = str(url or "").strip()
    if not raw:
        return False, "Webhook URL must not be empty"

    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "Invalid webhook URL scheme (must start with http:// or https://)"

    if parsed.username is not None or parsed.password is not None:
        return False, "Webhook URL must not contain embedded userinfo credentials"

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        return False, "Invalid webhook hostname"

    if host in _BLOCKED_HOSTS or host.endswith(_BLOCKED_SUFFIXES):
        return False, "Blocked private/internal webhook target (SSRF protection)"

    # Standard IPv4 / IPv6 literal check
    try:
        ip_lit = ipaddress.ip_address(host)
        if _is_blocked_ip(ip_lit):
            return False, "Blocked private/internal webhook target (SSRF protection)"
        return True, ""
    except ValueError:
        pass

    # Catch obfuscated IPv4 literals (e.g. 2130706433, 0x7f000001, 0177.0.0.1)
    try:
        packed = socket.inet_aton(host)
        ip_obf = ipaddress.IPv4Address(packed)
        if _is_blocked_ip(ip_obf):
            return False, "Blocked private/internal webhook target (SSRF protection)"
        return True, ""
    except OSError:
        pass

    if resolve_dns:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            for _fam, _stype, _proto, _canon, sockaddr in infos:
                addr_str = str(sockaddr[0]).split("%")[0]
                try:
                    resolved_ip = ipaddress.ip_address(addr_str)
                except ValueError:
                    continue
                if _is_blocked_ip(resolved_ip):
                    return False, "Blocked private/internal webhook target (SSRF protection)"
        except OSError:
            # Unresolvable domain will fail safely inside httpx without touching internal IPs
            pass

    return True, ""


def validate_telegram_bot_token(token: str) -> Tuple[bool, str]:
    raw = str(token or "").strip()
    if not raw:
        return True, ""
    if not _SAFE_TG_TOKEN_RE.match(raw):
        return False, "Invalid Telegram bot token format (contains disallowed characters)"
    return True, ""


def build_rich_alert_payloads(signal: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build standardized Telegram, Discord Embed, and Generic JSON Webhook
    payloads for any scanned coin signal.
    """
    sym = str(signal.get("symbol", "BTC")).upper()
    quote = str(signal.get("quote_currency", "USDT")).upper()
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

    ccy = "฿" if quote == "THB" else "$"
    if price < 0.001:
        price_str = f"{ccy}{price:,.8f}"
    elif price < 0.01:
        price_str = f"{ccy}{price:,.6f}"
    elif price < 10:
        price_str = f"{ccy}{price:,.4f}"
    else:
        price_str = f"{ccy}{price:,.2f}"
    is_bull = verdict in ("STRONG BUY", "BUY WATCH")
    embed_color = 0x10B981 if verdict == "STRONG BUY" else (0x1E40AF if verdict == "BUY WATCH" else (0xB91C1C if verdict == "STRONG SELL" else 0xB45309))
    trigger_line = " · ".join(triggers) if triggers else "CDC Action Zone"

    summary_text = (
        f"{sym}/{quote} [{tf}] {verdict} ({score:.1f}/100) — "
        f"CDC {zone} | RSI {rsi:.1f} | Vol {vol_ratio:.2f}x | {price_str}"
    )

    telegram_text = (
        f"<b>StupidBot Radar — {sym}/{quote} ({tf})</b>\n"
        f"สัญญาณ: <b>{verdict}</b> ({verdict_th})\n"
        f"ราคา: {price_str} | Score: {score:.1f}/100\n"
        f"CDC: {zone} | EMA200: {'เหนือเส้น' if above_ema200 else 'ใต้เส้น'}\n"
        f"RSI(14): {rsi:.1f} | Vol: {vol_ratio:.2f}x SMA20\n"
        f"เงื่อนไข: {trigger_line}\n"
        f"{now_th} · Not Financial Advice"
    )

    discord_payload = {
        "username": "StupidBot Radar",
        "embeds": [
            {
                "title": f"{sym}/{quote} [{tf}] — {verdict}",
                "description": f"**{verdict_th}**\nเงื่อนไข: `{trigger_line}`",
                "color": embed_color,
                "fields": [
                    {"name": "ราคา", "value": price_str, "inline": True},
                    {"name": "Radar Score", "value": f"**{score:.1f} / 100**", "inline": True},
                    {"name": "CDC Zone", "value": zone, "inline": True},
                    {"name": "RSI (14)", "value": f"{rsi:.1f}", "inline": True},
                    {"name": "Volume", "value": f"{vol_ratio:.2f}x SMA20", "inline": True},
                    {"name": "EMA 200", "value": "Above" if above_ema200 else "Below", "inline": True},
                ],
                "footer": {"text": f"StupidBot Radar v1.1.0 (@nutthawut10) · {now_th}"},
            }
        ],
    }

    generic_webhook_payload = {
        "source": "StupidBot Radar v1.1.0",
        "timestamp_ict": now_th,
        "symbol": sym,
        "pair": f"{sym}/{quote}",
        "quote_currency": quote,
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
            async with httpx.AsyncClient(timeout=self.timeout_sec, follow_redirects=False) as client:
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
        ok_tok, tok_err = validate_telegram_bot_token(bot_token)
        if not ok_tok:
            return False, f"Telegram error: {tok_err}"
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
        ok_url, url_err = validate_webhook_url(url, resolve_dns=True)
        if not ok_url:
            return False, f"Webhook error: {url_err}"
        try:
            resp = await client.post(url, json=payload)
            if 200 <= resp.status_code < 300:
                return True, f"Webhook HTTP {resp.status_code}"
            safe_text = self._scrub_url_secrets(resp.text[:160], url)
            return False, f"Webhook HTTP {resp.status_code}: {safe_text}"
        except Exception as exc:
            safe_err = self._scrub_url_secrets(str(exc), url)
            return False, f"Webhook error: {safe_err}"
