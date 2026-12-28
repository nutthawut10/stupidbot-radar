"""
StupidBot Radar (v1.1.0) — Universal Windows 10/11 PyInstaller Release Builder.

Builds BOTH official Windows distribution formats cleanly on Drive D
(`D:\\stupidbot-render\\exe_build\\radar\\` — NEVER Drive C!):
  1. Single-file executable (`--onefile`, `--noupx`):
       dist\\StupidBot_Radar_v1.1.0.exe
  2. Portable folder ZIP (`--onedir`, `--noupx`, zero %TEMP% extraction,
     fastest launch & lowest Windows Defender false-positive rate!):
       dist\\StupidBot_Radar_v1.1.0_Portable_Win64.zip  (includes README_WINDOWS.txt)
  3. Cryptographic verification manifest:
       dist\\SHA256SUMS.txt

Usage:
  python build_exe.py                        # Build both .exe + Portable .zip
  python build_exe.py --mode onefile         # Build only single-file .exe
  python build_exe.py --mode onedir          # Build only Portable .zip
  python build_exe.py --out-dir D:\\custom   # Override output root directory
  python build_exe.py --dry-run              # Print commands without building
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import List, Optional

APP_VERSION = "1.1.0"
APP_BASENAME = f"StupidBot_Radar_v{APP_VERSION}"
PORTABLE_DIRNAME = f"{APP_BASENAME}_Portable"
PORTABLE_ZIPNAME = f"{APP_BASENAME}_Portable_Win64.zip"
DEFAULT_BUILD_ROOT = Path(r"D:\stupidbot-render\exe_build\radar")
REPO_ROOT = Path(os.path.abspath(__file__)).parent

HIDDEN_IMPORTS: List[str] = [
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.protocols.websockets.wsproto_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "fastapi",
    "starlette",
    "starlette.staticfiles",
    "starlette.responses",
    "pydantic",
    "pydantic_core",
    "httpx",
    "httpcore",
    "h11",
    "anyio",
    "anyio._backends._asyncio",
    "certifi",
    "sqlite3",
    "dotenv",
    "numpy",
    "websockets",
    "encodings",
    "encodings.utf_8",
    "encodings.cp874",
    "encodings.cp1252",
    "app.main",
    "app.database",
    "app.models",
    "data.market_data",
    "engine.indicators",
    "engine.scanner",
    "engine.backtester",
    "engine.notifier",
    "exchanges.market_feed",
]

README_WINDOWS_TXT = f"""========================================================================
  StupidBot Radar v{APP_VERSION} — Portable Win64 Edition
  Multi-Coin Crypto Technical Signal Scanner & 180-Day Backtest Studio
  MIT Open-Source by Nutthawut Meekla (Que) | Stupid Bot (@nutthawut10)
========================================================================

[วิธีใช้งาน / Quick Start]
1. แตกไฟล์ ZIP ทั้งโฟลเดอร์ไปไว้ในตำแหน่งที่เขียนไฟล์ได้ (เช่น Desktop หรือ D:\\Apps\\)
   Extract this entire ZIP folder to any writable location.
2. ดับเบิลคลิกไฟล์ `{APP_BASENAME}.exe`
   Double-click `{APP_BASENAME}.exe`.
3. โปรแกรมจะรันเซิร์ฟเวอร์เฉพาะในเครื่อง (`http://127.0.0.1:8000`) และเปิดหน้าเว็บให้อัตโนมัติ
   The local dashboard starts strictly on `127.0.0.1` (zero Windows Firewall popup)
   and opens automatically in your browser.
4. การตั้งค่า Watchlist และประวัติแจ้งเตือนจะบันทึกในโฟลเดอร์ `data\\radar.db` ข้างไฟล์ .exe
   Settings, watchlists, and alert logs persist locally in `data\\radar.db`.

[ตัวเลือกเสริมผ่าน Command Line / Optional CLI Flags]
  {APP_BASENAME}.exe --port 8005
  {APP_BASENAME}.exe --no-browser

[ทำไม Portable ZIP จึงแนะนำ? / Why Portable ZIP?]
- ไม่ต้องแตกไฟล์ชั่วคราวลง %TEMP% -> เปิดโปรแกรมเร็วกว่ามาก
- ลดโอกาสแจ้งเตือน False Positive จากแอนตี้ไวรัส (ไม่มี self-extracting unpacker)
- ปลอดภัย 100% — ไม่ใช้ Trading API Key (อ่านเฉพาะ Public OHLCV API)

[Windows SmartScreen Notice]
ไฟล์ Open-Source ที่ยังไม่ได้ซื้อใบรับรอง EV Code Signing อาจแสดงหน้าต่าง
"Windows protected your PC" ในครั้งแรก:
  -> กด "More info" (ข้อมูลเพิ่มเติม) -> กด "Run anyway" (เรียกใช้ต่อไป)
สามารถตรวจสอบค่า SHA-256 ได้ด้วยคำสั่ง:
  certutil -hashfile {APP_BASENAME}.exe SHA256

GitHub : https://github.com/nutthawut10/stupidbot-radar
YouTube: https://www.youtube.com/@nutthawut10
License: MIT (Education & Quantitative Research Only — Not Financial Advice)
"""


def build_pyinstaller_cmd(
    mode: str,
    out_root: Path,
    repo_root: Path = REPO_ROOT,
) -> List[str]:
    """Construct the hardened PyInstaller command for either 'onefile' or 'onedir'."""
    if mode not in ("onefile", "onedir"):
        raise ValueError(f"Unsupported build mode: {mode}")

    dist_dir = out_root / "dist"
    work_dir = out_root / "work" / mode
    spec_dir = out_root / "spec" / mode

    icon_path = repo_root / "brand" / "stupidbot-logo.ico"
    manifest_path = repo_root / "app.manifest"
    version_path = repo_root / "version_info.txt"
    launcher_path = repo_root / "launcher.py"

    sep = ";" if os.name == "nt" else ":"
    exe_name = APP_BASENAME if mode == "onefile" else PORTABLE_DIRNAME

    cmd: List[str] = [
        sys.executable,
        "-m",
        "PyInstaller",
        f"--{mode}",
        "--console",
        "--clean",
        "--noconfirm",
        "--noupx",
        "--name",
        exe_name,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--paths",
        str(repo_root),
        "--add-data",
        f"{repo_root / 'static'}{sep}static",
        "--add-data",
        f"{repo_root / 'brand'}{sep}brand",
        "--collect-data",
        "certifi",
    ]

    if icon_path.exists():
        cmd.extend(["--icon", str(icon_path)])
    if manifest_path.exists():
        cmd.extend(["--manifest", str(manifest_path)])
    if version_path.exists():
        cmd.extend(["--version-file", str(version_path)])

    for mod in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", mod])

    cmd.append(str(launcher_path))
    return cmd


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def package_portable_zip(portable_dir: Path, zip_path: Path) -> Path:
    """
    Finalize Portable folder (rename inner exe cleanly to StupidBot_Radar_v1.1.0.exe,
    write README_WINDOWS.txt, and compress into StupidBot_Radar_v1.1.0_Portable_Win64.zip).
    """
    inner_default_exe = portable_dir / f"{PORTABLE_DIRNAME}.exe"
    inner_clean_exe = portable_dir / f"{APP_BASENAME}.exe"
    if inner_default_exe.exists() and not inner_clean_exe.exists():
        inner_default_exe.rename(inner_clean_exe)

    readme_path = portable_dir / "README_WINDOWS.txt"
    readme_path.write_text(README_WINDOWS_TXT, encoding="utf-8")

    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(portable_dir.rglob("*")):
            if file_path.is_file():
                arcname = Path(PORTABLE_DIRNAME) / file_path.relative_to(portable_dir)
                zf.write(file_path, arcname.as_posix())

    return zip_path


def write_sha256_manifest(dist_dir: Path, artifacts: List[Path]) -> Path:
    manifest = dist_dir / "SHA256SUMS.txt"
    lines = []
    for art in artifacts:
        if art.exists():
            lines.append(f"{sha256_file(art)}  {art.name}")
    manifest.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return manifest


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=f"Build StupidBot Radar v{APP_VERSION} Windows .exe + Portable .zip"
    )
    parser.add_argument(
        "--mode",
        choices=("both", "onefile", "onedir"),
        default="both",
        help="Build target(s): both (default), onefile (.exe), or onedir (Portable .zip)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_BUILD_ROOT,
        help=f"Output build directory (default: {DEFAULT_BUILD_ROOT} — never Drive C!)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print resolved PyInstaller commands without executing them",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    out_root: Path = args.out_dir
    dist_dir = out_root / "dist"

    modes = ["onefile", "onedir"] if args.mode == "both" else [args.mode]
    artifacts: List[Path] = []

    print(f"=== StupidBot Radar v{APP_VERSION} Universal Windows Build ===", flush=True)
    print(f"Repo Root : {REPO_ROOT}", flush=True)
    print(f"Build Root: {out_root}", flush=True)
    print(f"Targets   : {', '.join(modes)}", flush=True)

    if not args.dry_run:
        dist_dir.mkdir(parents=True, exist_ok=True)

    for mode in modes:
        cmd = build_pyinstaller_cmd(mode=mode, out_root=out_root, repo_root=REPO_ROOT)
        print(f"\n[{mode}] Command:\n  {' '.join(cmd)}", flush=True)
        if args.dry_run:
            continue

        # Clean stale portable directory before onedir rebuild
        if mode == "onedir":
            stale_dir = dist_dir / PORTABLE_DIRNAME
            if stale_dir.exists():
                shutil.rmtree(stale_dir)

        res = subprocess.run(cmd, cwd=str(REPO_ROOT), check=False)
        if res.returncode != 0:
            print(f"[ERROR] PyInstaller failed for mode={mode} (exit {res.returncode})", flush=True)
            return res.returncode

        if mode == "onefile":
            exe_path = dist_dir / f"{APP_BASENAME}.exe"
            if not exe_path.exists():
                print(f"[ERROR] Expected output missing: {exe_path}", flush=True)
                return 2
            artifacts.append(exe_path)
            print(f"[OK] Built onefile: {exe_path} ({exe_path.stat().st_size / (1024*1024):.1f} MB)", flush=True)

        elif mode == "onedir":
            portable_dir = dist_dir / PORTABLE_DIRNAME
            zip_path = dist_dir / PORTABLE_ZIPNAME
            package_portable_zip(portable_dir, zip_path)
            artifacts.append(zip_path)
            print(f"[OK] Built portable ZIP: {zip_path} ({zip_path.stat().st_size / (1024*1024):.1f} MB)", flush=True)

    if not args.dry_run and artifacts:
        sha_path = write_sha256_manifest(dist_dir, artifacts)
        print(f"\n[OK] Wrote SHA-256 manifest: {sha_path}", flush=True)
        print(sha_path.read_text(encoding="utf-8"), flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
