/* ==========================================================================
   StupidBot Radar v1.0 — Interactive 5-Tab SaaS Frontend + ECharts v5
   ========================================================================== */

(() => {
  const FONT_FAMILY = "'Prompt', 'IBM Plex Sans Thai', 'Inter', sans-serif";

  const state = {
    activeTab: "radar",
    timeframe: "1h",
    autoRunning: false,
    sortKey: "radar_score",
    sortDir: "desc",
    scanData: null,
    inspectorData: null,
    selectedSymbol: "BTC",
    btSymbol: "BTC",
    backtestData: null,
    watchlist: [],
    settings: null,
    ws: null,
    charts: {},
    lastCompactMode: null,
    reqSeq: { scan: 0, inspector: 0, backtest: 0, alerts: 0 },
  };

  // ---- Utilities ----
  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function isCompactViewport() {
    return window.innerWidth <= 640;
  }

  function syncDynamicThresholdLabels() {
    const volThr = Number(state.settings?.volume_spike_threshold ?? 1.8).toFixed(1);
    const kpiLbl = $("kpiVolLabel");
    if (kpiLbl) kpiLbl.textContent = `Volume พุ่ง ≥${volThr}x`;
    const optLbl = $("optVolSpikeFilter");
    if (optLbl) optLbl.textContent = `⚡ เฉพาะ Volume พุ่ง ≥${volThr}x`;
    const inspSub = $("inspChartSub");
    if (inspSub) {
      inspSub.textContent = `แถบสีเขียว = CDC Bullish Zone | แถบสีแดง = CDC Bearish Zone | แท่ง Volume สีเขียวเข้ม = พุ่ง ≥ ${volThr}x SMA20`;
    }
  }

  function showToast(msg) {
    const el = $("toastBox");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.remove("show"), 3200);
  }

  function fmtPrice(v) {
    const n = Number(v || 0);
    if (n === 0) return "$0";
    if (n < 0.001) return "$" + n.toFixed(8);
    if (n < 1) return "$" + n.toFixed(4);
    if (n < 100) return "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 3 });
    return "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function fmtPct(v) {
    const n = Number(v || 0);
    return (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
  }

  function verdictClass(verdict) {
    return "verdict-" + String(verdict || "NEUTRAL").replace(/\s+/g, "_");
  }

  function buildSparklineSvg(values) {
    if (!Array.isArray(values) || values.length < 2) return "";
    const w = 78;
    const h = 24;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;
    const pts = values
      .map((v, i) => {
        const x = (i / (values.length - 1)) * w;
        const y = h - 2 - ((v - min) / span) * (h - 4);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
    const up = values[values.length - 1] >= values[0];
    const stroke = up ? "#10B981" : "#EF4444";
    return `<svg class="spark-svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none"><polyline points="${pts}" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }

  function getOrInitChart(domId) {
    const el = $(domId);
    if (!el || typeof echarts === "undefined") return null;
    if (state.charts[domId]) {
      return state.charts[domId];
    }
    const inst = echarts.init(el);
    state.charts[domId] = inst;
    return inst;
  }

  function resizeVisibleCharts() {
    Object.values(state.charts).forEach((ch) => {
      try {
        if (ch && !ch.isDisposed()) ch.resize();
      } catch (_) {}
    });
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    if (!resp.ok) {
      const errText = await resp.text();
      throw new Error(`HTTP ${resp.status}: ${errText.slice(0, 140)}`);
    }
    return resp.json();
  }

  // ---- Tab Navigation ----
  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabName}`);
    });

    if (tabName === "inspector") {
      loadCoinInspector(state.selectedSymbol, state.timeframe);
    } else if (tabName === "backtest") {
      if (!state.backtestData) {
        loadBacktest();
      } else {
        setTimeout(() => {
          renderBacktestCharts(state.backtestData);
          resizeVisibleCharts();
        }, 40);
      }
    } else if (tabName === "alerts") {
      loadAlerts();
    } else if (tabName === "settings") {
      loadSettingsAndWatchlist();
    }

    setTimeout(resizeVisibleCharts, 60);
  }

  // ---- Tab 1: Live Radar Scanner ----
  async function loadScan(tfOverride = null) {
    const tf = tfOverride || state.timeframe;
    state.timeframe = tf;
    syncTimeframeButtons(tf);
    const reqId = ++state.reqSeq.scan;
    try {
      const data = await apiJson(`/api/scan?timeframe=${encodeURIComponent(tf)}`);
      if (reqId !== state.reqSeq.scan) return;
      state.scanData = data;
      renderScanDashboard(data);
    } catch (err) {
      if (reqId !== state.reqSeq.scan) return;
      showToast("โหลดข้อมูลสแกนไม่สำเร็จ: " + err.message);
    }
  }

  function syncTimeframeButtons(tf) {
    document.querySelectorAll("#tfGroup .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tf === tf);
    });
    const inspTf = $("inspectorTfSelect");
    if (inspTf) inspTf.value = tf;
  }

  function renderScanDashboard(data) {
    if (!data) return;
    const sum = data.summary || {};
    $("lastScanTime").textContent = data.scanned_at || "—";

    const srcLabels = {
      binance: "Binance Live REST",
      bitkub: "Bitkub Live REST",
      offline_sim: "Offline Multi-Regime 24-Coin",
    };
    $("dataSourceBadge").textContent = srcLabels[data.data_source] || data.data_source;

    $("kpiTotalCoins").textContent = sum.total_coins ?? 0;
    $("kpiStrongBuy").textContent = sum.strong_buy_count ?? 0;
    $("kpiGreenZone").textContent = sum.green_zone_count ?? 0;
    $("kpiVolSpikes").textContent = sum.volume_spike_count ?? 0;
    $("kpiRsiAlerts").textContent = sum.rsi_alert_count ?? 0;
    $("kpiTopCoin").textContent = `${sum.top_opportunity || "BTC"} (${sum.top_opportunity_score ?? 0})`;
    $("kpiAvgScore").textContent = `คะแนนเฉลี่ยทั้งตลาด: ${sum.avg_radar_score ?? 50}`;

    // Populate symbol selects cleanly if empty
    populateSymbolSelects((data.coins || []).map((c) => c.symbol));
    renderRadarTable();
  }

  function populateSymbolSelects(symbols) {
    const syms = symbols.length ? symbols : ["BTC", "ETH", "SOL", "BNB", "LINK", "AVAX"];
    const uniqueSorted = [...new Set(syms)];
    ["inspectorSymbolSelect", "btSymbolSelect", "testNotifySymbol"].forEach((id) => {
      const sel = $(id);
      if (!sel) return;
      const prev = sel.value || (id === "btSymbolSelect" ? state.btSymbol : state.selectedSymbol);
      const currentVals = [...sel.options].map((o) => o.value);
      const same =
        currentVals.length === uniqueSorted.length &&
        currentVals.every((v, i) => v === uniqueSorted[i]);
      if (same) return;

      sel.innerHTML = "";
      uniqueSorted.forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s;
        opt.textContent = `${s}/USDT`;
        sel.appendChild(opt);
      });
      const targetVal = uniqueSorted.includes(prev) ? prev : uniqueSorted[0];
      sel.value = targetVal;
      if (id === "inspectorSymbolSelect") state.selectedSymbol = targetVal;
      if (id === "btSymbolSelect") state.btSymbol = targetVal;
    });
  }

  function renderRadarTable() {
    const tbody = $("radarTableBody");
    if (!tbody || !state.scanData) return;

    const search = ($("radarSearchInput")?.value || "").trim().toLowerCase();
    const verdictF = $("radarVerdictFilter")?.value || "ALL";
    const zoneF = $("radarZoneFilter")?.value || "ALL";

    let rows = [...(state.scanData.coins || [])];
    if (search) {
      rows = rows.filter(
        (r) =>
          r.symbol.toLowerCase().includes(search) ||
          r.name.toLowerCase().includes(search) ||
          r.category.toLowerCase().includes(search)
      );
    }
    if (verdictF === "VOL_SPIKE") {
      rows = rows.filter((r) => r.volume_spike);
    } else if (verdictF === "FRESH_FLIP") {
      rows = rows.filter((r) => r.fresh_buy || r.fresh_sell);
    } else if (verdictF !== "ALL") {
      rows = rows.filter((r) => r.verdict === verdictF);
    }
    if (zoneF !== "ALL") {
      rows = rows.filter((r) => r.cdc_zone === zoneF);
    }

    const dir = state.sortDir === "asc" ? 1 : -1;
    rows.sort((a, b) => {
      const av = a[state.sortKey];
      const bv = b[state.sortKey];
      if (typeof av === "string") return av.localeCompare(bv) * dir;
      return ((Number(av) || 0) - (Number(bv) || 0)) * dir;
    });

    $("radarShowingCount").textContent = `แสดง ${rows.length} / ${(state.scanData.coins || []).length} เหรียญ`;

    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="11" class="empty-cell">ไม่พบเหรียญที่ตรงกับตัวกรอง ลองเปลี่ยนเงื่อนไขดูนะครับ</td></tr>`;
      return;
    }

    tbody.innerHTML = rows
      .map((r) => {
        const pctCls = r.change_24h_pct >= 0 ? "pct-up" : "pct-dn";
        const flipBadge = r.fresh_buy
          ? `<span class="flip-badge">🔥 เขียวแรก</span>`
          : r.fresh_sell
          ? `<span class="flip-badge">⚠️ แดงแรก</span>`
          : "";
        const emaBadge = r.above_ema200
          ? `<span class="ema-pill ema-above">เหนือ 200</span>`
          : `<span class="ema-pill ema-below">ใต้ 200</span>`;
        const rsiColor = r.rsi <= 30 ? "#10B981" : r.rsi >= 70 ? "#EF4444" : "#2563EB";
        const divBadge =
          r.rsi_divergence && r.rsi_divergence !== "NONE"
            ? `<span class="div-tag div-${r.rsi_divergence}">${r.rsi_divergence === "BULLISH" ? "BULL DIV" : "BEAR DIV"}</span>`
            : "";
        const volCls = r.volume_spike ? "vol-badge vol-hot" : "vol-badge vol-normal";
        const scoreColor = r.radar_score >= 75 ? "#10B981" : r.radar_score >= 60 ? "#2563EB" : r.radar_score <= 30 ? "#EF4444" : "#F59E0B";

        const symSafe = escapeHtml(r.symbol);
        const nameSafe = escapeHtml(r.name);
        const catSafe = escapeHtml(r.category);
        const zoneSafe = escapeHtml(r.cdc_zone);
        const verdictSafe = escapeHtml(r.verdict);
        const divSafe = escapeHtml(r.rsi_divergence);

        return `
          <tr>
            <td>
              <div class="coin-cell">
                <span class="coin-avatar">${escapeHtml(String(r.symbol || "").slice(0, 4))}</span>
                <div>
                  <div class="coin-sym">${symSafe}</div>
                  <div class="coin-meta">${nameSafe} • ${catSafe}</div>
                </div>
              </div>
            </td>
            <td class="text-right mono-num"><strong>${fmtPrice(r.price)}</strong></td>
            <td class="text-right"><span class="pct-pill ${pctCls}">${fmtPct(r.change_24h_pct)}</span></td>
            <td class="text-center">${buildSparklineSvg(r.sparkline)}</td>
            <td><span class="zone-pill zone-${zoneSafe}">${zoneSafe}</span>${flipBadge}</td>
            <td class="text-center">${emaBadge}</td>
            <td>
              <div class="rsi-cell">
                <span class="mono-num" style="min-width:34px;font-weight:700;color:${rsiColor}">${r.rsi.toFixed(1)}</span>
                <span class="rsi-bar-bg"><span class="rsi-bar-fill" style="width:${Math.min(100, r.rsi)}%;background:${rsiColor}"></span></span>
                ${divBadge}
              </div>
            </td>
            <td class="text-right"><span class="${volCls}">${r.volume_ratio.toFixed(2)}x${r.volume_spike ? " ⚡" : ""}</span></td>
            <td class="text-right">
              <div class="score-chip" style="justify-content:flex-end">
                <span style="color:${scoreColor}">${r.radar_score.toFixed(1)}</span>
                <span class="score-bar"><span style="width:${r.radar_score}%;background:${scoreColor}"></span></span>
              </div>
            </td>
            <td><span class="verdict-pill ${verdictClass(r.verdict)}">${verdictSafe}</span></td>
            <td class="text-center">
              <button class="btn btn-outline btn-xs inspect-coin-btn" data-symbol="${symSafe}" type="button">📈 ดูกราฟ</button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  // ---- Tab 2: Interactive Coin Signal Inspector ----
  async function loadCoinInspector(symbol, tf) {
    state.selectedSymbol = symbol || state.selectedSymbol || "BTC";
    const activeTf = tf || $("inspectorTfSelect")?.value || state.timeframe;
    const symSel = $("inspectorSymbolSelect");
    if (symSel) symSel.value = state.selectedSymbol;
    const reqId = ++state.reqSeq.inspector;

    try {
      const data = await apiJson(`/api/coin/${encodeURIComponent(state.selectedSymbol)}?timeframe=${encodeURIComponent(activeTf)}`);
      if (reqId !== state.reqSeq.inspector) return;
      renderCoinInspector(data);
    } catch (err) {
      if (reqId !== state.reqSeq.inspector) return;
      showToast("โหลดกราฟเหรียญไม่สำเร็จ: " + err.message);
    }
  }

  function renderCoinInspector(data) {
    state.inspectorData = data;
    const l = data.latest;
    $("inspSymbolTitle").textContent = `${data.symbol}/USDT (${data.timeframe})`;
    $("inspCoinName").textContent = `${data.name} • ${data.category}`;
    $("inspPrice").textContent = fmtPrice(l.price);

    const pctEl = $("inspChangePct");
    pctEl.textContent = fmtPct(l.change_24h_pct);
    pctEl.className = "pct-pill " + (l.change_24h_pct >= 0 ? "pct-up" : "pct-dn");

    const vEl = $("inspVerdictPill");
    vEl.textContent = `${l.verdict} — ${l.verdict_th}`;
    vEl.className = "verdict-pill " + verdictClass(l.verdict);

    $("inspScoreVal").textContent = `${l.radar_score.toFixed(1)} / 100`;
    $("inspCdcZone").innerHTML = `<span class="zone-pill zone-${escapeHtml(l.cdc_zone)}">${escapeHtml(l.cdc_zone)}</span> ${escapeHtml(l.cdc_zone_th)}`;
    $("inspEma200").textContent = l.above_ema200 ? `เหนือ EMA200 (${fmtPrice(l.ema200)}) ✅` : `ใต้ EMA200 (${fmtPrice(l.ema200)}) ⚠️`;
    $("inspRsi").textContent = `${l.rsi.toFixed(1)} (${l.rsi_status})`;
    $("inspDiv").textContent = l.rsi_divergence === "NONE" ? "ไม่มี Divergence" : l.rsi_divergence_th;
    $("inspVolRatio").textContent = `${l.volume_ratio.toFixed(2)}x SMA20 ${l.volume_spike ? "⚡ BREAKOUT" : ""}`;

    const tags = l.triggers && l.triggers.length ? l.triggers : ["รอสัญญาณยืนยันเพิ่มเติม"];
    $("inspTriggerTags").innerHTML = tags.map((t) => `<span class="trigger-tag">✓ ${escapeHtml(t)}</span>`).join("");
    $("inspChartHeading").textContent = `${data.symbol}/USDT [${data.timeframe}] — CDC Action Zone V3 + EMA 12/26/200 + RSI & Volume`;

    renderInspectorChart(data);
  }

  function thinMarkers(markers, minGapBars = 6) {
    const kept = [];
    let lastIdx = -999;
    for (const m of markers || []) {
      const idx = Number(m.index ?? 0);
      if (idx - lastIdx >= minGapBars) {
        kept.push(m);
        lastIdx = idx;
      }
    }
    return kept;
  }

  function renderInspectorChart(data) {
    const ch = getOrInitChart("inspectorMainChart");
    if (!ch) return;
    const compact = isCompactViewport();
    const c = data.chart;
    const labels = c.timestamps.map((t) => t.slice(5)); // MM-DD HH:MM
    const volThr = Number(state.settings?.volume_spike_threshold ?? 1.8);
    const rsiOver = Number(state.settings?.rsi_overbought ?? 70);
    const rsiUnder = Number(state.settings?.rsi_oversold ?? 30);

    // Map markArea from contiguous CDC GREEN / RED zones
    const markAreaData = (c.zone_areas || []).map((a) => [
      {
        xAxis: a.start_time.slice(5),
        itemStyle: {
          color: a.zone === "GREEN" ? "rgba(16, 185, 129, 0.09)" : "rgba(239, 68, 68, 0.08)",
        },
      },
      { xAxis: a.end_time.slice(5) },
    ]);

    // De-collide nearby BUY/SELL badges so pills never overlap visually
    const gap = compact ? 12 : 6;
    const buyList = thinMarkers(c.buy_markers, gap);
    const sellList = thinMarkers(c.sell_markers, gap);

    const markPoints = [
      ...buyList.map((m) => ({
        name: "BUY",
        coord: [m.time.slice(5), m.price],
        value: "BUY",
        symbol: "roundRect",
        symbolSize: compact ? [34, 18] : [40, 20],
        symbolOffset: [0, -16],
        itemStyle: { color: "#10B981", borderColor: "#FFFFFF", borderWidth: 1.5, shadowBlur: 6, shadowColor: "rgba(16,185,129,0.35)" },
        label: { color: "#FFFFFF", fontSize: compact ? 9.5 : 10.5, fontWeight: 800, fontFamily: FONT_FAMILY },
      })),
      ...sellList.map((m) => ({
        name: "SELL",
        coord: [m.time.slice(5), m.price],
        value: "SELL",
        symbol: "roundRect",
        symbolSize: compact ? [36, 18] : [42, 20],
        symbolOffset: [0, 16],
        itemStyle: { color: "#EF4444", borderColor: "#FFFFFF", borderWidth: 1.5, shadowBlur: 6, shadowColor: "rgba(239,68,68,0.35)" },
        label: { color: "#FFFFFF", fontSize: compact ? 9.5 : 10.5, fontWeight: 800, fontFamily: FONT_FAMILY },
      })),
    ];

    const volData = c.volume.map((v, i) => ({
      value: v,
      itemStyle: {
        color: c.volume_ratio[i] >= volThr ? "#10B981" : "#93C5FD",
      },
    }));

    const gLeft = compact ? 52 : 68;
    const gRight = compact ? 16 : 26;

    ch.setOption(
      {
        animationDuration: 350,
        textStyle: { fontFamily: FONT_FAMILY, color: "#475569" },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "cross" },
          confine: true,
          backgroundColor: "#FFFFFF",
          borderColor: "#E2E8F0",
          textStyle: { fontFamily: FONT_FAMILY, color: "#0F172A", fontSize: 12 },
        },
        axisPointer: { link: [{ xAxisIndex: "all" }] },
        grid: [
          { left: gLeft, right: gRight, top: 22, height: "52%" },
          { left: gLeft, right: gRight, top: "62%", height: "16%" },
          { left: gLeft, right: gRight, top: "82%", height: "12%" },
        ],
        xAxis: [
          { type: "category", data: labels, gridIndex: 0, axisLabel: { show: false }, axisLine: { lineStyle: { color: "#CBD5E1" } } },
          { type: "category", data: labels, gridIndex: 1, axisLabel: { show: false }, axisLine: { lineStyle: { color: "#CBD5E1" } } },
          { type: "category", data: labels, gridIndex: 2, axisLabel: { fontSize: compact ? 9.5 : 11, color: "#64748B", hideOverlap: true }, axisLine: { lineStyle: { color: "#CBD5E1" } } },
        ],
        yAxis: [
          { scale: true, gridIndex: 0, splitLine: { lineStyle: { color: "#F1F5F9" } }, axisLabel: { fontSize: compact ? 10 : 11, color: "#64748B" } },
          {
            name: "RSI",
            nameLocation: "middle",
            nameGap: compact ? 30 : 38,
            nameTextStyle: { fontSize: 10, fontWeight: 700, color: "#64748B" },
            min: 0,
            max: 100,
            interval: 35,
            gridIndex: 1,
            splitLine: { lineStyle: { color: "#F1F5F9" } },
            axisLabel: { fontSize: 10, color: "#64748B" },
          },
          {
            name: "Vol",
            nameLocation: "middle",
            nameGap: compact ? 30 : 38,
            nameTextStyle: { fontSize: 10, fontWeight: 700, color: "#64748B" },
            scale: true,
            gridIndex: 2,
            splitNumber: 2,
            splitLine: { show: false },
            axisLabel: { show: false },
          },
        ],
        series: [
          {
            name: "ราคาปิด",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.close,
            showSymbol: false,
            lineStyle: { width: 2.2, color: "#2563EB" },
            markArea: { silent: true, data: markAreaData },
            markPoint: { data: markPoints },
          },
          {
            name: "EMA 12",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.ema12,
            showSymbol: false,
            lineStyle: { width: 1.5, color: "#10B981" },
          },
          {
            name: "EMA 26",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.ema26,
            showSymbol: false,
            lineStyle: { width: 1.5, color: "#EF4444" },
          },
          {
            name: "EMA 200",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.ema200,
            showSymbol: false,
            lineStyle: { width: 1.8, type: "dashed", color: "#0B3954" },
          },
          {
            name: "RSI (14)",
            type: "line",
            xAxisIndex: 1,
            yAxisIndex: 1,
            data: c.rsi,
            showSymbol: false,
            lineStyle: { width: 1.8, color: "#2563EB" },
            markLine: {
              silent: true,
              symbol: "none",
              lineStyle: { type: "dashed", width: 1 },
              label: { show: !compact, fontSize: 10 },
              data: [
                { yAxis: rsiOver, lineStyle: { color: "#EF4444" } },
                { yAxis: rsiUnder, lineStyle: { color: "#10B981" } },
              ],
            },
          },
          {
            name: "Volume",
            type: "bar",
            xAxisIndex: 2,
            yAxisIndex: 2,
            data: volData,
            barMaxWidth: 8,
          },
        ],
      },
      true
    );
    setTimeout(() => ch.resize(), 40);
  }

  // ---- Tab 3: 180-Day 4-Strategy Backtest Lab ----
  async function loadBacktest() {
    const sym = $("btSymbolSelect")?.value || state.btSymbol || "BTC";
    state.btSymbol = sym;
    const payload = {
      symbol: sym,
      use_ema200_filter: $("btEma200Toggle")?.checked ?? true,
      use_volume_filter: $("btVolToggle")?.checked ?? true,
      use_rsi_filter: $("btRsiToggle")?.checked ?? true,
      volume_spike_threshold: parseFloat($("btVolThreshold")?.value || "1.8"),
    };
    const reqId = ++state.reqSeq.backtest;
    try {
      const data = await apiJson("/api/backtest", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (reqId !== state.reqSeq.backtest) return;
      state.backtestData = data;
      renderBacktestSummaryCards(data);
      renderBacktestCharts(data);
    } catch (err) {
      if (reqId !== state.reqSeq.backtest) return;
      showToast("รัน Backtest ไม่สำเร็จ: " + err.message);
    }
  }

  function renderBacktestSummaryCards(data) {
    const container = $("btStrategyCards");
    if (!container) return;
    container.innerHTML = (data.strategies || [])
      .map((s) => {
        const isWinner = s.key === "radar_pro";
        const retColor = s.net_return_pct >= 0 ? "#059669" : "#DC2626";
        return `
          <div class="bento-card strat-card ${isWinner ? "winner" : ""}">
            ${isWinner ? `<div class="winner-ribbon">🏆 RECOMMENDED • RADAR PRO</div>` : ""}
            <div class="strat-name">${s.name}</div>
            <div class="strat-sub">${s.name_th}</div>
            <div class="strat-ret" style="color:${retColor}">${fmtPct(s.net_return_pct)}</div>
            <div class="strat-metrics">
              <div><span>Win Rate</span><strong>${s.win_rate_pct}%</strong></div>
              <div><span>Profit Factor</span><strong>${s.profit_factor}</strong></div>
              <div><span>Sharpe</span><strong>${s.sharpe_ratio}</strong></div>
              <div><span>Max DD</span><strong>-${s.max_drawdown_pct}%</strong></div>
              <div><span>จำนวนไม้</span><strong>${s.total_trades}</strong></div>
              <div><span>กรองหลอก</span><strong>${s.false_avoided_pct}%</strong></div>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function renderBacktestCharts(data) {
    const charts = data.charts;
    const compact = isCompactViewport();

    // 1. Cumulative Equity Curve
    const eqCh = getOrInitChart("btEquityChart");
    if (eqCh) {
      const eq = charts.equity_curve;
      eqCh.setOption(
        {
          animationDuration: 400,
          textStyle: { fontFamily: FONT_FAMILY, color: "#475569" },
          color: ["#10B981", "#38BDF8", "#F59E0B", "#94A3B8"],
          tooltip: { trigger: "axis", confine: true, backgroundColor: "#FFFFFF", borderColor: "#E2E8F0" },
          legend: {
            bottom: 2,
            itemGap: compact ? 8 : 14,
            itemWidth: compact ? 14 : 20,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10.5 : 12 },
          },
          grid: { left: compact ? 54 : 64, right: compact ? 12 : 20, top: 18, bottom: compact ? 76 : 54 },
          xAxis: { type: "category", data: eq.dates, axisLabel: { fontSize: compact ? 10 : 11, color: "#64748B", hideOverlap: true } },
          yAxis: {
            type: "value",
            scale: true,
            axisLabel: { fontSize: compact ? 10 : 11, color: "#64748B", formatter: (v) => "$" + v.toLocaleString() },
            splitLine: { lineStyle: { color: "#F1F5F9" } },
          },
          series: [
            { name: "Radar Pro", type: "line", data: eq.radar_pro, showSymbol: false, lineStyle: { width: 3, color: "#10B981" } },
            { name: "CDC Only", type: "line", data: eq.cdc_only, showSymbol: false, lineStyle: { width: 2, color: "#38BDF8" } },
            { name: "RSI 30/70", type: "line", data: eq.rsi_reversion, showSymbol: false, lineStyle: { width: 2, color: "#F59E0B" } },
            { name: "Raw EMA 12/26", type: "line", data: eq.raw_ema, showSymbol: false, lineStyle: { width: 1.8, type: "dashed", color: "#94A3B8" } },
          ],
        },
        true
      );
    }

    // 2. 4-Strategy Bar Benchmark
    const barCh = getOrInitChart("btBarChart");
    if (barCh) {
      const b = charts.bar_benchmark;
      barCh.setOption(
        {
          animationDuration: 400,
          textStyle: { fontFamily: FONT_FAMILY, color: "#475569" },
          color: ["#2563EB", "#10B981", "#F59E0B"],
          tooltip: { trigger: "axis", confine: true, axisPointer: { type: "shadow" }, backgroundColor: "#FFFFFF", borderColor: "#E2E8F0" },
          legend: {
            bottom: 2,
            itemGap: compact ? 8 : 14,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10.5 : 12 },
          },
          grid: { left: compact ? 42 : 48, right: compact ? 10 : 18, top: 20, bottom: compact ? 74 : 56 },
          xAxis: {
            type: "category",
            data: ["Raw EMA", "CDC Only", "RSI 30/70", "Radar Pro"],
            axisLabel: { fontSize: compact ? 10.5 : 12, fontWeight: 700, color: "#0B3954", interval: 0 },
          },
          yAxis: {
            type: "value",
            axisLabel: { fontSize: compact ? 10 : 11, color: "#64748B", formatter: "{value}%" },
            splitLine: { lineStyle: { color: "#F1F5F9" } },
          },
          series: [
            { name: "Win Rate (%)", type: "bar", data: b.win_rate_pct, barMaxWidth: compact ? 14 : 22, itemStyle: { borderRadius: [6, 6, 0, 0] } },
            { name: "กรองสัญญาณหลอก (%)", type: "bar", data: b.false_avoided_pct, barMaxWidth: compact ? 14 : 22, itemStyle: { borderRadius: [6, 6, 0, 0] } },
            { name: "ผลตอบแทนสุทธิ (%)", type: "bar", data: b.net_return_pct, barMaxWidth: compact ? 14 : 22, itemStyle: { borderRadius: [6, 6, 0, 0] } },
          ],
        },
        true
      );
    }

    // 3. Signal Quality Attribution Donut (Clean legend clearance on all 3 viewports!)
    const donutCh = getOrInitChart("btDonutChart");
    if (donutCh) {
      const dData = charts.donut_attribution || [];
      donutCh.setOption(
        {
          animationDuration: 400,
          textStyle: { fontFamily: FONT_FAMILY, color: "#475569" },
          color: dData.map((x) => x.color),
          tooltip: { trigger: "item", confine: true, formatter: "{b}: <b>{c}</b> ({d}%)", backgroundColor: "#FFFFFF", borderColor: "#E2E8F0" },
          legend: {
            bottom: 2,
            icon: "circle",
            itemWidth: 9,
            itemHeight: 9,
            itemGap: compact ? 6 : 12,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10.5 : 12 },
          },
          series: [
            {
              name: "Signal Quality",
              type: "pie",
              radius: compact ? ["35%", "55%"] : ["44%", "68%"],
              center: ["50%", compact ? "34%" : "41%"],
              avoidLabelOverlap: true,
              itemStyle: { borderRadius: 8, borderColor: "#FFFFFF", borderWidth: 3 },
              label: { show: true, formatter: "{d}%", fontSize: compact ? 11 : 12, fontWeight: 700, color: "#0B3954" },
              labelLine: { length: compact ? 8 : 12, length2: compact ? 6 : 10 },
              data: dData.map((x) => ({ name: x.name, value: x.value })),
            },
          ],
        },
        true
      );
    }

    // 4. Active Signal Trigger Rule Pie (Zero label clip on mobile!)
    const pieCh = getOrInitChart("btPieChart");
    if (pieCh) {
      const pData = charts.pie_triggers || [];
      pieCh.setOption(
        {
          animationDuration: 400,
          textStyle: { fontFamily: FONT_FAMILY, color: "#475569" },
          color: pData.map((x) => x.color),
          tooltip: { trigger: "item", confine: true, formatter: "{b}: <b>{c}</b> สัญญาณ ({d}%)", backgroundColor: "#FFFFFF", borderColor: "#E2E8F0" },
          legend: {
            bottom: 2,
            icon: "circle",
            itemWidth: 9,
            itemHeight: 9,
            itemGap: compact ? 6 : 12,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10.5 : 12 },
          },
          series: [
            {
              name: "Trigger Rule",
              type: "pie",
              radius: compact ? "52%" : "64%",
              center: ["50%", compact ? "35%" : "41%"],
              avoidLabelOverlap: true,
              itemStyle: { borderRadius: 6, borderColor: "#FFFFFF", borderWidth: 2 },
              label: { show: true, formatter: "{d}%", fontSize: compact ? 11 : 12, fontWeight: 700, color: "#0B3954" },
              labelLine: { length: compact ? 8 : 12, length2: compact ? 6 : 10 },
              data: pData.map((x) => ({ name: x.name, value: x.value })),
            },
          ],
        },
        true
      );
    }

    // 5. 7x24 Thailand Time Heatmap
    const hmCh = getOrInitChart("btHeatmapChart");
    if (hmCh) {
      const hm = charts.heatmap_th_time;
      const bw = hm.best_window || {};
      $("btBestWindowPill").textContent = `ช่วงเวลาทองคำ: วัน${bw.day_th || "พ."} เวลา ${String(bw.hour ?? 21).padStart(2, "0")}:00 น. (Win-Rate ${bw.win_rate ?? 0}%)`;

      hmCh.setOption(
        {
          animationDuration: 350,
          textStyle: { fontFamily: FONT_FAMILY, color: "#475569" },
          tooltip: {
            position: "top",
            confine: true,
            backgroundColor: "#FFFFFF",
            borderColor: "#E2E8F0",
            formatter: (p) => {
              const [hrIdx, dayIdx, wr, cnt] = p.value;
              return `<b>วัน${hm.days_th[dayIdx]} ${hm.hours[hrIdx]} น. (ICT)</b><br/>Breakout Win-Rate: <b>${wr}%</b><br/>จำนวนสัญญาณ: ${cnt} ครั้ง`;
            },
          },
          grid: { left: compact ? 34 : 46, right: compact ? 10 : 20, top: 14, bottom: compact ? 58 : 54 },
          xAxis: {
            type: "category",
            data: hm.hours,
            splitArea: { show: true },
            axisLabel: { fontSize: compact ? 9.5 : 11, color: "#64748B", interval: compact ? 3 : 0 },
          },
          yAxis: {
            type: "category",
            data: hm.days_th,
            splitArea: { show: true },
            axisLabel: { fontSize: compact ? 11 : 12, fontWeight: 700, color: "#0B3954" },
          },
          visualMap: {
            dimension: 2,
            min: 20,
            max: 80,
            calculable: false,
            orient: "horizontal",
            left: "center",
            bottom: 4,
            itemWidth: compact ? 12 : 16,
            itemHeight: compact ? 80 : 120,
            inRange: {
              color: ["#F1F5F9", "#DBEAFE", "#93C5FD", "#38BDF8", "#10B981", "#059669"],
            },
            text: ["Win-Rate สูง", "ต่ำ"],
            textStyle: { fontSize: compact ? 10 : 11, color: "#64748B", fontFamily: FONT_FAMILY },
          },
          series: [
            {
              name: "Win-Rate %",
              type: "heatmap",
              data: hm.cells,
              itemStyle: { borderColor: "#FFFFFF", borderWidth: compact ? 1 : 2, borderRadius: compact ? 2 : 4 },
            },
          ],
        },
        true
      );
    }

    setTimeout(resizeVisibleCharts, 60);
  }

  // ---- Tab 4: SQLite Alert Log ----
  async function loadAlerts() {
    const search = ($("alertSearchInput")?.value || "").trim();
    const sigType = $("alertTypeFilter")?.value || "ALL";
    const qs = new URLSearchParams({ limit: "150" });
    if (search) qs.set("search", search);
    if (sigType !== "ALL") qs.set("signal_type", sigType);
    const reqId = ++state.reqSeq.alerts;

    try {
      const data = await apiJson(`/api/alerts?${qs.toString()}`);
      if (reqId !== state.reqSeq.alerts) return;
      $("alertCountLabel").textContent = `พบ ${data.count} รายการ`;
      const tbody = $("alertsTableBody");
      if (!data.alerts.length) {
        tbody.innerHTML = `<tr><td colspan="11" class="empty-cell">ยังไม่มีประวัติแจ้งเตือนที่ตรงกับตัวกรอง</td></tr>`;
        return;
      }
      tbody.innerHTML = data.alerts
        .map(
          (a) => `
          <tr>
            <td class="mono-num" style="font-size:12px;color:#475569">${escapeHtml(String(a.created_at).replace("T", " ").slice(0, 19))}</td>
            <td><strong>${escapeHtml(a.symbol)}</strong></td>
            <td>${escapeHtml(a.timeframe)}</td>
            <td><span class="verdict-pill ${verdictClass(a.signal_type)}">${escapeHtml(a.signal_type)}</span></td>
            <td><span class="zone-pill zone-${escapeHtml(a.cdc_zone)}">${escapeHtml(a.cdc_zone)}</span></td>
            <td class="text-right mono-num">${fmtPrice(a.price)}</td>
            <td class="text-right mono-num">${Number(a.rsi).toFixed(1)}</td>
            <td class="text-right mono-num">${Number(a.volume_ratio).toFixed(2)}x</td>
            <td class="text-right mono-num"><strong>${Number(a.radar_score).toFixed(1)}</strong></td>
            <td><span class="source-pill">${escapeHtml(a.channels)}</span> <small class="muted-note">${escapeHtml(a.delivery_status)}</small></td>
            <td style="white-space:normal;min-width:260px;font-size:12px;color:#334155">${escapeHtml(a.message)}</td>
          </tr>
        `
        )
        .join("");
    } catch (err) {
      showToast("โหลดประวัติแจ้งเตือนไม่สำเร็จ: " + err.message);
    }
  }

  // ---- Tab 5: Settings & Watchlist ----
  async function loadSettingsAndWatchlist() {
    try {
      const [cfg, wl] = await Promise.all([apiJson("/api/settings"), apiJson("/api/watchlist")]);
      state.settings = cfg;
      state.watchlist = wl.coins || [];

      $("setTimeframe").value = cfg.timeframe || "1h";
      $("setExchange").value = cfg.exchange || "auto";
      $("setScanInterval").value = cfg.scan_interval_sec ?? 60;
      $("setScanIntervalVal").textContent = `${cfg.scan_interval_sec ?? 60}s`;
      $("setRsiOversold").value = cfg.rsi_oversold ?? 30;
      $("setRsiOversoldVal").textContent = cfg.rsi_oversold ?? 30;
      $("setRsiOverbought").value = cfg.rsi_overbought ?? 70;
      $("setRsiOverboughtVal").textContent = cfg.rsi_overbought ?? 70;
      $("setVolSpike").value = cfg.volume_spike_threshold ?? 1.8;
      $("setVolSpikeVal").textContent = `${Number(cfg.volume_spike_threshold ?? 1.8).toFixed(1)}x`;
      $("setMinScore").value = cfg.min_alert_score ?? 72;
      $("setMinScoreVal").textContent = cfg.min_alert_score ?? 72;
      $("setCooldown").value = cfg.cooldown_minutes ?? 30;
      $("setCooldownVal").textContent = `${cfg.cooldown_minutes ?? 30} นาที`;

      $("setDryRun").checked = Boolean(cfg.dry_run_alerts);
      if ($("setRequireEma200")) $("setRequireEma200").checked = Boolean(cfg.require_ema200_filter ?? true);
      $("setAlertStrongBuy").checked = Boolean(cfg.alert_on_strong_buy);
      $("setAlertStrongSell").checked = Boolean(cfg.alert_on_strong_sell);
      $("setAlertFreshFlip").checked = Boolean(cfg.alert_on_fresh_cdc_flip);
      if ($("setAlertVolSpike")) $("setAlertVolSpike").checked = Boolean(cfg.alert_on_volume_spike ?? true);

      $("setTgEnabled").checked = Boolean(cfg.telegram_enabled);
      $("setTgToken").value = cfg.telegram_bot_token || "";
      $("setTgChatId").value = cfg.telegram_chat_id || "";
      $("setDiscordEnabled").checked = Boolean(cfg.discord_enabled);
      $("setDiscordUrl").value = cfg.discord_webhook_url || "";
      $("setWebhookEnabled").checked = Boolean(cfg.webhook_enabled);
      $("setWebhookUrl").value = cfg.generic_webhook_url || "";

      syncDynamicThresholdLabels();
      renderWatchlistGrid();
    } catch (err) {
      showToast("โหลดการตั้งค่าไม่สำเร็จ: " + err.message);
    }
  }

  function renderWatchlistGrid() {
    const grid = $("watchlistGrid");
    if (!grid) return;
    const enabledCount = state.watchlist.filter((c) => c.enabled).length;
    $("wlCountBadge").textContent = enabledCount;
    const allBtn = $("wlSelectAllBtn");
    if (allBtn) allBtn.textContent = `เลือกทั้งหมด (${state.watchlist.length})`;
    grid.innerHTML = state.watchlist
      .map(
        (c) => `
        <label class="wl-chip ${c.enabled ? "enabled" : ""}">
          <input type="checkbox" class="wl-checkbox" value="${escapeHtml(c.symbol)}" ${c.enabled ? "checked" : ""} />
          <span>${escapeHtml(c.symbol)}</span>
          <small>${escapeHtml(c.category)}</small>
        </label>
      `
      )
      .join("");
  }

  async function saveSettings() {
    const body = {
      timeframe: $("setTimeframe").value,
      exchange: $("setExchange").value,
      scan_interval_sec: parseInt($("setScanInterval").value, 10),
      rsi_oversold: parseFloat($("setRsiOversold").value),
      rsi_overbought: parseFloat($("setRsiOverbought").value),
      volume_spike_threshold: parseFloat($("setVolSpike").value),
      min_alert_score: parseFloat($("setMinScore").value),
      cooldown_minutes: parseInt($("setCooldown").value, 10),
      dry_run_alerts: $("setDryRun").checked,
      require_ema200_filter: $("setRequireEma200")?.checked ?? true,
      alert_on_strong_buy: $("setAlertStrongBuy").checked,
      alert_on_strong_sell: $("setAlertStrongSell").checked,
      alert_on_fresh_cdc_flip: $("setAlertFreshFlip").checked,
      alert_on_volume_spike: $("setAlertVolSpike")?.checked ?? true,
      telegram_enabled: $("setTgEnabled").checked,
      telegram_bot_token: $("setTgToken").value.trim(),
      telegram_chat_id: $("setTgChatId").value.trim(),
      discord_enabled: $("setDiscordEnabled").checked,
      discord_webhook_url: $("setDiscordUrl").value.trim(),
      webhook_enabled: $("setWebhookEnabled").checked,
      generic_webhook_url: $("setWebhookUrl").value.trim(),
    };
    try {
      const updated = await apiJson("/api/settings", { method: "PUT", body: JSON.stringify(body) });
      state.settings = updated;
      state.timeframe = updated.timeframe;
      $("setTgToken").value = updated.telegram_bot_token || "";
      $("setDiscordUrl").value = updated.discord_webhook_url || "";
      $("setWebhookUrl").value = updated.generic_webhook_url || "";
      syncDynamicThresholdLabels();
      showToast("✅ บันทึกการตั้งค่าลง SQLite เรียบร้อยแล้ว!");
      loadScan(updated.timeframe);
    } catch (err) {
      showToast("บันทึกการตั้งค่าไม่สำเร็จ: " + err.message);
    }
  }

  async function saveWatchlist() {
    const checked = [...document.querySelectorAll(".wl-checkbox:checked")].map((el) => el.value);
    if (!checked.length) {
      showToast("⚠️ กรุณาเลือกเหรียญอย่างน้อย 1 เหรียญ");
      return;
    }
    try {
      const data = await apiJson("/api/watchlist", {
        method: "PUT",
        body: JSON.stringify({ enabled_symbols: checked }),
      });
      state.watchlist = data.coins || [];
      renderWatchlistGrid();
      showToast(`✅ บันทึก Watchlist (${data.enabled_count} เหรียญ) สำเร็จ!`);
      loadScan();
    } catch (err) {
      showToast("บันทึก Watchlist ไม่สำเร็จ: " + err.message);
    }
  }

  async function sendTestNotification(symbolOverride = null, tfOverride = null) {
    const sym = symbolOverride || $("testNotifySymbol")?.value || state.selectedSymbol || "BTC";
    const tf = tfOverride || state.timeframe || "1h";
    try {
      const res = await apiJson("/api/notify/test", {
        method: "POST",
        body: JSON.stringify({ symbol: sym, timeframe: tf }),
      });
      const box = $("notifyPreviewBox");
      if (box) {
        box.textContent = JSON.stringify(
          {
            status: res.status,
            channels: res.channels,
            alert_id: res.alert_id,
            webhook_payload: res.payload_preview?.webhook,
            discord_embed_title: res.payload_preview?.discord?.embeds?.[0]?.title,
          },
          null,
          2
        );
      }
      showToast(`🔔 ทดสอบแจ้งเตือน ${sym} สำเร็จ (${res.status}) — บันทึกลง Alert Log แล้ว!`);
    } catch (err) {
      showToast("ทดสอบแจ้งเตือนไม่สำเร็จ: " + err.message);
    }
  }

  // ---- Auto-Scanner & WebSocket ----
  function updateAutoScanUi(running) {
    state.autoRunning = Boolean(running);
    const btn = $("toggleAutoScanBtn");
    const dot = $("livePulseDot");
    const lbl = $("liveStatusText");
    if (btn) {
      btn.textContent = running ? "⏹ หยุด Auto-Scan" : "▶ เปิด Auto-Scan";
      btn.className = running ? "btn btn-coral btn-sm" : "btn btn-emerald btn-sm";
    }
    if (dot) dot.classList.toggle("paused", !running);
    if (lbl) lbl.textContent = running ? "Auto-Scan ทำงาน" : "พร้อมสแกน";
  }

  async function toggleAutoScan() {
    try {
      const endpoint = state.autoRunning ? "/api/scanner/stop" : "/api/scanner/start";
      const st = await apiJson(endpoint, { method: "POST" });
      updateAutoScanUi(st.auto_running);
      showToast(st.auto_running ? "📡 เปิด Auto-Scan 24 ชม. แล้ว!" : "⏸ หยุด Auto-Scan ชั่วคราวแล้ว");
    } catch (err) {
      showToast("เปลี่ยนสถานะ Auto-Scan ไม่สำเร็จ: " + err.message);
    }
  }

  function connectWebSocket() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${location.host}/ws/radar`;
    try {
      const ws = new WebSocket(wsUrl);
      state.ws = ws;
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.event === "connected" && msg.status) {
            updateAutoScanUi(msg.status.auto_running);
          } else if (msg.event === "scanner_status") {
            updateAutoScanUi(msg.auto_running);
          } else if (msg.event === "scan_update" && msg.scan) {
            state.scanData = msg.scan;
            renderScanDashboard(msg.scan);
            if (msg.triggered_alerts && msg.triggered_alerts.length > 0) {
              showToast(`🔔 พบสัญญาณใหม่ ${msg.triggered_alerts.length} รายการ!`);
            }
          }
        } catch (_) {}
      };
      ws.onclose = () => {
        setTimeout(connectWebSocket, 5000);
      };
    } catch (_) {}
  }

  // ---- Event Wiring ----
  function wireEvents() {
    // Tabs
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    $("brandHomeBtn")?.addEventListener("click", () => switchTab("radar"));
    $("brandHomeBtn")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        switchTab("radar");
      }
    });

    // Quick scan & Auto-scan
    $("quickScanBtn")?.addEventListener("click", async () => {
      const nCoins = state.scanData?.total_scanned || 24;
      showToast(`📡 กำลังสแกนตลาด ${nCoins} คู่เหรียญ...`);
      await loadScan(state.timeframe);
      showToast("✅ สแกนอัปเดตล่าสุดเรียบร้อย!");
    });
    $("toggleAutoScanBtn")?.addEventListener("click", toggleAutoScan);

    // Timeframe buttons
    document.querySelectorAll("#tfGroup .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => loadScan(btn.dataset.tf));
    });

    // Radar filters & sort
    $("radarSearchInput")?.addEventListener("input", renderRadarTable);
    $("radarVerdictFilter")?.addEventListener("change", renderRadarTable);
    $("radarZoneFilter")?.addEventListener("change", renderRadarTable);
    document.querySelectorAll("#radarTable th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (state.sortKey === key) {
          state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
        } else {
          state.sortKey = key;
          state.sortDir = key === "symbol" ? "asc" : "desc";
        }
        renderRadarTable();
      });
    });

    // 1-click "ดูกราฟ" from Radar Table
    $("radarTableBody")?.addEventListener("click", (e) => {
      const btn = e.target.closest(".inspect-coin-btn");
      if (!btn) return;
      state.selectedSymbol = btn.dataset.symbol;
      switchTab("inspector");
    });

    // Tab 2 controls
    $("inspectorSymbolSelect")?.addEventListener("change", (e) => loadCoinInspector(e.target.value, $("inspectorTfSelect").value));
    $("inspectorTfSelect")?.addEventListener("change", (e) => loadCoinInspector($("inspectorSymbolSelect").value, e.target.value));
    $("inspectorTestAlertBtn")?.addEventListener("click", () =>
      sendTestNotification(state.selectedSymbol, $("inspectorTfSelect")?.value || state.timeframe)
    );

    // Tab 3 Backtest controls
    $("btSymbolSelect")?.addEventListener("change", loadBacktest);
    $("btEma200Toggle")?.addEventListener("change", loadBacktest);
    $("btVolToggle")?.addEventListener("change", loadBacktest);
    $("btRsiToggle")?.addEventListener("change", loadBacktest);
    $("btVolThreshold")?.addEventListener("input", (e) => {
      $("btVolThresholdVal").textContent = `${Number(e.target.value).toFixed(1)}x`;
    });
    $("btVolThreshold")?.addEventListener("change", loadBacktest);
    $("runBacktestBtn")?.addEventListener("click", loadBacktest);

    // Tab 4 Alerts
    $("refreshAlertsBtn")?.addEventListener("click", loadAlerts);
    $("alertSearchInput")?.addEventListener("input", loadAlerts);
    $("alertTypeFilter")?.addEventListener("change", loadAlerts);

    // Tab 5 Settings sliders & actions
    const sliderPairs = [
      ["setScanInterval", "setScanIntervalVal", (v) => `${v}s`],
      ["setRsiOversold", "setRsiOversoldVal", (v) => v],
      ["setRsiOverbought", "setRsiOverboughtVal", (v) => v],
      ["setVolSpike", "setVolSpikeVal", (v) => `${Number(v).toFixed(1)}x`],
      ["setMinScore", "setMinScoreVal", (v) => v],
      ["setCooldown", "setCooldownVal", (v) => `${v} นาที`],
    ];
    sliderPairs.forEach(([inId, outId, fmt]) => {
      $(inId)?.addEventListener("input", (e) => {
        $(outId).textContent = fmt(e.target.value);
      });
    });

    $("saveAllSettingsBtn")?.addEventListener("click", saveSettings);
    $("saveWatchlistBtn")?.addEventListener("click", saveWatchlist);
    $("sendTestNotifyBtn")?.addEventListener("click", () => sendTestNotification());

    $("watchlistGrid")?.addEventListener("change", (e) => {
      if (!e.target.classList.contains("wl-checkbox")) return;
      const chip = e.target.closest(".wl-chip");
      if (chip) chip.classList.toggle("enabled", e.target.checked);
      const cnt = document.querySelectorAll(".wl-checkbox:checked").length;
      $("wlCountBadge").textContent = cnt;
    });

    $("wlSelectAllBtn")?.addEventListener("click", () => {
      state.watchlist.forEach((c) => (c.enabled = true));
      renderWatchlistGrid();
    });
    $("wlTop10Btn")?.addEventListener("click", () => {
      state.watchlist.forEach((c, i) => (c.enabled = i < 10));
      renderWatchlistGrid();
    });

    // About Modal
    $("aboutBtn")?.addEventListener("click", () => {
      $("aboutModal").hidden = false;
    });
    $("closeAboutBtn")?.addEventListener("click", () => {
      $("aboutModal").hidden = true;
    });
    $("aboutModal")?.addEventListener("click", (e) => {
      if (e.target.id === "aboutModal") $("aboutModal").hidden = true;
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && $("aboutModal") && !$("aboutModal").hidden) {
        $("aboutModal").hidden = true;
      }
    });

    state.lastCompactMode = isCompactViewport();
    window.addEventListener("resize", () => {
      const compactNow = isCompactViewport();
      if (compactNow !== state.lastCompactMode) {
        state.lastCompactMode = compactNow;
        if (state.activeTab === "inspector" && state.inspectorData) {
          renderInspectorChart(state.inspectorData);
        } else if (state.activeTab === "backtest" && state.backtestData) {
          renderBacktestCharts(state.backtestData);
        }
      }
      resizeVisibleCharts();
    });
  }

  // ---- Boot ----
  async function boot() {
    wireEvents();
    connectWebSocket();
    try {
      const cfg = await apiJson("/api/settings");
      state.settings = cfg;
      state.timeframe = cfg.timeframe || "1h";
      syncDynamicThresholdLabels();
    } catch (_) {}
    await loadScan(state.timeframe);
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
