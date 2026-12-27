<p align="center">
  <img src="brand/logo-horizontal.svg" alt="StupidBot Radar v1.0" height="54" />
</p>

<h1 align="center">StupidBot Radar v1.0.0</h1>

<p align="center">
  Multi-Coin Crypto Technical Signal Scanner, Alert Studio &amp; 180-Day Backtest Lab<br/>
  MIT Open-Source · Standalone Windows <code>.exe</code> · Public Market Data (Zero Trading API Key)<br/>
  โดย <strong>ณัฐวุฒิ มีกล้า (Que)</strong> — ช่อง <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a>
</p>

<p align="center">
  <a href="#thai-guide">ภาษาไทย</a> &nbsp;·&nbsp;
  <a href="#english-guide">English</a> &nbsp;·&nbsp;
  <a href="https://youtu.be/1LaJXo6C8s8">YouTube Tutorial (EP.2)</a> &nbsp;·&nbsp;
  <a href="https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.0.0/StupidBotRadar.exe">Download StupidBotRadar.exe (v1.0.0)</a> &nbsp;·&nbsp;
  <a href="#screenshots">Screenshots</a>
</p>

---

<a id="thai-guide"></a>
## คู่มือภาษาไทย

**StupidBot Radar** เป็นเครื่องมือสแกนกราฟและแจ้งเตือนสัญญาณคริปโตแบบ Open-Source ที่รันบนเครื่องของคุณเอง (หรือ VPS) เพื่อติดตามตลาด 24 ชม. โดยไม่ต้องจ่ายรายเดือนและไม่ต้องเชื่อมต่อ Trading API Key

### ความสามารถหลัก
- **สแกนพร้อมกัน 24 คู่เหรียญ × 4 Timeframes (`15m`, `1h`, `4h`, `1d`)** อัปเดตผ่าน WebSocket
- **ปลอดภัย ไม่ต้องใช้ Trading API Key** — อ่านเฉพาะ Public OHLCV REST API จาก Binance, Bitkub (THB) และมี Offline Dataset สำรองในตัว
- **ตัวกรองสัญญาณ 4 ชั้น** — รวม CDC Action Zone V3 (6 โซนสี), EMA 50/200, Wilder RSI(14) + Divergence และ Volume Spike (`>= 1.8x SMA20`) เป็น Radar Score (`0–100`)
- **ห้องทดลอง Backtest 180 วัน (4,320 แท่ง 1h)** — เทียบ 4 กลยุทธ์ (หักค่าธรรมเนียม + Slippage `0.10%/ข้าง`) พร้อมกราฟ Interactive 5 แบบ (Apache ECharts 5 แบบ Offline-Ready)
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

**1. Windows Standalone `.exe` (ไม่ต้องติดตั้ง Python)**
1. ดาวน์โหลด [StupidBotRadar.exe (v1.0.0)](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.0.0/StupidBotRadar.exe)
2. ดับเบิลคลิกไฟล์เพื่อเปิดใช้งาน โปรแกรมจะรันเซิร์ฟเวอร์ในเครื่อง (พอร์ต `8000–8010`), สร้าง `data/radar.db` อัตโนมัติ และเปิดหน้า Dashboard ในเบราว์เซอร์
   - กรณี Windows SmartScreen แจ้งเตือนไฟล์ที่ไม่ได้เซ็นใบรับรอง กด `More info` -> `Run anyway` หรือคอมไพล์เองจาก Source Code

**2. Python Source Code หรือ Docker (Windows / macOS / Linux / VPS)**
```bash
git clone https://github.com/nutthawut10/stupidbot-radar.git
cd stupidbot-radar
pip install -r requirements.txt
python launcher.py
```

ตัวเลือก CLI และ Docker:
```bash
python launcher.py --host 127.0.0.1 --port 8000 --no-browser

docker build -t stupidbot-radar:1.0.0 .
docker run -d --name stupidbot-radar -p 8000:8000 -v $(pwd)/data:/app/data stupidbot-radar:1.0.0
```

### ตั้งค่าแจ้งเตือน (Telegram / Discord / Webhook)
ตั้งค่าทั้งหมดได้ในแท็บ **ตั้งค่า** ระบบเปิดโหมด **Dry-Run** ไว้เป็นค่าเริ่มต้นเพื่อให้ทดสอบดู JSON Payload ได้อย่างปลอดภัยก่อนส่งจริง:
- **Telegram Bot API:** สร้างบอทผ่าน `@BotFather` เพื่อรับ Bot Token และใช้ `@userinfobot` หา Chat ID
- **Discord Webhook:** สร้าง Webhook ใน `Server Settings -> Integrations -> Webhooks` แล้วคัดลอก URL มาวาง
- **Generic JSON Webhook:** ส่ง HTTP POST JSON ไปยัง n8n, Make หรือ Custom Endpoint ได้ทันที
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

**StupidBot Radar v1.0.0** is a free, MIT-licensed open-source **multi-coin crypto technical scanner, alert studio, and 180-day backtest lab** by **Nutthawut Meekla (Que)** ([Stupid Bot · @nutthawut10](https://www.youtube.com/@nutthawut10)).

### Key Features
- **Public Market Data Only (Zero Trading API Keys):** Pulls public OHLCV candles from Binance (USDT) and Bitkub (THB) using pooled async HTTP connections, with a deterministic 24-coin offline dataset fallback.
- **4-Layer Signal Engine:** Combines exact 6-zone **CDC Action Zone V3** (EMA 12/26), **EMA 50/200** macro trend filter, **Wilder's RSI(14) + Divergence**, and **Volume Spike Ratio (`>= 1.8x SMA20`)** into a `0–100` Composite Radar Score.
- **180-Day Backtest Lab (4,320 hourly bars):** Benchmarks 4 strategies side-by-side (`0.10%/side` fee + slippage) across 5 locally bundled Apache ECharts 5 visualizations (Equity Curve, Bar Benchmark, Signal Attribution Donut, Trigger Share Pie, and 7×24 UTC+7 Heatmap).
- **Local-First Web Studio:** Manage watchlists, thresholds, anti-spam cooldowns, and Telegram / Discord / Generic JSON Webhooks directly from the browser. Everything persists locally in `data/radar.db` with 1-click UTF-8 CSV export and Dry-Run preview.

### Quick Start
- **Windows `.exe` (No Python required):** Download [StupidBotRadar.exe (v1.0.0)](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.0.0/StupidBotRadar.exe) and double-click to launch.
- **Python Source:**
  ```bash
  git clone https://github.com/nutthawut10/stupidbot-radar.git
  cd stupidbot-radar
  pip install -r requirements.txt
  python launcher.py
  ```
- **Docker:**
  ```bash
  docker build -t stupidbot-radar:1.0.0 .
  docker run -d --name stupidbot-radar -p 8000:8000 -v $(pwd)/data:/app/data stupidbot-radar:1.0.0
  ```

### REST API & WebSocket Endpoints

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/` | `GET` | 5-Tab Web Dashboard |
| `/api/health` | `GET` | Health status, ICT timestamp, DB path & scanner state |
| `/api/scan?timeframe=1h` | `GET` | Scan enabled watchlist coins (`15m`, `1h`, `4h`, `1d`) |
| `/api/coin/{symbol}` | `GET` | OHLCV + CDC V3 + EMA 12/26/50/200 + RSI + Volume series |
| `/api/backtest` | `GET`/`POST` | 180-day 4-strategy backtest with filter overrides |
| `/api/analytics?symbol=BTC` | `GET` | 5-chart analytics bundle + Top-6 coin benchmark |
| `/api/alerts` & `/api/alerts/export.csv` | `GET` | Query SQLite alert log & download UTF-8 CSV |
| `/api/watchlist` & `/api/settings` | `GET`/`PUT` | Manage watchlist, indicator thresholds & alert channels |
| `/api/notify/test` | `POST` | Trigger dry-run or live test notification & preview payload |
| `/api/scanner/start\|stop\|tick\|status` | `POST`/`GET` | Control background 24/7 auto-scanner |
| `/ws/radar` | `WS` | Live scan update & alert push stream |

### Automated Tests

```bash
python -m pytest -v
```
Verifies CDC 6-zone math, Wilder's RSI & divergence, volume spike edge cases, accurate timeframe-scaled 24h change, pooled feed circuit breaker & THB/USDT currency handling, 180-day backtest & 7×24 heatmap shape, SQLite persistence, cooldowns, frozen PyInstaller paths, REST/WebSocket routes, CSV formula safety, secret masking/scrubbing, and locally bundled fonts & ECharts assets (**25 passed**).

### Security & Disclaimer
- **Zero Exchange Credentials:** StupidBot Radar reads public market data only. Notification tokens stay locally inside `data/radar.db` (excluded via `.gitignore`) and are masked in API responses and error logs.
- **Not Financial Advice:** Licensed under the [MIT License](LICENSE) for educational and quantitative research purposes only. Past backtest performance does not guarantee future results.

---

<p align="center">
  Built by <strong>Nutthawut Meekla (Que)</strong> · <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a> · <a href="https://youtu.be/1LaJXo6C8s8">Watch Tutorial</a>
</p>
