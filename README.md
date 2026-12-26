<p align="center">
  <img src="brand/logo-horizontal.svg" alt="StupidBot Radar v1.0.0" height="76" />
</p>

<h1 align="center">StupidBot Radar v1.0.0 — 24/7 Multi-Coin Crypto Signal Scanner &amp; Backtest Lab</h1>

<p align="center">
  <strong>บอทสแกนกราฟ &amp; แจ้งเตือนสัญญาณคริปโต 24 ชม. ฟรี! (CDC Action Zone V3 + RSI Divergence + Volume Spike + EMA 200)</strong><br/>
  <em>100% Free Open-Source (MIT) • Standalone Windows <code>.exe</code> • Zero Trading API Key Required</em><br/>
  สร้างโดย <strong>ณัฐวุฒิ มีกล้า (Que)</strong> — ช่อง YouTube <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a>
</p>

<p align="center">
  <a href="https://github.com/nutthawut10/stupidbot-radar/releases/tag/v1.0.0"><img src="https://img.shields.io/badge/Release-v1.0.0%20(.exe)-10B981?style=for-the-badge&logo=windows&logoColor=white" alt="Release v1.0.0 (.exe)" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-0EA5E9?style=for-the-badge" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Apache%20ECharts-5.5-AA344D?style=for-the-badge&logo=apacheecharts&logoColor=white" alt="Apache ECharts 5" />
  <a href="https://youtu.be/1LaJXo6C8s8"><img src="https://img.shields.io/badge/YouTube-Watch%20Full%20Tutorial-FF0000?style=for-the-badge&logo=youtube&logoColor=white" alt="Watch Full YouTube Tutorial" /></a>
</p>

<p align="center">
  <a href="#-ภาษาไทย-thai-guide"><strong>🇹🇭 ภาษาไทย</strong></a> &nbsp;|&nbsp;
  <a href="#-english-guide"><strong>🇬🇧 English</strong></a> &nbsp;|&nbsp;
  <a href="https://youtu.be/1LaJXo6C8s8"><strong>▶️ YouTube Tutorial (EP.2)</strong></a> &nbsp;|&nbsp;
  <a href="https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.0.0/StupidBotRadar.exe"><strong>⬇️ Download .exe</strong></a> &nbsp;|&nbsp;
  <a href="#-6-screen-visual-tour-ทัวร์หน้าจอจริงครบทั้ง-6-หน้า"><strong>📸 6-Screen Tour</strong></a>
</p>

<p align="center">
  <img src="docs/assets/radar_filter_hero.jpg" alt="StupidBot Radar Multi-Confluence Signal Filter Pipeline" width="880" />
</p>

---

<a id="-ภาษาไทย-thai-guide"></a>
# 🇹🇭 คู่มือภาษาไทย (Thai Guide)

## ทำไมต้อง StupidBot Radar v1.0.0?

สายเทรดคริปโตหลายคนเจอกับปัญหาเดิมๆ: เฝ้ากราฟ 24 ชม. ไม่ไหว เปิด TradingView หลายสิบหน้าต่างก็ต้องจ่ายรายเดือนแพงๆ หรือใช้บอทสูตรเดียวแล้วโดน **สัญญาณหลอก (False Signals / Dead-Cat Bounce)** กิน Stop Loss ซ้ำแล้วซ้ำเล่า

**StupidBot Radar v1.0.0** ถูกสร้างขึ้นเพื่อแก้ปัญหานี้แบบตรงจุดและแจกฟรี 100%:
- **สแกนพร้อมกัน Top 24 คู่เหรียญ × 4 Timeframes (`15m`, `1h`, `4h`, `1d`)** บนหน้าเว็บ Clean & Bright แบบ Real-Time ผ่าน WebSocket
- **ไม่ต้องใส่ Trading API Key แม้แต่ตัวเดียว (ปลอดภัย 100%)** — ดึงราคาจาก Public REST API ของ **Binance** → **Bitkub** → **Offline Multi-Regime Fallback**
- **ไม่ต้องแก้ไฟล์ `config.ini` ด้วย Notepad** — ตั้งค่า Watchlist, ค่าอินดิเคเตอร์, Cooldown, Telegram/Discord Webhook ผ่านหน้าเว็บและบันทึกลง SQLite (`data/radar.db`) อัตโนมัติ
- **พิสูจน์ตัวเลขจริงด้วยห้องทดลอง Backtest 180 วัน (4,320 แท่ง 1h)** พร้อมกราฟ Interactive Apache ECharts ครบทั้ง 5 แบบ

---

## 🧠 ทฤษฎีสัญญาณ: CDC Action Zone V3 + Multi-Confluence 4 ชั้น

หัวใจของ **StupidBot Radar Pro** คือการรวมระบบเทรนด์ระดับตำนานอย่าง **CDC Action Zone V3** (พัฒนาและเผยแพร่โดย **ชมรมโฉลกดอทคอม / Chaloke.com**) เข้ากับตัวกรองโมเมนตัม ปริมาณการซื้อขาย และเทรนด์ใหญ่ เพื่อคัดเฉพาะสัญญาณคุณภาพสูง:

### 1. CDC Action Zone V3 — ครบทั้ง 6 โซนสี (EMA 12 / EMA 26)
| โซนสี | เงื่อนไขคณิตศาสตร์ (`Fast = EMA 12`, `Slow = EMA 26`) | ความหมายและแนวทางอ่านสัญญาณ |
| :--- | :--- | :--- |
| 🟢 **GREEN** (เขียว) | `Fast > Slow` และ `Close >= Fast` | **ขาขึ้นเต็มตัว (Bullish Uptrend)** — แท่งเขียวแรกคือจุด `Fresh Buy Flip` |
| 🔵 **BLUE** (น้ำเงิน) | `Fast <= Slow` และ `Close > Slow` | **เตรียมกลับตัวขึ้น (Pre-Buy Reversal)** — ราคาเริ่มงัดเหนือเส้นช้า |
| 🩵 **AQUA** (ฟ้า) | `Fast > Slow` และ `Slow <= Close < Fast` | **ย่อตัวในขาขึ้น (Buy Pullback)** — จุดพักตัวเพื่อสะสมตามเทรนด์ |
| 🟡 **YELLOW** (เหลือง) | `Fast > Slow` และ `Close < Slow` | **เตือนพักตัวลง (Pre-Sell Warning)** — โมเมนตัมขาขึ้นเริ่มอ่อนแรง |
| 🟠 **ORANGE** (ส้ม) | `Fast <= Slow` และ `Fast < Close <= Slow` | **รีบาวด์ในขาลง (Bear Pullback)** — ระวังกับดักเด้งสั้นเพื่อลงต่อ |
| 🔴 **RED** (แดง) | `Fast <= Slow` และ `Close <= Fast` | **ขาลงชัดเจน (Bearish Downtrend)** — แท่งแดงแรกคือจุด `Fresh Sell Flip` |

### 2. ตัวกรอง Multi-Confluence อีก 3 ชั้น + Composite Radar Score (`0–100`)
1. **🛡️ Macro Trend Filter (`EMA 50` & `EMA 200`):** กรอง Dead-Cat Bounce ในตลาดขาลง — สัญญาณซื้อจะแข็งแกร่งที่สุดเมื่อราคาปิดยืนเหนือ `EMA 200` และ `EMA 50 > EMA 200`
2. **📊 Wilder's RSI (14) + Automatic Divergence:** ตรวจจับเขต Oversold (`<= 30`), Overbought (`>= 70`) และตรวจหา **Bullish / Bearish RSI Divergence** อัตโนมัติ (เช่น ราคาทำจุดต่ำใหม่แต่ RSI ยกฐาน)
3. **⚡ Volume Spike Confirmation (`Volume / SMA20 >= 1.8x`):** ยืนยันแรงซื้อ/แรงขายสถาบันที่พุ่งทะลุค่าเฉลี่ย 20 แท่งอย่างน้อย `1.8 เท่า`
4. **🎯 Composite Radar Score (`0–100`):** สรุปทุกปัจจัยเป็นคะแนนเดียวพร้อมคำตัดสินชัดเจน:
   - `>= 75`: **🟢 STRONG BUY** (*ซื้อแรง — สัญญาณครบ*)
   - `60 – 74.9`: **🔵 BUY WATCH** (*น่าจับตาซื้อ*)
   - `40.1 – 59.9`: **⚪ NEUTRAL** (*รอดูทิศทาง*)
   - `25.1 – 40`: **🟠 SELL WATCH** (*เฝ้าระวังขาย*)
   - `<= 25`: **🔴 STRONG SELL** (*ขายแรง — ระวังลงต่อ*)

---

## 📊 ผลทดสอบ Backtest 180 วันจริง (4,320 แท่ง 1h | หักค่าธรรมเนียม + Slippage 0.10%/ข้าง)

ตัวเลขจริงจาก `engine/backtester.py` ทุนเริ่มต้น `$10,000` (ทดสอบทั้งตลาดขาขึ้น **BTC, BNB** และตลาดไซด์เวย์/ขาลง **ETH** แบบไม่แต่งเลข):

| เหรียญ & สภาพตลาด | กลยุทธ์ (Strategy) | จำนวนไม้ | Win Rate | Profit Factor | Sharpe Ratio | กรองสัญญาณหลอก | Max Drawdown | ผลตอบแทนสุทธิ 180 วัน |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **BTC** *(Trending Bull)* | Raw EMA 12/26 Cross | 81 | 34.6% | 1.51 | 2.24 | 45.9% | 44.51% | +85.59% |
| **BTC** *(Trending Bull)* | CDC Action Zone Only | 146 | 32.9% | 1.45 | 2.36 | 0.0% *(ฐาน)* | 33.91% | +83.53% |
| **BTC** *(Trending Bull)* | RSI 30/70 Mean Reversion | 38 | 57.9% | 1.42 | 2.27 | 83.7% | 26.28% | +41.90% |
| **BTC** *(Trending Bull)* | **🏆 StupidBot Radar Pro** | **44** | **38.6%** | **1.82** | **2.63** | **72.4%** | **27.83%** | **+71.53%** |
| **BNB** *(Strong Breakout)* | Raw EMA 12/26 Cross | 80 | 32.5% | 1.40 | 1.72 | 48.1% | 60.27% | +63.13% |
| **BNB** *(Strong Breakout)* | CDC Action Zone Only | 152 | 31.6% | 1.35 | 1.97 | 0.0% *(ฐาน)* | 49.61% | +71.07% |
| **BNB** *(Strong Breakout)* | **🏆 StupidBot Radar Pro** | **36** | **44.4%** | **2.34** | **3.12** | **80.8%** | **29.27%** | **+102.43%** |
| **ETH** *(Chop / Bear Stress)* | Raw EMA 12/26 Cross | 72 | 33.3% | 0.89 | -0.11 | 54.7% | 52.18% | -17.36% |
| **ETH** *(Chop / Bear Stress)* | CDC Action Zone Only | 146 | 27.4% | 0.89 | -0.28 | 0.0% *(ฐาน)* | 46.65% | -19.76% |
| **ETH** *(Chop / Bear Stress)* | **🏆 StupidBot Radar Pro** | **37** | **35.1%** | **0.93** | **+0.01** | **77.4%** | **34.64%** | **-5.74%** |

> 💡 **ข้อสังเกตสำคัญ:** ในตลาดขาลง/แกว่งหลอกอย่าง **ETH** ตัวกรอง Multi-Confluence ของ `StupidBot Radar Pro` ช่วยตัดสัญญาณหลอกทิ้งได้ถึง **77.4%** และลดขาดทุนจาก `-19.76%` เหลือเพียง `-5.74%` ส่วนในตลาดที่มีเทรนด์อย่าง **BTC** และ **BNB** สามารถทำ **Profit Factor สูงสุด (1.82 / 2.34)** และ **Sharpe Ratio สูงสุด (2.63 / 3.12)** โดยลด Drawdown ลงอย่างชัดเจน!

---

## 🏗️ สถาปัตยกรรมระบบ (System Architecture)

```mermaid
flowchart LR
    subgraph Feeds["Public Market Feeds (Zero API Key)"]
        B["Binance Public REST"]
        K["Bitkub Public REST"]
        O["Offline 24-Coin Fallback"]
    end

    subgraph Core["StupidBot Radar Core (FastAPI + NumPy)"]
        F["exchanges/market_feed.py"]
        I["engine/indicators.py\nCDC V3 • RSI Div • Vol 1.8x • EMA200"]
        S["engine/scanner.py\n24 Coins × 4 TFs"]
        BT["engine/backtester.py\n180d 4-Strategy Lab"]
        DB[("SQLite WAL\ndata/radar.db")]
        N["engine/notifier.py\nCooldown + Dry-Run"]
    end

    subgraph Outputs["UI & Alert Channels"]
        UI["Clean & Bright Web UI\n5 Tabs + Apache ECharts 5"]
        WS["Live WebSocket /ws/radar"]
        TG["Telegram Bot API"]
        DC["Discord Rich Embed"]
        WH["Generic JSON Webhook"]
    end

    B --> F
    K --> F
    O --> F
    F --> S
    I --> S
    I --> BT
    S --> WS --> UI
    BT --> UI
    S --> N
    N --> DB
    UI <--> DB
    N --> TG
    N --> DC
    N --> WH
```

---

## 🚀 2 วิธีติดตั้งและใช้งาน (2 Ways to Run)

### วิธีที่ 1: Windows 1-Click `.exe` — แนะนำสำหรับมือใหม่ (ไม่ต้องลง Python!)
1. ดาวน์โหลดไฟล์ **`StupidBotRadar.exe`** จากหน้า Release อย่างเป็นทางการ:
   👉 **[Download StupidBotRadar.exe (v1.0.0)](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.0.0/StupidBotRadar.exe)**
2. วางไว้ในโฟลเดอร์ที่ต้องการแล้ว **ดับเบิลคลิก `StupidBotRadar.exe`**
3. โปรแกรมจะเริ่มเซิร์ฟเวอร์ FastAPI ในเครื่อง เลือกพอร์ตว่าง (`8000–8010`) สร้างฐานข้อมูล `data/radar.db` ข้างไฟล์ `.exe` และ **เปิดหน้า Dashboard บนเบราว์เซอร์ให้อัตโนมัติทันที**!
   - *(หาก Windows SmartScreen เตือนเพราะเป็นไฟล์ Open-Source ใหม่ที่ไม่ได้ซื้อใบรับรองแพงๆ ให้กด `More info` → `Run anyway` หรือตรวจสอบโค้ดและคอมไพล์เองจาก Source Code ได้เลยครับ)*

### วิธีที่ 2: รันจาก Python Source Code หรือ Docker (Windows / macOS / Linux / VPS 24 ชม.)

**แบบ Python Source:**
```bash
git clone https://github.com/nutthawut10/stupidbot-radar.git
cd stupidbot-radar
pip install -r requirements.txt
python launcher.py
```
หรือดับเบิลคลิก `start.bat` (Windows) / รัน `./start.sh` (macOS/Linux)

ตัวเลือก CLI ของ `launcher.py`:
```bash
python launcher.py --host 127.0.0.1 --port 8000 --no-browser
```

**แบบ Docker (เหมาะสำหรับเปิดทิ้งบน VPS 24 ชม.):**
```bash
docker build -t stupidbot-radar:1.0.0 .
docker run -d --name stupidbot-radar -p 8000:8000 -v $(pwd)/data:/app/data stupidbot-radar:1.0.0
```
จากนั้นเปิดเบราว์เซอร์ไปที่ `http://localhost:8000`

---

<a id="-6-screen-visual-tour-ทัวร์หน้าจอจริงครบทั้ง-6-หน้า"></a>
## 📸 6-Screen Visual Tour (ทัวร์หน้าจอจริงครบทั้ง 6 หน้า)

### 1. Live Multi-Coin Radar Scanner (เรดาร์สด 24 เหรียญ × 4 Timeframes)
สแกนพร้อมกันทั้ง 24 เหรียญ แสดง 6 การ์ด KPI สด, Sparkline 24 แท่ง, ป้ายสี CDC Action Zone 6 โซน, สถานะ EMA 200, RSI(14), Volume Spike Ratio, Radar Score และตัวกรองค้นหาแบบทันที

![01 Live Radar Scanner](docs/screenshots/01_live_radar_scanner.png)

### 2. Deep Coin Signal Inspector (เจาะกราฟ & ถอดรหัสสัญญาณรายเหรียญ)
กราฟ Multi-Panel Apache ECharts แบบโต้ตอบได้ ครบทั้งแท่งเทียนราคา, แถบสี CDC Action Zone, เส้น EMA 12 / 26 / 200, จุดซื้อ-ขาย (BUY/SELL), RSI(14) + Divergence และแท่ง Volume Breakout

![02 Chart Inspector](docs/screenshots/02_chart_inspector.png)

### 3. 180-Day Backtest Lab & 5-Chart Analytics (ห้องทดลอง Backtest 180 วัน)
สลับเปิด/ปิดตัวกรอง EMA 200 / Volume / RSI และเลื่อน Slider เกณฑ์ Volume Spike เพื่อเทียบ 4 กลยุทธ์แบบ Real-Time พร้อมกราฟ 5 แบบ: 180-Day Equity Curve, 4-Strategy Bar Benchmark, Donut Signal Attribution, Trigger Pie และ 7×24 Thailand Time Heatmap (UTC+7)

![03 Backtest Analytics](docs/screenshots/03_backtest_analytics.png)

### 4. SQLite Persistent Alert History (ประวัติแจ้งเตือน + Export CSV)
เก็บทุกสัญญาณลง SQLite (`data/radar.db`) ค้นหาตามชื่อเหรียญ/ประเภทสัญญาณ และกดปุ่ม **Export CSV** (รองรับภาษาไทย UTF-8 BOM เปิดใน Excel ได้ทันที)

![04 Alert History](docs/screenshots/04_alert_history.png)

### 5. Settings, Watchlist Manager & Multi-Channel Alerts (ตั้งค่า & แจ้งเตือน — ไม่ต้องแก้ `config.ini`)
ปรับ Timeframe, แหล่งข้อมูล Public API, รอบ Auto-Scan, เกณฑ์ RSI/Volume, Cooldown กันสแปม, เปิด/ปิดเหรียญใน Watchlist และทดสอบยิง Telegram / Discord / Generic Webhook พร้อมดูตัวอย่าง JSON Payload ในโหมด **Dry-Run Preview**

![05 Settings & Alerts](docs/screenshots/05_settings_alerts.png)

### 6. About StupidBot & Transparency Modal (เกี่ยวกับโปรเจกต์ & คำเตือนความเสี่ยง)
ข้อมูลเวอร์ชัน หลักการความปลอดภัย Zero API Key ลิงก์ Open-Source และคำเตือนความเสี่ยงอย่างตรงไปตรงมา

![06 About Modal](docs/screenshots/06_about_modal.png)

---

## 🔔 คู่มือตั้งค่าแจ้งเตือน Telegram / Discord / Webhook (ไม่ต้องพึ่ง Ngrok!)

ทุกการตั้งค่าทำผ่านแท็บ **⚙️ ตั้งค่า & แจ้งเตือน** บนหน้าเว็บได้ทันที (ระบบเปิด **Dry-Run Mode** เป็นค่าเริ่มต้นเพื่อให้คุณทดสอบอย่างปลอดภัยก่อนยิงจริง):

1. **✈️ Telegram Bot API:**
   - ทักหา `@BotFather` ใน Telegram → พิมพ์ `/newbot` → รับ **Bot Token**
   - หา **Chat ID** ของคุณหรือกลุ่มผ่าน `@userinfobot` หรือ `https://api.telegram.org/bot<TOKEN>/getUpdates`
   - นำไปวางในช่อง Telegram บนหน้าเว็บ → กด **🚀 ทดสอบส่งแจ้งเตือน** → เมื่อพร้อมใช้งานจริงให้ติ๊กปิด `Dry-Run Preview` แล้วกด **💾 บันทึกการตั้งค่าทั้งหมด**
2. **💬 Discord Rich Embed Webhook:**
   - ใน Discord Server → `Server Settings` → `Integrations` → `Webhooks` → `New Webhook` → คัดลอก **Webhook URL**
   - นำมาวางในช่อง Discord Webhook — ระบบจะส่งเป็นการ์ดสีสวยงามแยกสีตามสัญญาณ (`🟢 STRONG BUY`, `🔴 STRONG SELL`)
3. **🔗 Generic JSON Webhook (n8n / Make / Custom Bot):**
   - รองรับการยิง HTTP POST JSON Payload เข้า Endpoint ของคุณเพื่อต่อยอด Automation ได้ทันที
4. **🛡️ Cooldown Anti-Spam:** ตั้งค่าระยะห่าง (`0–240 นาที`, ค่าเริ่มต้น `30 นาที`) เพื่อไม่ให้บอทสแปมสัญญาณเดิมซ้ำๆ ในคู่เหรียญและ Timeframe เดิม

---

## 🔒 ทำไมถึงปลอดภัย 100%? (Zero Trading API Key Guarantee)

- **ไม่มีการขอ Exchange API Key หรือ Secret Key ใดๆ ทั้งสิ้น** — บอทไม่มีสิทธิ์ซื้อขาย โอนเหรียญ หรือเข้าถึงบัญชี Exchange ของคุณ
- ใช้เฉพาะ **Public Market Data Endpoints** (ราคาแท่งเทียน OHLCV สาธารณะ) ของ Binance และ Bitkub เท่านั้น
- ข้อมูลการตั้งค่าและ Token แจ้งเตือนถูกเก็บแบบ **Local-Only** ในไฟล์ `data/radar.db` บนเครื่องของคุณเอง (และถูกกันออกจาก Git ด้วย `.gitignore` รวมถึงมีระบบ Mask Token อัตโนมัติหากเกิด HTTP Error)

---

## 🧪 การรันชุดทดสอบอัตโนมัติ (`pytest`)

โปรเจกต์มาพร้อมชุดทดสอบครบทั้งสูตรคำนวณ CDC 6 โซน, Wilder's RSI + Divergence, Volume Spike Edge Cases, 24-Coin Scanner, 180-Day Backtester, SQLite Persistence, Alert Cooldown, PyInstaller Frozen Path, FastAPI REST API, Live WebSocket และ Token Scrubbing:

```bash
python -m pytest -v
```
*(ผลลัพธ์มาตรฐาน: **21 passed**)*

---

## 🤝 คอมมูนิตี้ Stupid Bot (Community & Updates)

- ▶️ **YouTube Channel:** [Stupid Bot (@nutthawut10)](https://www.youtube.com/@nutthawut10) — ติดตามซีรีส์สร้างบอทเทรด & เครื่องมือ Quant ฟรีทุก EP!
- 💬 **LINE OpenChat ("กลุ่มหนูทดลอง / สายเลือด Crypto"):** เข้าร่วมพูดคุย แชร์ไอเดีย ปรับสูตร และขอฟีเจอร์ใหม่ผ่านลิงก์ใต้คลิป YouTube ช่อง `@nutthawut10`
- ⭐ **GitHub Issues & Pull Requests:** หากชอบโปรเจกต์นี้ฝากกด **Star ⭐** บน GitHub เพื่อเป็นกำลังใจในการทำ EP.3 ต่อไปด้วยนะครับ!

---

## ⚠️ คำเตือนความเสี่ยง (Honest Disclaimer)

> *"บอทไม่ได้เก่งอะไร แค่เป็น **'บอทโง่'** ตามชื่อช่องที่มีวินัยและขยันเฝ้าตลาดให้ 24 ชม."*

โปรแกรม **StupidBot Radar** จัดทำขึ้นเพื่อการศึกษา วิจัยเชิงปริมาณ (Quantitative Research) และช่วยเฝ้าดูสัญญาณทางเทคนิคเท่านั้น **มิใช่คำแนะนำการลงทุน (Not Financial Advice)** ผลการทดสอบย้อนหลัง (Backtest) ไม่สามารถรับประกันผลตอบแทนในอนาคต ตลาดคริปโตมีความผันผวนสูงมาก โปรดศึกษาข้อมูลและบริหารความเสี่ยง (Risk Management) ด้วยตนเองทุกครั้ง — **To The Moon! 🚀**

---
---

<a id="-english-guide"></a>
# 🇬🇧 English Guide

## What is StupidBot Radar v1.0.0?

**StupidBot Radar v1.0.0** is a 100% free, MIT-licensed open-source **24/7 Multi-Coin Crypto Technical Signal Scanner, Alert Studio & 180-Day Backtest Lab**, built by **Nutthawut Meekla (Que)** from the [Stupid Bot YouTube Channel (@nutthawut10)](https://www.youtube.com/@nutthawut10).

Instead of paying expensive monthly charting subscriptions or getting whipsawed by single-indicator false breakouts, StupidBot Radar runs locally on your PC, Mac, Linux box, or VPS — scanning **Top 24 crypto pairs across 4 timeframes (`15m`, `1h`, `4h`, `1d`)** with **zero trading API keys required**.

### Key Highlights
- **100% Safe Public Market Scanning:** Pulls public OHLCV candles from **Binance** → **Bitkub** → **Built-in 24-Coin Multi-Regime Offline Fallback**. No exchange API keys, no withdrawal risk, no cloud lock-in.
- **Multi-Confluence 4-Layer Signal Engine:** Combines **CDC Action Zone V3** (all 6 zones + fresh flip detection) with **EMA 50/200 Macro Trend Filter**, **Wilder's RSI(14) + Bullish/Bearish Divergence**, and **Volume Spike Ratio (`>= 1.8x SMA20`)** into an actionable **0–100 Composite Radar Score**.
- **Interactive 180-Day Backtest Lab (4,320 hourly bars):** Compares 4 strategies side-by-side (with realistic `0.10%/side` fee + slippage) across **5 Apache ECharts 5 visualizations**: Cumulative Equity Curve, 4-Strategy Bar Benchmark, Donut Signal Attribution, Trigger Pie Share, and a **7×24 Day-by-Hour Win-Rate Heatmap (UTC+7)**.
- **Zero-Config Web UI + SQLite Persistence:** Manage your 24-coin watchlist, thresholds, alert cooldowns, and **Telegram / Discord / Generic JSON Webhooks** directly from the dashboard — saved automatically to `data/radar.db` with 1-click **CSV export** and **Dry-Run Preview**.
- **Shipped Two Ways:** Grab the standalone 1-click Windows **`StupidBotRadar.exe`** (zero Python installation required) or run directly from MIT Open-Source Python / Docker.

---

## 🧠 Technical Engine: CDC Action Zone V3 + Multi-Confluence

### 1. Exact 6-Zone CDC Action Zone V3 (`Fast = EMA 12`, `Slow = EMA 26`)
| Zone | Exact Condition | Interpretation |
| :--- | :--- | :--- |
| 🟢 **GREEN** | `Fast > Slow` and `Close >= Fast` | Full Bullish Uptrend (1st Green bar = `Fresh Buy Flip`) |
| 🔵 **BLUE** | `Fast <= Slow` and `Close > Slow` | Pre-Buy Reversal — price breaking above slow EMA |
| 🩵 **AQUA** | `Fast > Slow` and `Slow <= Close < Fast` | Healthy Pullback inside an active uptrend |
| 🟡 **YELLOW** | `Fast > Slow` and `Close < Slow` | Pre-Sell Warning — bullish momentum weakening |
| 🟠 **ORANGE** | `Fast <= Slow` and `Fast < Close <= Slow` | Bearish Pullback / dead-cat bounce zone |
| 🔴 **RED** | `Fast <= Slow` and `Close <= Fast` | Full Bearish Downtrend (1st Red bar = `Fresh Sell Flip`) |

### 2. Multi-Confluence Filters & Composite Radar Score (`0–100`)
- **Macro Trend Guard (`EMA 50` & `EMA 200`):** Filters counter-trend dead-cat bounces when price trades below `EMA 200`.
- **Wilder's RSI(14) & Pivot Divergence:** Flags Oversold (`<= 30`), Overbought (`>= 70`), Bullish Divergence (price Lower Low + RSI Higher Low), and Bearish Divergence (price Higher High + RSI Lower High).
- **Volume Spike Ratio (`Volume / SMA20 >= 1.8x`):** Confirms institutional participation behind breakouts and breakdowns.
- **Verdict Tiers:** `>= 75` **STRONG BUY** • `60–74.9` **BUY WATCH** • `40.1–59.9` **NEUTRAL** • `25.1–40` **SELL WATCH** • `<= 25` **STRONG SELL**.

---

## 📊 Verified 180-Day Benchmark (4,320 Hourly Bars | 0.10%/side Fee + Slippage)

Reproducible directly via `GET /api/backtest?symbol=BTC|BNB|ETH` (`$10,000` initial capital):

| Asset & Regime | Strategy | Trades | Win Rate | Profit Factor | Sharpe | False Signals Avoided | Max Drawdown | 180d Net Return |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **BTC** *(Trending Bull)* | Raw EMA 12/26 Cross | 81 | 34.6% | 1.51 | 2.24 | 45.9% | 44.51% | +85.59% |
| **BTC** *(Trending Bull)* | CDC Action Zone Only | 146 | 32.9% | 1.45 | 2.36 | 0.0% *(baseline)* | 33.91% | +83.53% |
| **BTC** *(Trending Bull)* | RSI 30/70 Mean Reversion | 38 | 57.9% | 1.42 | 2.27 | 83.7% | 26.28% | +41.90% |
| **BTC** *(Trending Bull)* | **🏆 StupidBot Radar Pro** | **44** | **38.6%** | **1.82** | **2.63** | **72.4%** | **27.83%** | **+71.53%** |
| **BNB** *(Strong Breakout)* | Raw EMA 12/26 Cross | 80 | 32.5% | 1.40 | 1.72 | 48.1% | 60.27% | +63.13% |
| **BNB** *(Strong Breakout)* | CDC Action Zone Only | 152 | 31.6% | 1.35 | 1.97 | 0.0% *(baseline)* | 49.61% | +71.07% |
| **BNB** *(Strong Breakout)* | **🏆 StupidBot Radar Pro** | **36** | **44.4%** | **2.34** | **3.12** | **80.8%** | **29.27%** | **+102.43%** |
| **ETH** *(Chop / Bear Stress)* | Raw EMA 12/26 Cross | 72 | 33.3% | 0.89 | -0.11 | 54.7% | 52.18% | -17.36% |
| **ETH** *(Chop / Bear Stress)* | CDC Action Zone Only | 146 | 27.4% | 0.89 | -0.28 | 0.0% *(baseline)* | 46.65% | -19.76% |
| **ETH** *(Chop / Bear Stress)* | **🏆 StupidBot Radar Pro** | **37** | **35.1%** | **0.93** | **+0.01** | **77.4%** | **34.64%** | **-5.74%** |

---

## 🚀 Quick Start (2 Ways to Run)

### Option A: Standalone Windows `.exe` (Zero Python Setup)
1. Download **[`StupidBotRadar.exe` (Release v1.0.0)](https://github.com/nutthawut10/stupidbot-radar/releases/download/v1.0.0/StupidBotRadar.exe)**.
2. Double-click `StupidBotRadar.exe`. It automatically binds an open port (`8000–8010`), initializes a local `data/radar.db` next to the executable, and opens the dashboard in your default browser.
3. Optional CLI flags:
   ```powershell
   .\StupidBotRadar.exe --host 127.0.0.1 --port 8000 --no-browser
   ```

### Option B: Python Source or Docker (macOS / Linux / Windows / 24/7 VPS)
```bash
git clone https://github.com/nutthawut10/stupidbot-radar.git
cd stupidbot-radar
pip install -r requirements.txt
python launcher.py
```
Or via **Docker**:
```bash
docker build -t stupidbot-radar:1.0.0 .
docker run -d --name stupidbot-radar -p 8000:8000 -v $(pwd)/data:/app/data stupidbot-radar:1.0.0
```

---

## 🔌 REST API & WebSocket Endpoints

| Endpoint | Method | Description |
| :--- | :---: | :--- |
| `/` | `GET` | Clean & Bright 5-Tab Dashboard |
| `/api/health` | `GET` | Service health, ICT timestamp, SQLite path & scanner status |
| `/api/scan?timeframe=1h` | `GET` | Scan all enabled coins (`15m`, `1h`, `4h`, `1d`) |
| `/api/coin/{symbol}` | `GET` | Full OHLCV + CDC V3 + EMA 12/26/50/200 + RSI + Volume series |
| `/api/backtest` | `GET`/`POST` | 180-day 4-strategy backtest & interactive filter overrides |
| `/api/analytics?symbol=BTC` | `GET` | 5-chart analytics bundle + Top-6 coin basket benchmark |
| `/api/alerts` & `/api/alerts/export.csv` | `GET` | Query SQLite alert logs & download UTF-8 CSV |
| `/api/watchlist` & `/api/settings` | `GET`/`PUT` | Persist watchlist coins, indicator thresholds & alert channels |
| `/api/notify/test` | `POST` | Trigger dry-run or live test alert & preview rich payloads |
| `/api/scanner/start\|stop\|tick\|status` | `POST`/`GET` | Control background 24/7 auto-scanner loop |
| `/ws/radar` | `WS` | Real-time scan update & alert push stream |

---

## 🧪 Running Automated Tests

```bash
python -m pytest -v
```
All **21 automated tests** verify CDC 6-zone math, Wilder's RSI & divergence detection, volume ratio edge cases, 24-coin scanning, 180-day backtest integrity & 7×24 heatmap shape, SQLite persistence across restarts, anti-spam cooldowns, PyInstaller frozen paths, full FastAPI REST/WebSocket coverage, watchlist/XSS validation, EMA200 alert filtering, CSV formula safety, and Telegram/Discord/Webhook secret masking & scrubbing.

---

## 🛡️ Security & Risk Disclaimer

- **Zero Trading API Keys:** StupidBot Radar only reads public market feeds and never asks for exchange API credentials. Alert credentials (Telegram/Discord/Webhook) stay strictly inside your local `data/radar.db` (excluded from Git via `.gitignore`).
- **Not Financial Advice:** This software is provided strictly for educational and quantitative analysis purposes under the [MIT License](LICENSE). Past backtest performance does not guarantee future results. Always manage your own risk.

<p align="center">
  Made with discipline by <strong>Nutthawut Meekla (Que)</strong> — <a href="https://www.youtube.com/@nutthawut10">Stupid Bot (@nutthawut10)</a> • <strong>To The Moon! 🚀</strong>
</p>
