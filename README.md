<p align="center">
  <img src="brand/logo-horizontal.svg" alt="StupidBot Radar v1.1.0" height="54" />
</p>

<h1 align="center">StupidBot Radar v1.1.0</h1>

<p align="center">
  Multi-Coin Crypto Technical Signal Scanner, Alert Studio &amp; 180-Day Backtest Lab<br/>
  MIT Open-Source · Standalone Windows <code>.exe</code> &amp; Portable <code>.zip</code> · Public Market Data (Zero Trading API Key)<br/>
  โดย <strong>ณัฐวุฒิ มีกล้า (Que)</strong> — ช่อง <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a>
</p>

<p align="center">
  <a href="#thai-guide">ภาษาไทย</a> &nbsp;·&nbsp;
  <a href="#smartscreen-transparency">SmartScreen &amp; Security</a> &nbsp;·&nbsp;
  <a href="#english-guide">English</a> &nbsp;·&nbsp;
  <a href="https://youtu.be/1LaJXo6C8s8">YouTube Tutorial (EP.2)</a> &nbsp;·&nbsp;
  <a href="https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.1.0/StupidBot_Radar_v1.1.0_Portable_Win64.zip">Download Portable ZIP (v1.1.0)</a> &nbsp;·&nbsp;
  <a href="https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.1.0/StupidBot_Radar_v1.1.0.exe">Download .exe (v1.1.0)</a>
</p>

---

<a id="thai-guide"></a>
## คู่มือภาษาไทย

**StupidBot Radar v1.1.0** เป็นเครื่องมือสแกนกราฟและแจ้งเตือนสัญญาณคริปโตแบบ Open-Source ที่รันบนเครื่องของคุณเอง (หรือ VPS) เพื่อติดตามตลาด 24 ชม. โดยไม่ต้องจ่ายรายเดือนและไม่ต้องเชื่อมต่อ Trading API Key

### สิ่งที่อัปเกรดใน v1.1.0 (Production Class)
- **Data Labels ครบทุกกราฟ (All Charts Labeled):** แสดงตัวเลขจริงบนกราฟทุกแท็บทันทีโดยไม่ต้องชี้เมาส์ — `endLabel` ราคา/EMA200/ROI, `High`/`Low` และ `BUY`/`SELL` Callout, ป้าย Volume Spike (`2.5x`), ตัวเลข `%` บนทุกแท่ง Bar Benchmark, ชื่อหมวด + จำนวน + `%` + ตัวเลขสรุปกลางวง Donut, และตัวเลข Win-Rate แบบปรับสีหมึกอัตโนมัติ (ขาว/ดำ) ใน Heatmap 7×24
- **ยกระดับความปลอดภัย Backend & Live API:** ป้องกัน **SSRF Webhook** (บล็อก `localhost` / Private IP / Cloud Metadata), ป้องกัน `NaN`/`Infinity` คืนค่า `HTTP 422` สะอาด 100%, ป้องกัน CSV Formula Injection, รองรับ Mirror `data-api.binance.vision` อัตโนมัติ, ตรวจจับเหรียญที่หยุดเทรด/ค้างเก่า, และผูกเซิร์ฟเวอร์เฉพาะ **`127.0.0.1`** (ไม่ขึ้นหน้าต่าง Windows Firewall!)
- **แพ็กเกจ Windows 10/11 รุ่นสมบูรณ์:** รองรับทั้งไฟล์เดี่ยว `StupidBot_Radar_v1.1.0.exe` และ **`StupidBot_Radar_v1.1.0_Portable_Win64.zip`** (ไม่แตกไฟล์ลง `%TEMP%`, เปิดเร็วกว่า และลด AV False Positive) พร้อม `app.manifest` (DPI-Aware + `asInvoker` ไม่ถามสิทธิ์ Admin), `version_info.txt`, และใบรับรอง `certifi` SSL ในตัว

### ความสามารถหลัก
- **สแกนพร้อมกัน 24 คู่เหรียญ × 4 Timeframes (`15m`, `1h`, `4h`, `1d`)** อัปเดตผ่าน WebSocket
- **ปลอดภัย ไม่ต้องใช้ Trading API Key** — อ่านเฉพาะ Public OHLCV REST API จาก Binance, Bitkub (THB) และมี Offline Dataset สำรองในตัว
- **ตัวกรองสัญญาณ 4 ชั้น** — รวม CDC Action Zone V3 (6 โซนสี), EMA 50/200, Wilder RSI(14) + Divergence และ Volume Spike (`>= 1.8x SMA20`) เป็น Radar Score (`0–100`)
- **ห้องทดลอง Backtest 180 วัน (4,320 แท่ง 1h)** — เทียบ 4 กลยุทธ์ (หักค่าธรรมเนียม + Slippage `0.10%/ข้าง`) พร้อมกราฟ Interactive 5 แบบ (Apache ECharts 5 + ฟอนต์ Prompt 400–900 ในเครื่อง 100%)
- **จัดการทุกอย่างผ่านหน้าเว็บ** — ตั้งค่า Watchlist, พารามิเตอร์อินดิเคเตอร์, Cooldown, Telegram / Discord / Generic JSON Webhook และ Export ประวัติแจ้งเตือนเป็น CSV (เก็บลง `data/radar.db`)

### เกณฑ์สัญญาณ CDC Action Zone V3 + Multi-Confluence

อ้างอิงแนวคิด CDC Action Zone V3 (ชมรมโฉลกดอทคอม / Chaloke.com) โดยใช้ `Fast = EMA 12` และ `Slow = EMA 26`:

| โซน | เงื่อนไข | ความหมาย |
| :--- | :--- | :--- |
| **GREEN** | `Fast > Slow` และ `Close >= Fast` | ขาขึ้นเต็มตัว (แท่งเขียวแรก = Fresh Buy Flip) |
| **BLUE** | `Fast <= Slow` และ `Close > Slow` | เตรียมกลับตัวขึ้น ราคาตัดเหนือเส้นช้า |
| **AQUA** | `Fast > Slow` และ `Slow <= Close < Fast` | ย่อตัวในขาขึ้น |
| **YELLOW** | `Fast > Slow` และ `Close < Slow` | เตือนพักตัวลง โมเมนตัมเริ่มอ่อนแรง |
| **ORANGE** | `Fast <= Slow` และ `Fast < Close <= Slow` | รีบาวด์ระยะสั้นในขาลง |
| **RED** | `Fast <= Slow` และ `Close <= Fast` | ขาลงชัดเจน (แท่งแดงแรก = Fresh Sell Flip) |

**ระดับสัญญาณจาก Composite Radar Score (`0–100`):**
- `>= 75`: `STRONG BUY` · `60–74.9`: `BUY WATCH` · `40.1–59.9`: `NEUTRAL` · `25.1–40`: `SELL WATCH` · `<= 25`: `STRONG SELL`

### ผลทดสอบ Backtest 180 วัน (4,320 แท่ง 1h | ทุนเริ่มต้น $10,000 | ค่าธรรมเนียม 0.10%/ข้าง)

| เหรียญ (สภาพตลาด) | กลยุทธ์ | ไม้เทรด | Win Rate | Profit Factor | Sharpe | กรองหลอก | Max DD | ผลตอบแทน 180 วัน |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **BTC** (Trending Bull) | Raw EMA 12/26 Cross | 81 | 34.6% | 1.51 | 2.24 | 45.9% | 44.51% | +85.59% |
| **BTC** (Trending Bull) | CDC Action Zone Only | 146 | 32.9% | 1.45 | 2.36 | 0.0% | 33.91% | +83.53% |
| **BTC** (Trending Bull) | RSI 30/70 Mean Reversion | 38 | 57.9% | 1.42 | 2.27 | 83.7% | 26.28% | +41.90% |
| **BTC** (Trending Bull) | **StupidBot Radar Pro** | **44** | **38.6%** | **1.82** | **2.63** | **72.4%** | **27.83%** | **+71.53%** |
| **BNB** (Strong Breakout) | Raw EMA 12/26 Cross | 80 | 32.5% | 1.40 | 1.72 | 48.1% | 60.27% | +63.13% |
| **BNB** (Strong Breakout) | CDC Action Zone Only | 152 | 31.6% | 1.35 | 1.97 | 0.0% | 49.61% | +71.07% |
| **BNB** (Strong Breakout) | **StupidBot Radar Pro** | **36** | **44.4%** | **2.34** | **3.12** | **80.8%** | **29.27%** | **+102.43%** |
| **ETH** (Chop / Bear) | Raw EMA 12/26 Cross | 72 | 33.3% | 0.89 | -0.11 | 54.7% | 52.18% | -17.36% |
| **ETH** (Chop / Bear) | CDC Action Zone Only | 146 | 27.4% | 0.89 | -0.28 | 0.0% | 46.65% | -19.76% |
| **ETH** (Chop / Bear) | **StupidBot Radar Pro** | **37** | **35.1%** | **0.93** | **+0.01** | **77.4%** | **34.64%** | **-5.74%** |

### วิธีติดตั้งและใช้งาน

**1. Windows Portable ZIP (แนะนำ — เปิดเร็วที่สุด, ลดปัญหาแอนตี้ไวรัส)**
1. ดาวน์โหลด [StupidBot_Radar_v1.1.0_Portable_Win64.zip](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.1.0/StupidBot_Radar_v1.1.0_Portable_Win64.zip)
2. แตกไฟล์ ZIP ทั้งโฟลเดอร์ แล้วดับเบิลคลิก `StupidBot_Radar_v1.1.0.exe`
3. โปรแกรมจะรันเซิร์ฟเวอร์เฉพาะในเครื่อง (`http://127.0.0.1:8000`) และเปิดหน้า Dashboard ให้อัตโนมัติ (ไม่เด้ง Windows Firewall และไม่ถามสิทธิ์ Admin)

**2. Windows Standalone Single-File `.exe` (ไม่ต้องติดตั้ง Python)**
1. ดาวน์โหลด [StupidBot_Radar_v1.1.0.exe](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.1.0/StupidBot_Radar_v1.1.0.exe)
2. ดับเบิลคลิกไฟล์เพื่อเปิดใช้งาน (สร้าง `data/radar.db` ข้างไฟล์ `.exe` อัตโนมัติ)

**3. Python Source Code หรือ Docker (Windows / macOS / Linux / VPS)**
```bash
git clone https://github.com/nutthawut10/stupidbot-radar.git
cd stupidbot-radar
pip install -r requirements.txt
python launcher.py
```
หรือบน Windows สามารถดับเบิลคลิก `start.bat` ได้ทันที

ตัวเลือก CLI, Build เอง และ Docker:
```bash
python launcher.py --port 8000 --no-browser
python build_exe.py                        # สร้างทั้ง .exe และ Portable .zip ด้วยตัวเอง

docker build -t stupidbot-radar:1.1.0 .
docker run -d --name stupidbot-radar -p 8000:8000 -v $(pwd)/data:/app/data stupidbot-radar:1.1.0
```

---

<a id="smartscreen-transparency"></a>
## Windows SmartScreen & Security Transparency (ความโปร่งใสเรื่องความปลอดภัย)

### ภาษาไทย — ทำไม Windows SmartScreen จึงแจ้งเตือนไฟล์ `.exe` Open-Source?
**StupidBot Radar** เป็นซอฟต์แวร์ **MIT Open-Source ฟรี 100%** ที่ไม่ได้ซื้อใบรับรอง EV Code Signing เชิงพาณิชย์ (ซึ่งมีค่าใช้จ่ายหลายร้อยดอลลาร์ต่อปี) ดังนั้นเมื่อเปิดไฟล์ `.exe` ที่เพิ่งดาวน์โหลดเป็นครั้งแรก Microsoft Defender SmartScreen อาจแสดงหน้าต่างสีน้ำเงิน *"Windows protected your PC"* ซึ่งเป็นเรื่องปกติของไฟล์ Open-Source ที่ไม่ได้เซ็นใบรับรอง (Unsigned Binary)

**วิธีเปิดใช้งานอย่างปลอดภัยใน 2 ขั้นตอน:**
1. คลิกปุ่ม **`More info`** (ข้อมูลเพิ่มเติม)
2. คลิกปุ่ม **`Run anyway`** (เรียกใช้ต่อไป)

**ทางเลือกตรวจสอบความโปร่งใส 100%:**
- **ตรวจเช็คค่า SHA-256** เทียบกับไฟล์ `SHA256SUMS.txt` ในหน้า GitHub Release:
  ```powershell
  certutil -hashfile StupidBot_Radar_v1.1.0.exe SHA256
  certutil -hashfile StupidBot_Radar_v1.1.0_Portable_Win64.zip SHA256
  ```
- **เลือกใช้ Portable ZIP (`StupidBot_Radar_v1.1.0_Portable_Win64.zip`):** คอมไพล์แบบ `--onedir --noupx` ไม่มีการแตกไฟล์ชั่วคราวลง `%TEMP%` จึงเปิดไวกว่าและลดโอกาสแอนตี้ไวรัสแจ้งเตือนผิดพลาด (False Positive)
- **รันจาก Source Code โดยตรง (`start.bat` / `python launcher.py`):** ตรวจสอบโค้ด Python ทุกบรรทัดได้เองก่อนรัน หรือสั่ง `python build_exe.py` เพื่อคอมไพล์ `.exe` ด้วยเครื่องของคุณเอง
- **ผูกพอร์ตเฉพาะ `127.0.0.1` + ใช้ `asInvoker` Manifest:** ไม่ขอสิทธิ์ Administrator (Zero UAC) และไม่เปิดพอร์ตออกเครือข่าย (Zero Windows Firewall popup)

### English — Why Does Windows SmartScreen Warn on Unsigned Open-Source `.exe` Files?
**StupidBot Radar** is a 100% free **MIT Open-Source** project distributed without a paid commercial EV Code Signing certificate. On first launch of a newly released binary, Microsoft Defender SmartScreen may display *"Windows protected your PC"* simply because the executable is unsigned and has not yet built cloud download reputation.

**2-Step Unlock:**
1. Click **`More info`**
2. Click **`Run anyway`**

**Full Transparency & Verification Options:**
- **Verify SHA-256 Checksums** against `SHA256SUMS.txt` attached to every GitHub Release:
  ```powershell
  certutil -hashfile StupidBot_Radar_v1.1.0.exe SHA256
  certutil -hashfile StupidBot_Radar_v1.1.0_Portable_Win64.zip SHA256
  ```
- **Prefer the Portable ZIP (`StupidBot_Radar_v1.1.0_Portable_Win64.zip`):** Built with `--onedir --noupx` (no `%TEMP%` self-extraction stub), providing the fastest startup and lowest AV false-positive rate.
- **Run Directly from Source (`start.bat` / `python launcher.py`):** Audit every line of Python/JS source code directly, or compile your own binaries locally with `python build_exe.py`.
- **Least-Privilege Local-Only Architecture:** Runs strictly as standard user (`asInvoker` manifest, zero UAC prompt), binds strictly to `127.0.0.1` (zero Windows Firewall prompt), bundles `certifi` CA roots for clean Windows 10/11 TLS, and never asks for exchange trading API keys.

---

### ตั้งค่าแจ้งเตือน (Telegram / Discord / Webhook)
ตั้งค่าทั้งหมดได้ในแท็บ **ตั้งค่า** ระบบเปิดโหมด **Dry-Run** ไว้เป็นค่าเริ่มต้นเพื่อให้ทดสอบดู JSON Payload ได้อย่างปลอดภัยก่อนส่งจริง:
- **Telegram Bot API:** สร้างบอทผ่าน `@BotFather` เพื่อรับ Bot Token และใช้ `@userinfobot` หา Chat ID
- **Discord Webhook:** สร้าง Webhook ใน `Server Settings -> Integrations -> Webhooks` แล้วคัดลอก URL มาวาง
- **Generic JSON Webhook:** ส่ง HTTP POST JSON ไปยัง n8n, Make หรือ Custom Endpoint (มี SSRF Protection บล็อก Local/Private IP อัตโนมัติ)
- **ความปลอดภัย:** ข้อมูล Token/Webhook ถูกเก็บเฉพาะในเครื่อง (`data/radar.db`, ถูกยกเว้นใน `.gitignore`) และถูก Mask ทุกครั้งที่ส่งกลับผ่าน API หรือเมื่อเกิด HTTP Error

<a id="screenshots"></a>
### ภาพหน้าจอจริง (6 Screens)

**1. Live Multi-Coin Radar Scanner**
![01 Live Radar Scanner](docs/screenshots/01_live_radar_scanner.png)

**2. Coin Signal Inspector**
![02 Chart Inspector](docs/screenshots/02_chart_inspector.png)

**3. 180-Day Backtest Lab & 5-Chart Analytics**
![03 Backtest Analytics](docs/screenshots/03_backtest_analytics.png)

**4. SQLite Alert History & CSV Export**
![04 Alert History](docs/screenshots/04_alert_history.png)

**5. Settings, Alert Channels & Watchlist Manager**
![05 Settings & Alerts](docs/screenshots/05_settings_alerts.png)

**6. About & Risk Disclaimer**
![06 About Modal](docs/screenshots/06_about_modal.png)

### คอมมูนิตี้และคำเตือนความเสี่ยง
- **YouTube Tutorial (EP.2):** [https://youtu.be/1LaJXo6C8s8](https://youtu.be/1LaJXo6C8s8)
- **YouTube Channel:** [Stupid Bot (@nutthawut10)](https://www.youtube.com/@nutthawut10)
- **Not Financial Advice:** โปรแกรมจัดทำขึ้นเพื่อการศึกษาและวิจัยเชิงปริมาณเท่านั้น ผลการทดสอบย้อนหลังไม่การันตีผลตอบแทนในอนาคต โปรดบริหารความเสี่ยงด้วยตนเองเสมอ

---

<a id="english-guide"></a>
## English Guide

**StupidBot Radar v1.1.0** is a free, MIT-licensed open-source **multi-coin crypto technical scanner, alert studio, and 180-day backtest lab** by **Nutthawut Meekla (Que)** ([Stupid Bot · @nutthawut10](https://www.youtube.com/@nutthawut10)).

### Key Features (v1.1.0)
- **Public Market Data Only (Zero Trading API Keys):** Pulls public OHLCV candles from Binance (`api.binance.com` + automatic `data-api.binance.vision` mirror fallback) and Bitkub (THB) using pooled async HTTP connections, stale-pair filtering, and a deterministic 24-coin offline dataset fallback.
- **4-Layer Signal Engine:** Combines exact 6-zone **CDC Action Zone V3** (EMA 12/26), **EMA 50/200** macro trend filter, **Wilder's RSI(14) + Divergence**, and **Volume Spike Ratio (`>= 1.8x SMA20`)** into a `0–100` Composite Radar Score.
- **180-Day Backtest Lab (4,320 hourly bars) + Direct Data Labels on Every Chart:** Benchmarks 4 strategies side-by-side (`0.10%/side` fee + slippage) across locally bundled Apache ECharts 5 visualizations — every chart displays crisp, non-overlapping Prompt-font data labels (Price/EMA/ROI `endLabel`, High/Low & Buy/Sell callouts, Volume Spike ratios, Bar `%` labels, Donut center summary + category/count/`%`, and auto-contrast 7×24 UTC+7 Heatmap cells).
- **Hardened Local-First Web Studio:** Strict `127.0.0.1` loopback binding, SSRF webhook blocking, clean `HTTP 422` validation on `NaN`/`Infinity`, CSV formula neutralization, secret masking, and full `Prompt` 400–900 local fonts.

### Quick Start
- **Windows Portable ZIP (Recommended):** Download [StupidBot_Radar_v1.1.0_Portable_Win64.zip](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.1.0/StupidBot_Radar_v1.1.0_Portable_Win64.zip), extract, and double-click `StupidBot_Radar_v1.1.0.exe`.
- **Windows Single-File `.exe`:** Download [StupidBot_Radar_v1.1.0.exe](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.1.0/StupidBot_Radar_v1.1.0.exe) and double-click to launch.
- **Python Source:**
  ```bash
  git clone https://github.com/nutthawut10/stupidbot-radar.git
  cd stupidbot-radar
  pip install -r requirements.txt
  python launcher.py
  ```
- **Docker:**
  ```bash
  docker build -t stupidbot-radar:1.1.0 .
  docker run -d --name stupidbot-radar -p 8000:8000 -v $(pwd)/data:/app/data stupidbot-radar:1.1.0
  ```

### REST API & WebSocket Endpoints

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/` | `GET` | 5-Tab Web Dashboard (`v1.1.0`) |
| `/api/health` | `GET` | Health status, version `1.1.0`, ICT timestamp, DB path & scanner state |
| `/api/scan?timeframe=1h` | `GET` | Scan enabled watchlist coins (`15m`, `1h`, `4h`, `1d`) |
| `/api/coin/{symbol}` | `GET` | OHLCV + CDC V3 + EMA 12/26/50/200 + RSI + Volume series |
| `/api/backtest` | `GET`/`POST` | 180-day 4-strategy backtest with filter overrides (`allow_inf_nan=False`) |
| `/api/analytics?symbol=BTC` | `GET` | 5-chart analytics bundle + Top-6 coin benchmark |
| `/api/alerts` & `/api/alerts/export.csv` | `GET` | Query SQLite alert log & download formula-safe UTF-8 CSV |
| `/api/watchlist` & `/api/settings` | `GET`/`PUT` | Manage watchlist, indicator thresholds & SSRF-protected alert channels |
| `/api/notify/test` | `POST` | Trigger dry-run or live test notification & preview payload |
| `/api/scanner/start\|stop\|tick\|status` | `POST`/`GET` | Control background 24/7 auto-scanner |
| `/ws/radar` | `WS` | Live scan update & alert push stream |

### Automated Tests

```bash
python -m pytest -v
```
Verifies CDC 6-zone math, Wilder's RSI & divergence, volume spike & NaN-safe OHLCV handling, micro-cap PEPE precision, accurate timeframe-scaled 24h change, pooled feed circuit breaker & THB/USDT currency handling, 180-day backtest & 7×24 heatmap shape, SQLite persistence, cooldowns, frozen PyInstaller paths, strict `127.0.0.1` launcher & `certifi` SSL setup, REST/WebSocket routes, `NaN`/`Infinity` clean HTTP 422 handling, SSRF webhook blocking, CSV formula-injection neutralization, secret masking/scrubbing, packaging metadata (`app.manifest`, `version_info.txt`, `build_exe.py`), and all locally bundled Prompt 400–900 fonts & ECharts assets.

### Security & Disclaimer
- **Zero Exchange Credentials:** StupidBot Radar reads public market data only. Notification tokens stay locally inside `data/radar.db` (excluded via `.gitignore`), are masked in API responses and error logs, and webhook targets are guarded against SSRF.
- **Not Financial Advice:** Licensed under the [MIT License](LICENSE) for educational and quantitative research purposes only. Past backtest performance does not guarantee future results.

---

<p align="center">
  Built by <strong>Nutthawut Meekla (Que)</strong> · <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a> · <a href="https://youtu.be/1LaJXo6C8s8">Watch Tutorial</a>
</p>
