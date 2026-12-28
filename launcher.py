"""
StupidBot Radar (v1.1.0) — Standalone & Source Auto-Open Launcher.

Starts the embedded FastAPI + Uvicorn server strictly on 127.0.0.1 (port 8000,
or the next free port in 8000-8010), waits until /api/health responds 200 OK,
and opens the Clean & Bright Web Dashboard automatically in the user's browser.

Supports both:
  - Standalone Windows executable (`StupidBot_Radar_v1.1.0.exe` / Portable ZIP)
  - Standard Python source execution (`python launcher.py`)
"""

from __future__ import annotations

import argparse
import ctypes
import multiprocessing
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from typing import Optional

APP_VERSION = "1.1.0"
LOOPBACK_HOST = "127.0.0.1"


def _configure_ssl_certs() -> Optional[str]:
    """
    Pin SSL_CERT_FILE and REQUESTS_CA_BUNDLE to certifi's CA bundle so HTTPS
    calls to Binance / Bitkub / Telegram / Discord work cleanly on fresh
    Windows 10/11 installations (both frozen .exe and Python source).
    """
    try:
        import certifi

        ca_path = certifi.where()
        if ca_path and os.path.exists(ca_path):
            os.environ.setdefault("SSL_CERT_FILE", ca_path)
            os.environ.setdefault("REQUESTS_CA_BUNDLE", ca_path)
            return ca_path
    except Exception:
        pass
    return None


def _configure_console_utf8() -> None:
    """
    Prevent UnicodeEncodeError on legacy Windows consoles (CP874/CP1252) and
    safely guard None stdio handles (e.g., pythonw or windowed launches).
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _set_windows_console_title(title: str) -> None:
    """Set a friendly Windows console title bar safely."""
    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except Exception:
            pass


def _enforce_safe_bind_host(requested_host: str) -> str:
    """
    Bind strictly to 127.0.0.1 on desktop to prevent Windows Defender Firewall
    popups and unauthorized LAN exposure. External binding (e.g., 0.0.0.0 in
    Docker) is permitted only when STUPIDBOT_ALLOW_EXTERNAL_BIND=1 is set.
    """
    host = (requested_host or LOOPBACK_HOST).strip()
    if host in ("127.0.0.1", "localhost"):
        return LOOPBACK_HOST
    allow_ext = os.environ.get("STUPIDBOT_ALLOW_EXTERNAL_BIND", "").lower() in (
        "1",
        "true",
        "yes",
    )
    if allow_ext:
        return host
    return LOOPBACK_HOST


# Configure SSL certificates early before any HTTP client is imported
_configure_ssl_certs()

from dotenv import load_dotenv  # noqa: E402
import uvicorn  # noqa: E402

from app.database import BUNDLE_DIR, DEFAULT_DB_PATH, ENV_FILE_PATH, RUNTIME_DIR  # noqa: E402


def _is_port_available(host: str, port: int) -> bool:
    """
    Return True if TCP (host, port) can be bound cleanly without colliding with
    an existing listener. Uses SO_EXCLUSIVEADDRUSE on Windows to prevent false
    positives caused by Windows SO_REUSEADDR semantics.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if sys.platform == "win32":
            excl = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
            if excl is not None:
                try:
                    sock.setsockopt(socket.SOL_SOCKET, excl, 1)
                except OSError:
                    pass
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def pick_available_port(
    host: str, preferred_port: int = 8000, fallback_end: int = 8010
) -> int:
    """Pick preferred_port if free; otherwise scan up to max(fallback_end, preferred+10)."""
    if _is_port_available(host, preferred_port):
        return preferred_port

    scan_start = preferred_port + 1
    scan_end = max(fallback_end, preferred_port + 10)
    for candidate in range(scan_start, scan_end + 1):
        if _is_port_available(host, candidate):
            return candidate

    raise RuntimeError(
        f"No free port available on {host} in range {preferred_port}-{scan_end}."
    )


def _open_browser_when_ready(
    url: str, health_url: str, timeout_sec: float = 25.0
) -> None:
    """Poll /api/health in a background thread and open browser as soon as server is live."""
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    time.sleep(0.2)
                    webbrowser.open(url)
                    return
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.25)


def _print_banner(host: str, port: int, open_browser: bool) -> None:
    mode_label = (
        "Standalone Windows .exe"
        if getattr(sys, "frozen", False)
        else "Python Source Mode"
    )
    url = f"http://{host}:{port}"
    print("=" * 68, flush=True)
    print(f"  StupidBot Radar v{APP_VERSION} — Starting...", flush=True)
    print("  Multi-Coin Crypto Signal Scanner & Alert Studio | MIT Open Source", flush=True)
    print("  By Stupid Bot Channel (@nutthawut10)", flush=True)
    print("=" * 68, flush=True)
    print(f"  Mode       : {mode_label}", flush=True)
    print(f"  Dashboard  : {url}", flush=True)
    print(f"  Data File  : {DEFAULT_DB_PATH}", flush=True)
    print(f"  Env File   : {ENV_FILE_PATH}", flush=True)
    if getattr(sys, "frozen", False):
        print(f"  App Folder : {RUNTIME_DIR}", flush=True)
        print(f"  Assets Dir : {BUNDLE_DIR}", flush=True)
    if open_browser:
        print("  Browser    : Opening automatically once server is ready...", flush=True)
    else:
        print("  Browser    : Disabled (--no-browser)", flush=True)
    print("-" * 68, flush=True)
    print("  Zero Trading API Key Required! 100% Safe Public Market Scanning.", flush=True)
    print("  Press CTRL+C (or close this window) to stop StupidBot Radar.", flush=True)
    print("=" * 68, flush=True)


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="StupidBot_Radar",
        description=f"StupidBot Radar v{APP_VERSION} — Multi-Coin Crypto Technical Scanner Launcher",
    )
    parser.add_argument(
        "--host",
        default=LOOPBACK_HOST,
        help="Host interface to bind (strictly 127.0.0.1 on desktop to avoid Firewall popups)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Preferred TCP port (default: 8000; auto-fallback 8001-8010 if busy)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the web browser on startup",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    _configure_console_utf8()
    _configure_ssl_certs()
    if ENV_FILE_PATH.exists():
        load_dotenv(ENV_FILE_PATH, override=False)

    args = parse_args(argv)
    bind_host = _enforce_safe_bind_host(args.host)
    if bind_host != args.host:
        print(
            f"[Security] Overriding host '{args.host}' -> '{bind_host}' (set STUPIDBOT_ALLOW_EXTERNAL_BIND=1 for Docker).",
            flush=True,
        )

    port = pick_available_port(bind_host, preferred_port=args.port, fallback_end=8010)
    if port != args.port:
        print(
            f"[Notice] Port {args.port} is busy — automatically switching to port {port}.",
            flush=True,
        )

    url_host = LOOPBACK_HOST if bind_host == "0.0.0.0" else bind_host
    url = f"http://{url_host}:{port}"
    health_url = f"{url}/api/health"
    open_browser = not args.no_browser

    _set_windows_console_title(f"StupidBot Radar v{APP_VERSION} — {url}")
    _print_banner(bind_host, port, open_browser=open_browser)

    # Direct app import guarantees clean PyInstaller resolution
    from app.main import app as fastapi_app

    if open_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(url, health_url),
            daemon=True,
        ).start()

    use_colors = bool(sys.stdout and hasattr(sys.stdout, "isatty") and sys.stdout.isatty())
    try:
        uvicorn.run(
            fastapi_app,
            host=bind_host,
            port=port,
            log_level="info",
            use_colors=use_colors,
        )
    except KeyboardInterrupt:
        print(
            "\n[StupidBot Radar] Shutdown requested. SQLite alert logs saved safely.",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    try:
        raise SystemExit(main())
    except Exception as exc:
        _configure_console_utf8()
        print(f"\n[StupidBot Radar Error] {exc}", flush=True)
        if getattr(sys, "frozen", False) and sys.stdin and sys.stdin.isatty():
            input("Press Enter to exit...")
        raise SystemExit(1)
