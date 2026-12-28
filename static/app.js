/* ==========================================================================
   StupidBot Radar v1.1.0 — Compact Fintech Dashboard + Local Apache ECharts 5
   ========================================================================== */

(() => {
  const FONT_FAMILY = "'Prompt', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";

  const PALETTE = {
    textPrimary: "#111827",
    textSecondary: "#6B7280",
    textMuted: "#9CA3AF",
    gridLine: "#F1F5F9",
    axisLine: "#E5E7EB",
    cobalt: "#1E40AF",
    bull: "#047857",
    bear: "#B91C1C",
    warn: "#B45309",
    slate: "#475569",
    slateLight: "#94A3B8",
    volNormal: "#CBD5E1",
  };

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
    wsRetryMs: 2500,
    wsReconnectTimer: null,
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

  function debounce(fn, waitMs = 220) {
    let timer = null;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), waitMs);
    };
  }

  function parseNumOrDefault(val, fallback) {
    if (val === null || val === undefined || String(val).trim() === "") return fallback;
    const n = Number(val);
    return Number.isFinite(n) ? n : fallback;
  }

  function syncDynamicThresholdLabels() {
    const volThr = parseNumOrDefault(state.settings?.volume_spike_threshold, 1.8).toFixed(1);
    const kpiLbl = $("kpiVolLabel");
    if (kpiLbl) kpiLbl.textContent = `Volume >=${volThr}x`;
    const optLbl = $("optVolSpikeFilter");
    if (optLbl) optLbl.textContent = `Volume พุ่ง >=${volThr}x`;
    const inspSub = $("inspChartSub");
    if (inspSub) {
      inspSub.textContent = `พื้นเขียว = CDC Bullish · พื้นแดง = CDC Bearish · แท่งเขียว = Volume >= ${volThr}x SMA20`;
    }
    const btSlider = $("btVolThreshold");
    const btVal = $("btVolThresholdVal");
    if (btSlider && btVal && !state.backtestData) {
      const clamped = Math.min(3.5, Math.max(1.0, parseNumOrDefault(volThr, 1.8)));
      btSlider.value = clamped.toFixed(1);
      btVal.textContent = `${clamped.toFixed(1)}x`;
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

  function fmtPrice(v, quote = "USDT") {
    const n = parseNumOrDefault(v, 0);
    const prefix = String(quote || "USDT").toUpperCase() === "THB" ? "฿" : "$";
    if (n === 0) return prefix + "0";
    if (n < 0.001) return prefix + n.toFixed(8);
    if (n < 1) return prefix + n.toFixed(4);
    if (n < 100) return prefix + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 3 });
    return prefix + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function fmtAxisPrice(v, quote = "USDT", compact = false) {
    const n = parseNumOrDefault(v, 0);
    const prefix = String(quote || "USDT").toUpperCase() === "THB" ? "฿" : "$";
    if (n === 0) return prefix + "0";
    if (n < 0.0001) return compact ? prefix + n.toExponential(1) : prefix + n.toFixed(8);
    if (n < 0.001) return prefix + n.toFixed(7);
    if (n < 1) return prefix + n.toFixed(4);
    if (n < 100) return prefix + n.toFixed(2);
    if (compact && n >= 1000000) return prefix + (n / 1000000).toFixed(2) + "M";
    if (compact && n >= 10000) return prefix + (n / 1000).toFixed(1) + "k";
    return prefix + Math.round(n).toLocaleString("en-US");
  }

  function fmtCompactVolume(v) {
    const n = parseNumOrDefault(v, 0);
    const abs = Math.abs(n);
    if (abs >= 1e12) return (n / 1e12).toFixed(1) + "T";
    if (abs >= 1e9) return (n / 1e9).toFixed(1) + "B";
    if (abs >= 1e6) return (n / 1e6).toFixed(1) + "M";
    if (abs >= 1e3) return (n / 1e3).toFixed(1) + "K";
    return Math.round(n).toString();
  }

  function fmtCompactDollar(v) {
    const n = parseNumOrDefault(v, 0);
    if (Math.abs(n) >= 1000) return "$" + (n / 1000).toFixed(1) + "k";
    return "$" + Math.round(n).toLocaleString("en-US");
  }

  function fmtPct(v) {
    const n = parseNumOrDefault(v, 0);
    return (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
  }

  function verdictClass(verdict) {
    return "verdict-" + String(verdict || "NEUTRAL").replace(/\s+/g, "_");
  }

  function buildSparklineSvg(values) {
    if (!Array.isArray(values) || values.length < 2) return "";
    const w = 68;
    const h = 22;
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
    const stroke = up ? PALETTE.bull : PALETTE.bear;
    const chg = values[0] > 0 ? ((values[values.length - 1] / values[0] - 1) * 100).toFixed(2) : "0.00";
    return `<svg class="spark-svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none" role="img" aria-label="24-bar trend ${chg}%"><title>24-bar trend: ${up ? "+" : ""}${chg}%</title><polyline points="${pts}" stroke="${stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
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
      let detailMsg = "";
      try {
        const errJson = await resp.json();
        if (typeof errJson?.detail === "string") {
          detailMsg = errJson.detail;
        } else if (Array.isArray(errJson?.detail) && errJson.detail.length) {
          detailMsg = errJson.detail.map((e) => e.msg || JSON.stringify(e)).join("; ");
        }
      } catch (_) {
        try {
          detailMsg = (await resp.text()).slice(0, 140);
        } catch (__) {}
      }
      throw new Error(`HTTP ${resp.status}: ${detailMsg || resp.statusText}`);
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

  function syncSortHeaders() {
    document.querySelectorAll("#radarTable th.sortable").forEach((th) => {
      const isCurrent = th.dataset.sort === state.sortKey;
      th.classList.toggle("sort-asc", isCurrent && state.sortDir === "asc");
      th.classList.toggle("sort-desc", isCurrent && state.sortDir === "desc");
      th.setAttribute("aria-sort", isCurrent ? (state.sortDir === "asc" ? "ascending" : "descending") : "none");
    });
  }

  function renderScanDashboard(data) {
    if (!data) return;
    const sum = data.summary || {};
    const scannedAt = String(data.scanned_at || "—");
    $("lastScanTime").textContent = scannedAt.replace(" ICT", "");

    const srcLabels = {
      binance: "Binance Live",
      bitkub: "Bitkub Live (THB)",
      offline_sim: "Offline Dataset",
    };
    const srcBadge = $("dataSourceBadge");
    if (srcBadge) {
      srcBadge.textContent = srcLabels[data.data_source] || data.data_source;
      const bd = data.source_breakdown || {};
      const bdText = Object.entries(bd)
        .map(([k, v]) => `${srcLabels[k] || k}: ${v}`)
        .join(" · ");
      if (bdText) srcBadge.title = bdText;
    }

    $("kpiTotalCoins").textContent = sum.total_coins ?? 0;
    $("kpiStrongBuy").textContent = sum.strong_buy_count ?? 0;
    $("kpiGreenZone").textContent = sum.green_zone_count ?? 0;
    $("kpiVolSpikes").textContent = sum.volume_spike_count ?? 0;
    $("kpiRsiAlerts").textContent = sum.rsi_alert_count ?? 0;
    $("kpiTopCoin").textContent = `${sum.top_opportunity || "BTC"} (${sum.top_opportunity_score ?? 0})`;
    $("kpiAvgScore").textContent = `เฉลี่ย ${sum.avg_radar_score ?? 50}`;

    const quoteMap = {};
    (data.coins || []).forEach((c) => {
      quoteMap[c.symbol] = c.quote_currency || (c.data_source === "bitkub" ? "THB" : "USDT");
    });
    populateSymbolSelects((data.coins || []).map((c) => c.symbol), quoteMap);
    syncSortHeaders();
    renderRadarTable();
  }

  function populateSymbolSelects(symbols, quoteMap = {}) {
    const syms = symbols.length ? symbols : ["BTC", "ETH", "SOL", "BNB", "LINK", "AVAX"];
    const uniqueSorted = [...new Set(syms)];
    ["inspectorSymbolSelect", "btSymbolSelect", "testNotifySymbol"].forEach((id) => {
      const sel = $(id);
      if (!sel) return;
      const prev = sel.value || (id === "btSymbolSelect" ? state.btSymbol : state.selectedSymbol);
      const labelsWanted = uniqueSorted.map((s) =>
        id === "btSymbolSelect" ? `${s}/USDT` : `${s}/${quoteMap[s] || "USDT"}`
      );
      const currentVals = [...sel.options].map((o) => o.value);
      const currentLabels = [...sel.options].map((o) => o.textContent);
      const same =
        currentVals.length === uniqueSorted.length &&
        currentVals.every((v, i) => v === uniqueSorted[i] && currentLabels[i] === labelsWanted[i]);
      if (same) return;

      sel.innerHTML = "";
      uniqueSorted.forEach((s, idx) => {
        const opt = document.createElement("option");
        opt.value = s;
        opt.textContent = labelsWanted[idx];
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

    $("radarShowingCount").textContent = `${rows.length} / ${(state.scanData.coins || []).length} เหรียญ`;

    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="11" class="empty-cell">ไม่พบเหรียญที่ตรงกับเงื่อนไข</td></tr>`;
      return;
    }

    const rsiOs = parseNumOrDefault(state.settings?.rsi_oversold, 30);
    const rsiOb = parseNumOrDefault(state.settings?.rsi_overbought, 70);

    tbody.innerHTML = rows
      .map((r) => {
        const quote = r.quote_currency || (r.data_source === "bitkub" ? "THB" : "USDT");
        const pctCls = r.change_24h_pct >= 0 ? "pct-up" : "pct-dn";
        const flipBadge = r.fresh_buy
          ? `<span class="flip-badge">เขียวแรก</span>`
          : r.fresh_sell
          ? `<span class="flip-badge">แดงแรก</span>`
          : "";
        const emaBadge = r.above_ema200
          ? `<span class="ema-pill ema-above">เหนือ</span>`
          : `<span class="ema-pill ema-below">ใต้</span>`;
        const rsiColor = r.rsi <= rsiOs ? PALETTE.bull : r.rsi >= rsiOb ? PALETTE.bear : PALETTE.textPrimary;
        const divBadge =
          r.rsi_divergence && r.rsi_divergence !== "NONE"
            ? `<span class="div-tag div-${escapeHtml(r.rsi_divergence)}">${r.rsi_divergence === "BULLISH" ? "BULL" : "BEAR"}</span>`
            : "";
        const volCls = r.volume_spike ? "vol-badge vol-hot" : "vol-badge vol-normal";
        const scoreColor = r.radar_score >= 75 ? PALETTE.bull : r.radar_score >= 60 ? PALETTE.cobalt : r.radar_score <= 30 ? PALETTE.bear : PALETTE.slate;

        const symSafe = escapeHtml(r.symbol);
        const nameSafe = escapeHtml(r.name);
        const zoneSafe = escapeHtml(r.cdc_zone);
        const verdictSafe = escapeHtml(r.verdict);
        const quoteTag = quote === "THB" ? `<span class="quote-tag">THB</span>` : "";

        return `
          <tr>
            <td>
              <div class="coin-cell">
                <span class="coin-sym">${symSafe}</span>
                <span class="coin-meta">${nameSafe}</span>
              </div>
            </td>
            <td class="text-right num"><strong>${fmtPrice(r.price, quote)}</strong>${quoteTag}</td>
            <td class="text-right"><span class="pct-pill ${pctCls}">${fmtPct(r.change_24h_pct)}</span></td>
            <td class="text-center">${buildSparklineSvg(r.sparkline)}</td>
            <td><span class="zone-pill zone-${zoneSafe}">${zoneSafe}</span>${flipBadge}</td>
            <td class="text-center">${emaBadge}</td>
            <td>
              <div class="rsi-cell">
                <span class="num" style="min-width:30px;font-weight:600;color:${rsiColor}">${r.rsi.toFixed(1)}</span>
                <span class="rsi-bar-bg"><span class="rsi-bar-fill" style="width:${Math.min(100, r.rsi)}%;background:${rsiColor}"></span></span>
                ${divBadge}
              </div>
            </td>
            <td class="text-right"><span class="${volCls}">${r.volume_ratio.toFixed(2)}x</span></td>
            <td class="text-right">
              <div class="score-chip">
                <span style="color:${scoreColor}">${r.radar_score.toFixed(1)}</span>
                <span class="score-bar"><span style="width:${r.radar_score}%;background:${scoreColor}"></span></span>
              </div>
            </td>
            <td><span class="verdict-pill ${verdictClass(r.verdict)}">${verdictSafe}</span></td>
            <td class="text-right">
              <button class="inspect-link-btn inspect-coin-btn" data-symbol="${symSafe}" type="button">ดูกราฟ</button>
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
    const quote = data.quote_currency || (data.data_source === "bitkub" ? "THB" : "USDT");

    $("inspSymbolTitle").textContent = `${data.symbol}/${quote} (${data.timeframe})`;
    $("inspCoinName").textContent = `${data.name} · ${data.category}`;
    $("inspPrice").textContent = fmtPrice(l.price, quote);

    const pctEl = $("inspChangePct");
    pctEl.textContent = fmtPct(l.change_24h_pct);
    pctEl.className = "pct-pill num " + (l.change_24h_pct >= 0 ? "pct-up" : "pct-dn");

    const vEl = $("inspVerdictPill");
    vEl.textContent = `${l.verdict} · ${l.verdict_th}`;
    vEl.className = "verdict-pill " + verdictClass(l.verdict);

    $("inspScoreVal").textContent = `${l.radar_score.toFixed(1)} / 100`;
    $("inspCdcZone").innerHTML = `<span class="zone-pill zone-${escapeHtml(l.cdc_zone)}">${escapeHtml(l.cdc_zone)}</span> ${escapeHtml(l.cdc_zone_th)}`;
    $("inspEma200").textContent = `${l.above_ema200 ? "เหนือ" : "ใต้"} (${fmtPrice(l.ema200, quote)})`;
    $("inspRsi").textContent = `${l.rsi.toFixed(1)} (${l.rsi_status})`;
    $("inspDiv").textContent = l.rsi_divergence === "NONE" ? "ไม่มี" : l.rsi_divergence_th;
    $("inspVolRatio").textContent = `${l.volume_ratio.toFixed(2)}x SMA20${l.volume_spike ? " (Spike)" : ""}`;

    const tags = l.triggers && l.triggers.length ? l.triggers : ["รอสัญญาณยืนยัน"];
    $("inspTriggerTags").innerHTML = tags.map((t) => `<span class="trigger-tag">${escapeHtml(t)}</span>`).join("");
    $("inspChartHeading").textContent = `${data.symbol}/${quote} [${data.timeframe}] — CDC V3 · EMA 12 / 26 / 200 · RSI & Volume`;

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

  function selectVolumeSpikeLabelIndices(ratios, threshold, minGap = 10) {
    const picked = new Set();
    const n = ratios.length;
    if (!n) return picked;

    // Candidate spike bars sorted by strongest spike first
    const spikes = [];
    for (let i = 0; i < n; i++) {
      if (ratios[i] >= threshold) {
        spikes.push({ i, r: ratios[i] });
      }
    }
    if (!spikes.length) return picked;

    // Always highlight the most recent spike bar if within the last 3 bars
    const lastSpike = spikes[spikes.length - 1];
    if (lastSpike.i >= n - 3) {
      picked.add(lastSpike.i);
    }

    // Greedily pick strongest remaining non-overlapping spikes (max 8 labels)
    spikes.sort((a, b) => b.r - a.r);
    for (const sp of spikes) {
      if (picked.size >= 8) break;
      let tooClose = false;
      for (const idx of picked) {
        if (Math.abs(sp.i - idx) < minGap) {
          tooClose = true;
          break;
        }
      }
      if (!tooClose) picked.add(sp.i);
    }
    return picked;
  }

  function renderInspectorChart(data) {
    const ch = getOrInitChart("inspectorMainChart");
    if (!ch) return;
    const compact = isCompactViewport();
    const c = data.chart;
    const quote = data.quote_currency || (data.data_source === "bitkub" ? "THB" : "USDT");
    const ccySymbol = String(quote).toUpperCase() === "THB" ? "฿" : "$";
    const labels = c.timestamps.map((t) => t.slice(5));
    const volThr = parseNumOrDefault(state.settings?.volume_spike_threshold, 1.8);
    const rsiOver = parseNumOrDefault(state.settings?.rsi_overbought, 70);
    const rsiUnder = parseNumOrDefault(state.settings?.rsi_oversold, 30);

    const markAreaData = (c.zone_areas || []).map((a) => [
      {
        xAxis: a.start_time.slice(5),
        itemStyle: {
          color: a.zone === "GREEN" ? "rgba(4, 120, 87, 0.06)" : "rgba(185, 28, 28, 0.05)",
        },
      },
      { xAxis: a.end_time.slice(5) },
    ]);

    const gap = compact ? 16 : 9;
    const buyList = thinMarkers(c.buy_markers, gap);
    const sellList = thinMarkers(c.sell_markers, gap);

    // Find exact period High & Low bars for non-overlapping price callout badges
    let maxIdx = 0;
    let minIdx = 0;
    for (let i = 1; i < c.close.length; i++) {
      if (c.close[i] > c.close[maxIdx]) maxIdx = i;
      if (c.close[i] < c.close[minIdx]) minIdx = i;
    }

    const markPoints = [
      ...buyList.map((m) => ({
        name: "BUY",
        coord: [m.time.slice(5), m.price],
        value: "B",
        symbol: "roundRect",
        symbolSize: compact ? [18, 16] : [22, 17],
        symbolOffset: [0, -13],
        itemStyle: { color: "#ECFDF5", borderColor: "#047857", borderWidth: 1.2 },
        label: { color: "#047857", fontSize: 9.5, fontWeight: 700, fontFamily: FONT_FAMILY },
      })),
      ...sellList.map((m) => ({
        name: "SELL",
        coord: [m.time.slice(5), m.price],
        value: "S",
        symbol: "roundRect",
        symbolSize: compact ? [18, 16] : [22, 17],
        symbolOffset: [0, 13],
        itemStyle: { color: "#FEF2F2", borderColor: "#B91C1C", borderWidth: 1.2 },
        label: { color: "#B91C1C", fontSize: 9.5, fontWeight: 700, fontFamily: FONT_FAMILY },
      })),
    ];

    if (labels.length > 0) {
      markPoints.push(
        {
          name: "High",
          coord: [labels[maxIdx], c.close[maxIdx]],
          value: `H ${fmtAxisPrice(c.close[maxIdx], quote, compact)}`,
          symbol: "circle",
          symbolSize: 6,
          itemStyle: { color: PALETTE.bull, borderColor: "#FFFFFF", borderWidth: 1.5 },
          label: {
            show: true,
            position: "top",
            distance: 5,
            backgroundColor: "#ECFDF5",
            borderColor: "#A7F3D0",
            borderWidth: 1,
            borderRadius: 4,
            padding: [2, 5],
            color: PALETTE.bull,
            fontSize: compact ? 8.5 : 10,
            fontWeight: 700,
            fontFamily: FONT_FAMILY,
          },
        },
        {
          name: "Low",
          coord: [labels[minIdx], c.close[minIdx]],
          value: `L ${fmtAxisPrice(c.close[minIdx], quote, compact)}`,
          symbol: "circle",
          symbolSize: 6,
          itemStyle: { color: PALETTE.bear, borderColor: "#FFFFFF", borderWidth: 1.5 },
          label: {
            show: true,
            position: "bottom",
            distance: 5,
            backgroundColor: "#FEF2F2",
            borderColor: "#FECACA",
            borderWidth: 1,
            borderRadius: 4,
            padding: [2, 5],
            color: PALETTE.bear,
            fontSize: compact ? 8.5 : 10,
            fontWeight: 700,
            fontFamily: FONT_FAMILY,
          },
        }
      );
    }

    const spikeLabelSet = selectVolumeSpikeLabelIndices(c.volume_ratio || [], volThr, compact ? 18 : 10);
    const volData = c.volume.map((v, i) => {
      const ratio = parseNumOrDefault(c.volume_ratio[i], 1);
      const isHot = ratio >= volThr;
      return {
        value: v,
        itemStyle: {
          color: isHot ? PALETTE.bull : PALETTE.volNormal,
          borderRadius: [2, 2, 0, 0],
        },
        label: spikeLabelSet.has(i)
          ? {
              show: true,
              position: "top",
              distance: 2,
              formatter: `${ratio.toFixed(1)}x`,
              color: PALETTE.bull,
              fontSize: compact ? 8 : 9.5,
              fontWeight: 700,
              fontFamily: FONT_FAMILY,
            }
          : { show: false },
      };
    });

    const gLeft = compact ? 54 : 74;
    const gRight = compact ? 66 : 112;

    ch.setOption(
      {
        animationDuration: 280,
        textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textSecondary },
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "cross", lineStyle: { color: "#CBD5E1" }, crossStyle: { color: "#CBD5E1" } },
          confine: true,
          backgroundColor: "#FFFFFF",
          borderColor: PALETTE.axisLine,
          borderWidth: 1,
          textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textPrimary, fontSize: 12 },
          valueFormatter: (val) => (typeof val === "number" ? val.toLocaleString("en-US", { maximumFractionDigits: 8 }) : val),
        },
        axisPointer: { link: [{ xAxisIndex: "all" }] },
        grid: [
          { left: gLeft, right: gRight, top: 28, height: "49%" },
          { left: gLeft, right: gRight, top: "61%", height: "16%" },
          { left: gLeft, right: gRight, top: "81%", height: "13%" },
        ],
        xAxis: [
          { type: "category", data: labels, gridIndex: 0, axisLabel: { show: false }, axisLine: { lineStyle: { color: PALETTE.axisLine } }, axisTick: { show: false } },
          { type: "category", data: labels, gridIndex: 1, axisLabel: { show: false }, axisLine: { lineStyle: { color: PALETTE.axisLine } }, axisTick: { show: false } },
          { type: "category", data: labels, gridIndex: 2, axisLabel: { fontSize: compact ? 9.5 : 11, color: PALETTE.textSecondary, hideOverlap: true }, axisLine: { lineStyle: { color: PALETTE.axisLine } } },
        ],
        yAxis: [
          {
            name: `ราคา (${ccySymbol})`,
            nameLocation: "end",
            nameGap: 10,
            nameTextStyle: { fontSize: compact ? 9.5 : 10.5, fontWeight: 600, color: PALETTE.textSecondary, align: "right", fontFamily: FONT_FAMILY },
            scale: true,
            gridIndex: 0,
            splitLine: { lineStyle: { color: PALETTE.gridLine } },
            axisLabel: { fontSize: compact ? 9.5 : 11, color: PALETTE.textSecondary, formatter: (v) => fmtAxisPrice(v, quote, compact) },
          },
          {
            name: "RSI",
            nameLocation: "middle",
            nameGap: compact ? 32 : 42,
            nameTextStyle: { fontSize: 10, fontWeight: 600, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
            min: 0,
            max: 100,
            interval: 35,
            gridIndex: 1,
            splitLine: { lineStyle: { color: PALETTE.gridLine } },
            axisLabel: { fontSize: 10, color: PALETTE.textSecondary },
          },
          {
            name: "Vol",
            nameLocation: "middle",
            nameGap: compact ? 32 : 42,
            nameTextStyle: { fontSize: 10, fontWeight: 600, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
            scale: true,
            gridIndex: 2,
            splitNumber: 2,
            splitLine: { lineStyle: { color: PALETTE.gridLine } },
            axisLabel: { show: true, fontSize: compact ? 8.5 : 9.5, color: PALETTE.textMuted, formatter: (v) => fmtCompactVolume(v) },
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
            lineStyle: { width: 2.0, color: PALETTE.cobalt },
            endLabel: {
              show: true,
              distance: 4,
              formatter: (p) => fmtAxisPrice(p.value, quote, compact),
              backgroundColor: PALETTE.cobalt,
              color: "#FFFFFF",
              padding: [2, 5],
              borderRadius: 4,
              fontSize: compact ? 8.5 : 10,
              fontWeight: 700,
              fontFamily: FONT_FAMILY,
            },
            labelLayout: { moveOverlap: "shiftY", hideOverlap: true },
            markArea: { silent: true, data: markAreaData },
            markPoint: { data: markPoints, animation: false },
          },
          {
            name: "EMA 12",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.ema12,
            showSymbol: false,
            lineStyle: { width: 1.3, color: PALETTE.bull },
            endLabel: {
              show: !compact,
              distance: 4,
              formatter: (p) => `E12 ${fmtAxisPrice(p.value, quote, true)}`,
              color: PALETTE.bull,
              backgroundColor: "#ECFDF5",
              borderColor: "#A7F3D0",
              borderWidth: 1,
              padding: [1, 4],
              borderRadius: 3,
              fontSize: 9,
              fontWeight: 600,
              fontFamily: FONT_FAMILY,
            },
            labelLayout: { moveOverlap: "shiftY", hideOverlap: true },
          },
          {
            name: "EMA 26",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.ema26,
            showSymbol: false,
            lineStyle: { width: 1.3, color: PALETTE.bear },
            endLabel: {
              show: !compact,
              distance: 4,
              formatter: (p) => `E26 ${fmtAxisPrice(p.value, quote, true)}`,
              color: PALETTE.bear,
              backgroundColor: "#FEF2F2",
              borderColor: "#FECACA",
              borderWidth: 1,
              padding: [1, 4],
              borderRadius: 3,
              fontSize: 9,
              fontWeight: 600,
              fontFamily: FONT_FAMILY,
            },
            labelLayout: { moveOverlap: "shiftY", hideOverlap: true },
          },
          {
            name: "EMA 200",
            type: "line",
            xAxisIndex: 0,
            yAxisIndex: 0,
            data: c.ema200,
            showSymbol: false,
            lineStyle: { width: 1.5, type: "dashed", color: "#334155" },
            endLabel: {
              show: true,
              distance: 4,
              formatter: (p) => `${compact ? "E200" : "EMA200"} ${fmtAxisPrice(p.value, quote, true)}`,
              backgroundColor: "#F1F5F9",
              borderColor: "#94A3B8",
              borderWidth: 1,
              color: "#1E293B",
              padding: [2, 4],
              borderRadius: 3,
              fontSize: compact ? 8 : 9.5,
              fontWeight: 600,
              fontFamily: FONT_FAMILY,
            },
            labelLayout: { moveOverlap: "shiftY", hideOverlap: true },
          },
          {
            name: "RSI (14)",
            type: "line",
            xAxisIndex: 1,
            yAxisIndex: 1,
            data: c.rsi,
            showSymbol: false,
            lineStyle: { width: 1.6, color: PALETTE.cobalt },
            endLabel: {
              show: true,
              distance: 4,
              formatter: (p) => `RSI ${parseNumOrDefault(p.value, 50).toFixed(1)}`,
              backgroundColor: "#EFF6FF",
              borderColor: "#BFDBFE",
              borderWidth: 1,
              color: PALETTE.cobalt,
              padding: [2, 5],
              borderRadius: 3,
              fontSize: compact ? 8.5 : 9.5,
              fontWeight: 700,
              fontFamily: FONT_FAMILY,
            },
            labelLayout: { hideOverlap: true },
            markLine: {
              silent: true,
              symbol: "none",
              lineStyle: { type: "dashed", width: 1 },
              data: [
                {
                  yAxis: rsiOver,
                  lineStyle: { color: "#FCA5A5" },
                  label: {
                    show: true,
                    position: "insideStartTop",
                    formatter: `OB ${rsiOver}`,
                    fontSize: compact ? 8.5 : 9.5,
                    fontWeight: 600,
                    color: PALETTE.bear,
                    fontFamily: FONT_FAMILY,
                  },
                },
                {
                  yAxis: rsiUnder,
                  lineStyle: { color: "#6EE7B7" },
                  label: {
                    show: true,
                    position: "insideStartBottom",
                    formatter: `OS ${rsiUnder}`,
                    fontSize: compact ? 8.5 : 9.5,
                    fontWeight: 600,
                    color: PALETTE.bull,
                    fontFamily: FONT_FAMILY,
                  },
                },
              ],
            },
          },
          {
            name: "Volume",
            type: "bar",
            xAxisIndex: 2,
            yAxisIndex: 2,
            data: volData,
            barMaxWidth: 7,
            labelLayout: { hideOverlap: true },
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
    const btn = $("runBacktestBtn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "กำลังคำนวณ...";
    }
    const payload = {
      symbol: sym,
      use_ema200_filter: $("btEma200Toggle")?.checked ?? true,
      use_volume_filter: $("btVolToggle")?.checked ?? true,
      use_rsi_filter: $("btRsiToggle")?.checked ?? true,
      volume_spike_threshold: parseNumOrDefault($("btVolThreshold")?.value, 1.8),
      rsi_oversold: parseNumOrDefault(state.settings?.rsi_oversold, 30),
      rsi_overbought: parseNumOrDefault(state.settings?.rsi_overbought, 70),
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
    } finally {
      if (btn && reqId === state.reqSeq.backtest) {
        btn.disabled = false;
        btn.textContent = "รัน Backtest";
      }
    }
  }

  function renderBacktestSummaryCards(data) {
    const container = $("btStrategyCards");
    if (!container) return;
    container.innerHTML = (data.strategies || [])
      .map((s) => {
        const isWinner = s.key === "radar_pro";
        const retColor = s.net_return_pct >= 0 ? PALETTE.bull : PALETTE.bear;
        return `
          <div class="card strat-card ${isWinner ? "winner" : ""}">
            <div class="strat-head">
              <div class="strat-name">${escapeHtml(s.name)}</div>
              ${isWinner ? `<span class="strat-tag">แนะนำ</span>` : ""}
            </div>
            <div class="strat-sub">${escapeHtml(s.name_th)}</div>
            <div class="strat-ret" style="color:${retColor}">${fmtPct(s.net_return_pct)}</div>
            <div class="strat-metrics">
              <div><span>Win Rate</span><strong>${s.win_rate_pct}%</strong></div>
              <div><span>PF</span><strong>${s.profit_factor}</strong></div>
              <div><span>Sharpe</span><strong>${s.sharpe_ratio}</strong></div>
              <div><span>Max DD</span><strong>-${s.max_drawdown_pct}%</strong></div>
              <div><span>ไม้เทรด</span><strong>${s.total_trades}</strong></div>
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
    const stratMap = {};
    (data.strategies || []).forEach((s) => {
      stratMap[s.key] = s;
    });
    const initCap = parseNumOrDefault(data.initial_capital, 10000);

    // 1. Cumulative Equity Curve (with Initial Capital markLine, Peak markPoint & endLabels)
    const eqCh = getOrInitChart("btEquityChart");
    if (eqCh) {
      const eq = charts.equity_curve;
      const fmtEndRoi = (key, shortTag) => (p) => {
        const val = parseNumOrDefault(p.value, initCap);
        const roi = stratMap[key]?.net_return_pct ?? ((val / initCap - 1) * 100);
        const sign = roi >= 0 ? "+" : "";
        return compact
          ? `${shortTag} ${sign}${roi.toFixed(0)}%`
          : `${shortTag} ${fmtCompactDollar(val)} (${sign}${roi.toFixed(1)}%)`;
      };

      const proSeries = eq.radar_pro || [];
      let proPeakIdx = 0;
      for (let i = 1; i < proSeries.length; i++) {
        if (parseNumOrDefault(proSeries[i], 0) > parseNumOrDefault(proSeries[proPeakIdx], 0)) {
          proPeakIdx = i;
        }
      }
      const peakNearRight = proSeries.length > 0 && proPeakIdx >= proSeries.length * 0.68;

      eqCh.setOption(
        {
          animationDuration: 300,
          textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textSecondary },
          color: [PALETTE.bull, PALETTE.cobalt, PALETTE.warn, PALETTE.slateLight],
          tooltip: {
            trigger: "axis",
            confine: true,
            backgroundColor: "#FFFFFF",
            borderColor: PALETTE.axisLine,
            valueFormatter: (v) => "$" + parseNumOrDefault(v, 0).toLocaleString("en-US", { maximumFractionDigits: 0 }),
          },
          legend: {
            bottom: 2,
            itemGap: compact ? 8 : 14,
            itemWidth: compact ? 14 : 18,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10 : 11.5, color: PALETTE.textSecondary },
          },
          grid: { left: compact ? 52 : 66, right: compact ? 76 : 146, top: 42, bottom: compact ? 64 : 46 },
          xAxis: {
            type: "category",
            data: eq.dates,
            axisLine: { lineStyle: { color: PALETTE.axisLine } },
            axisLabel: { fontSize: compact ? 9.5 : 11, color: PALETTE.textSecondary, hideOverlap: true },
          },
          yAxis: {
            name: "มูลค่าพอร์ต ($)",
            nameLocation: "end",
            nameGap: 12,
            nameTextStyle: { fontSize: compact ? 9.5 : 10.5, fontWeight: 600, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
            type: "value",
            scale: true,
            axisLabel: { fontSize: compact ? 9.5 : 11, color: PALETTE.textSecondary, formatter: (v) => (compact ? fmtCompactDollar(v) : "$" + Number(v).toLocaleString()) },
            splitLine: { lineStyle: { color: PALETTE.gridLine } },
          },
          series: [
            {
              name: "Radar Pro",
              type: "line",
              z: 10,
              data: proSeries,
              showSymbol: false,
              lineStyle: { width: 2.5, color: PALETTE.bull },
              endLabel: {
                show: true,
                distance: compact ? 7 : 10,
                formatter: fmtEndRoi("radar_pro", "Pro"),
                backgroundColor: "#ECFDF5",
                borderColor: "#A7F3D0",
                borderWidth: 1,
                borderRadius: 4,
                padding: [2, 6],
                color: PALETTE.bull,
                fontSize: compact ? 8.5 : 10,
                fontWeight: 700,
                fontFamily: FONT_FAMILY,
              },
              labelLayout: { moveOverlap: "shiftY" },
              markLine: {
                silent: true,
                symbol: "none",
                lineStyle: { type: "dashed", color: "#94A3B8", width: 1.1 },
                label: {
                  show: true,
                  position: "insideEndBottom",
                  distance: 5,
                  formatter: `ทุนเริ่ม $${initCap.toLocaleString()}`,
                  backgroundColor: "rgba(255, 255, 255, 0.94)",
                  borderColor: "#CBD5E1",
                  borderWidth: 1,
                  borderRadius: 4,
                  padding: [2, 6],
                  color: "#475569",
                  fontSize: compact ? 8.5 : 10,
                  fontWeight: 600,
                  fontFamily: FONT_FAMILY,
                },
                data: [{ yAxis: initCap }],
              },
              markPoint: {
                animation: false,
                symbol: "circle",
                symbolSize: 6,
                itemStyle: { color: PALETTE.bull, borderColor: "#FFFFFF", borderWidth: 1.5 },
                data: proSeries.length
                  ? [
                      {
                        name: "Peak",
                        coord: [eq.dates[proPeakIdx], proSeries[proPeakIdx]],
                        value: proSeries[proPeakIdx],
                        label: {
                          show: true,
                          position: "top",
                          distance: 6,
                          align: peakNearRight ? "right" : "center",
                          offset: peakNearRight ? [-6, -2] : [0, -2],
                          formatter: (p) => `Peak ${fmtCompactDollar(p.value)}`,
                          backgroundColor: "rgba(255, 255, 255, 0.96)",
                          borderColor: "#A7F3D0",
                          borderWidth: 1,
                          borderRadius: 4,
                          padding: [2, 6],
                          color: PALETTE.bull,
                          fontSize: compact ? 8.5 : 9.5,
                          fontWeight: 700,
                          fontFamily: FONT_FAMILY,
                        },
                      },
                    ]
                  : [],
              },
            },
            {
              name: "CDC Only",
              type: "line",
              z: 6,
              data: eq.cdc_only,
              showSymbol: false,
              lineStyle: { width: 1.6, color: PALETTE.cobalt },
              endLabel: {
                show: true,
                distance: compact ? 7 : 10,
                formatter: fmtEndRoi("cdc_only", "CDC"),
                backgroundColor: "rgba(255, 255, 255, 0.94)",
                borderRadius: 3,
                padding: [1, 4],
                color: PALETTE.cobalt,
                fontSize: compact ? 8.5 : 9.5,
                fontWeight: 600,
                fontFamily: FONT_FAMILY,
              },
              labelLayout: { moveOverlap: "shiftY" },
            },
            {
              name: "RSI 30/70",
              type: "line",
              z: 5,
              data: eq.rsi_reversion,
              showSymbol: false,
              lineStyle: { width: 1.6, color: PALETTE.warn },
              endLabel: {
                show: true,
                distance: compact ? 7 : 10,
                formatter: fmtEndRoi("rsi_reversion", "RSI"),
                backgroundColor: "rgba(255, 255, 255, 0.94)",
                borderRadius: 3,
                padding: [1, 4],
                color: PALETTE.warn,
                fontSize: compact ? 8.5 : 9.5,
                fontWeight: 600,
                fontFamily: FONT_FAMILY,
              },
              labelLayout: { moveOverlap: "shiftY" },
            },
            {
              name: "Raw EMA",
              type: "line",
              z: 4,
              data: eq.raw_ema,
              showSymbol: false,
              lineStyle: { width: 1.4, type: "dashed", color: PALETTE.slateLight },
              endLabel: {
                show: true,
                distance: compact ? 7 : 10,
                formatter: fmtEndRoi("raw_ema", "EMA"),
                backgroundColor: "rgba(255, 255, 255, 0.94)",
                borderRadius: 3,
                padding: [1, 4],
                color: PALETTE.slate,
                fontSize: compact ? 8.5 : 9.5,
                fontWeight: 600,
                fontFamily: FONT_FAMILY,
              },
              labelLayout: { moveOverlap: "shiftY" },
            },
          ],
        },
        true
      );
    }

    // 2. 4-Strategy Bar Benchmark (Direct % value labels on EVERY bar — zero dropped labels)
    const barCh = getOrInitChart("btBarChart");
    if (barCh) {
      const b = charts.bar_benchmark;
      const allBarVals = [
        ...(b.win_rate_pct || []),
        ...(b.false_avoided_pct || []),
        ...(b.net_return_pct || []),
      ].map((v) => parseNumOrDefault(v, 0));
      const maxVal = Math.max(20, ...allBarVals);
      const minVal = Math.min(0, ...allBarVals);
      const yStep = 20;
      const yMax = Math.ceil((maxVal + 14) / yStep) * yStep;
      const yMin = minVal < 0 ? Math.floor((minVal - 14) / yStep) * yStep : 0;

      const mapBarValues = (arr, showSign = false) =>
        (arr || []).map((raw) => {
          const v = parseNumOrDefault(raw, 0);
          const sign = showSign && v > 0 ? "+" : "";
          return {
            value: v,
            itemStyle: { borderRadius: v < 0 ? [0, 0, 3, 3] : [3, 3, 0, 0] },
            label: {
              show: true,
              position: v < 0 ? "bottom" : "top",
              distance: 4,
              formatter: `${sign}${v.toFixed(compact ? 0 : 1)}%`,
              fontSize: compact ? 8.5 : 9.5,
              fontWeight: 600,
              fontFamily: FONT_FAMILY,
              color: v < 0 ? PALETTE.bear : PALETTE.textPrimary,
              backgroundColor: "rgba(255, 255, 255, 0.85)",
              borderRadius: 2,
              padding: [0, 2],
            },
          };
        });
      const hasNeg = minVal < 0;

      barCh.setOption(
        {
          animationDuration: 300,
          textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textSecondary },
          color: [PALETTE.cobalt, PALETTE.bull, "#64748B"],
          tooltip: {
            trigger: "axis",
            confine: true,
            axisPointer: { type: "shadow" },
            backgroundColor: "#FFFFFF",
            borderColor: PALETTE.axisLine,
            valueFormatter: (v) => `${parseNumOrDefault(v, 0).toFixed(1)}%`,
          },
          legend: {
            bottom: 2,
            itemGap: compact ? 8 : 14,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10 : 11.5, color: PALETTE.textSecondary },
          },
          grid: { left: compact ? 42 : 52, right: compact ? 10 : 18, top: 40, bottom: compact ? 64 : 46 },
          xAxis: {
            type: "category",
            data: ["Raw EMA", "CDC Only", "RSI 30/70", "Radar Pro"],
            axisLine: { lineStyle: { color: PALETTE.axisLine } },
            axisLabel: { fontSize: compact ? 10 : 11.5, fontWeight: 600, color: PALETTE.textPrimary, interval: 0 },
          },
          yAxis: {
            name: "อัตรา (%)",
            nameLocation: "end",
            nameGap: 12,
            nameTextStyle: { fontSize: compact ? 9.5 : 10.5, fontWeight: 600, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
            type: "value",
            min: yMin,
            max: yMax,
            interval: yStep,
            axisLabel: { fontSize: compact ? 9.5 : 11, color: PALETTE.textSecondary, formatter: "{value}%" },
            splitLine: { lineStyle: { color: PALETTE.gridLine } },
          },
          series: [
            {
              name: "Win Rate",
              type: "bar",
              data: mapBarValues(b.win_rate_pct, false),
              barGap: compact ? "22%" : "28%",
              barCategoryGap: compact ? "22%" : "26%",
              barMaxWidth: compact ? 14 : 22,
              labelLayout: { moveOverlap: "shiftY" },
            },
            {
              name: "กรองหลอก",
              type: "bar",
              data: mapBarValues(b.false_avoided_pct, false),
              barGap: compact ? "22%" : "28%",
              barCategoryGap: compact ? "22%" : "26%",
              barMaxWidth: compact ? 14 : 22,
              labelLayout: { moveOverlap: "shiftY" },
            },
            {
              name: "Return สุทธิ",
              type: "bar",
              data: mapBarValues(b.net_return_pct, true),
              barGap: compact ? "22%" : "28%",
              barCategoryGap: compact ? "22%" : "26%",
              barMaxWidth: compact ? 14 : 22,
              labelLayout: { moveOverlap: "shiftY" },
              ...(hasNeg
                ? {
                    markLine: {
                      silent: true,
                      symbol: "none",
                      lineStyle: { color: "#94A3B8", width: 1, type: "solid" },
                      label: { show: false },
                      data: [{ yAxis: 0 }],
                    },
                  }
                : {}),
            },
          ],
        },
        true
      );
    }

    // 3. Signal Quality Attribution Donut (Category + Exact Value/% + Bold Center Summary)
    const donutCh = getOrInitChart("btDonutChart");
    if (donutCh) {
      const dData = charts.donut_attribution || [];
      const totalDonut = dData.reduce((acc, x) => acc + parseNumOrDefault(x.value, 0), 0);
      const avoidedPct = parseNumOrDefault(data.winner?.false_avoided_pct, 0);

      donutCh.setOption(
        {
          animationDuration: 300,
          textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textSecondary },
          color: dData.map((x) => x.color),
          title: {
            text: `${avoidedPct.toFixed(1)}%`,
            subtext: `กรองหลอก\nรวม ${totalDonut} สัญญาณ`,
            left: "center",
            top: compact ? "31%" : "34%",
            itemGap: 2,
            textStyle: {
              fontFamily: FONT_FAMILY,
              fontSize: compact ? 16 : 20,
              fontWeight: 700,
              color: PALETTE.textPrimary,
            },
            subtextStyle: {
              fontFamily: FONT_FAMILY,
              fontSize: compact ? 9.5 : 10.5,
              fontWeight: 500,
              color: PALETTE.textSecondary,
              lineHeight: 14,
            },
          },
          tooltip: {
            trigger: "item",
            confine: true,
            formatter: "{b}: <b>{c}</b> ({d}%)",
            backgroundColor: "#FFFFFF",
            borderColor: PALETTE.axisLine,
          },
          legend: {
            bottom: 2,
            icon: "circle",
            itemWidth: 8,
            itemHeight: 8,
            itemGap: compact ? 6 : 12,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10 : 11.5, color: PALETTE.textSecondary },
          },
          series: [
            {
              name: "Signal Quality",
              type: "pie",
              radius: compact ? ["41%", "56%"] : ["46%", "64%"],
              center: ["50%", compact ? "40%" : "44%"],
              avoidLabelOverlap: true,
              itemStyle: { borderRadius: 4, borderColor: "#FFFFFF", borderWidth: 2 },
              label: {
                show: true,
                formatter: (p) => (p.value > 0 ? `${p.name}\n${p.value} (${Number(p.percent).toFixed(1)}%)` : ""),
                fontSize: compact ? 9.5 : 11,
                fontWeight: 600,
                lineHeight: compact ? 13 : 15,
                color: PALETTE.textPrimary,
                fontFamily: FONT_FAMILY,
              },
              labelLine: {
                show: true,
                length: compact ? 7 : 12,
                length2: compact ? 6 : 10,
                smooth: 0.15,
              },
              labelLayout: { hideOverlap: true },
              data: dData.map((x) => ({ name: x.name, value: x.value })),
            },
          ],
        },
        true
      );
    }

    // 4. Active Signal Trigger Rule Pie (Category + Exact Value/% + Zero Truncation on Mobile)
    const pieCh = getOrInitChart("btPieChart");
    if (pieCh) {
      const pData = charts.pie_triggers || [];
      const compactPieLabel = (name) => {
        if (!compact) return name;
        const raw = String(name || "");
        if (raw.includes("Oversold")) return "RSI Oversold";
        if (raw.startsWith("Volume")) return raw.replace("Volume", "Vol");
        return raw;
      };
      pieCh.setOption(
        {
          animationDuration: 300,
          textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textSecondary },
          color: pData.map((x) => x.color),
          tooltip: {
            trigger: "item",
            confine: true,
            formatter: "{b}: <b>{c}</b> ({d}%)",
            backgroundColor: "#FFFFFF",
            borderColor: PALETTE.axisLine,
          },
          legend: {
            bottom: 2,
            icon: "circle",
            itemWidth: 8,
            itemHeight: 8,
            itemGap: compact ? 6 : 12,
            textStyle: { fontFamily: FONT_FAMILY, fontSize: compact ? 10 : 11.5, color: PALETTE.textSecondary },
          },
          series: [
            {
              name: "Trigger Rule",
              type: "pie",
              radius: compact ? "42%" : "58%",
              center: ["50%", compact ? "41%" : "44%"],
              avoidLabelOverlap: true,
              itemStyle: { borderRadius: 4, borderColor: "#FFFFFF", borderWidth: 2 },
              label: {
                show: true,
                formatter: (p) => {
                  if (!(p.value > 0)) return "";
                  return `${compactPieLabel(p.name)}\n${p.value} (${Number(p.percent).toFixed(1)}%)`;
                },
                fontSize: compact ? 9.5 : 11,
                fontWeight: 600,
                lineHeight: compact ? 13 : 15,
                color: PALETTE.textPrimary,
                fontFamily: FONT_FAMILY,
              },
              labelLine: {
                show: true,
                length: compact ? 6 : 12,
                length2: compact ? 6 : 10,
                smooth: 0.15,
              },
              labelLayout: { hideOverlap: true },
              data: pData.map((x) => ({ name: x.name, value: x.value })),
            },
          ],
        },
        true
      );
    }

    // 5. 7x24 Thailand Time Heatmap (Direct numeric cell labels + Auto High-Contrast Ink + Axis Titles)
    const hmCh = getOrInitChart("btHeatmapChart");
    if (hmCh) {
      const hm = charts.heatmap_th_time;
      const bw = hm.best_window || {};
      $("btBestWindowPill").textContent = `ช่วงเด่น: วัน${bw.day_th || "พ."} ${String(bw.hour ?? 21).padStart(2, "0")}:00 น. (${bw.win_rate ?? 0}%)`;

      const heatmapItems = (hm.cells || []).map((cell) => {
        const [hrIdx, dayIdx, wr, cnt] = cell;
        const wrNum = parseNumOrDefault(wr, 0);
        const showCell = !compact || hrIdx % 2 === 0 || wrNum >= 65;
        return {
          value: [hrIdx, dayIdx, wrNum, cnt],
          label: {
            show: showCell,
            color: wrNum >= 56 ? "#FFFFFF" : "#111827",
          },
        };
      });

      hmCh.setOption(
        {
          animationDuration: 280,
          textStyle: { fontFamily: FONT_FAMILY, color: PALETTE.textSecondary },
          tooltip: {
            position: "top",
            confine: true,
            backgroundColor: "#FFFFFF",
            borderColor: PALETTE.axisLine,
            formatter: (p) => {
              const [hrIdx, dayIdx, wr, cnt] = p.value;
              return `<b>วัน${hm.days_th[dayIdx]} ${hm.hours[hrIdx]} น. (ICT)</b><br/>Win-Rate: <b>${wr}%</b> · สัญญาณ: ${cnt}`;
            },
          },
          grid: { left: compact ? 36 : 52, right: compact ? 8 : 18, top: 24, bottom: compact ? 74 : 66 },
          xAxis: {
            name: "ชั่วโมง (เวลาไทย UTC+7)",
            nameLocation: "middle",
            nameGap: compact ? 22 : 24,
            nameTextStyle: { fontSize: compact ? 9.5 : 10.5, fontWeight: 600, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
            type: "category",
            data: hm.hours,
            splitArea: { show: false },
            axisLine: { lineStyle: { color: PALETTE.axisLine } },
            axisLabel: { fontSize: compact ? 9 : 10.5, color: PALETTE.textSecondary, interval: compact ? 3 : 0 },
          },
          yAxis: {
            name: "วัน",
            nameLocation: "end",
            nameGap: 8,
            nameTextStyle: { fontSize: compact ? 9.5 : 10.5, fontWeight: 600, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
            type: "category",
            data: hm.days_th,
            splitArea: { show: false },
            axisLine: { lineStyle: { color: PALETTE.axisLine } },
            axisLabel: { fontSize: compact ? 10 : 11.5, fontWeight: 600, color: PALETTE.textPrimary },
          },
          visualMap: {
            dimension: 2,
            min: 20,
            max: 80,
            calculable: false,
            orient: "horizontal",
            left: "center",
            bottom: 2,
            itemWidth: compact ? 10 : 12,
            itemHeight: compact ? 90 : 140,
            inRange: {
              color: ["#F8FAFC", "#E2E8F0", "#CBD5E1", "#93C5FD", "#3B82F6", "#047857"],
            },
            text: ["สูง 80%", "ต่ำ 20%"],
            textStyle: { fontSize: compact ? 9.5 : 11, color: PALETTE.textSecondary, fontFamily: FONT_FAMILY },
          },
          series: [
            {
              name: "Win-Rate %",
              type: "heatmap",
              data: heatmapItems,
              itemStyle: { borderColor: "#FFFFFF", borderWidth: 1.5, borderRadius: 2 },
              label: {
                show: true,
                formatter: (p) => `${Math.round(parseNumOrDefault(p.value?.[2], 0))}`,
                fontSize: compact ? 8 : 9.5,
                fontWeight: 600,
                fontFamily: FONT_FAMILY,
              },
              labelLayout: { hideOverlap: true },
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
      $("alertCountLabel").textContent = `${data.count} รายการ`;
      const tbody = $("alertsTableBody");
      if (!data.alerts.length) {
        tbody.innerHTML = `<tr><td colspan="11" class="empty-cell">ไม่พบประวัติแจ้งเตือน</td></tr>`;
        return;
      }
      tbody.innerHTML = data.alerts
        .map(
          (a) => `
          <tr>
            <td class="num" style="font-size:12px;color:#6B7280">${escapeHtml(String(a.created_at).replace("T", " ").slice(0, 19))}</td>
            <td><strong>${escapeHtml(a.symbol)}</strong></td>
            <td>${escapeHtml(a.timeframe)}</td>
            <td><span class="verdict-pill ${verdictClass(a.signal_type)}">${escapeHtml(a.signal_type)}</span></td>
            <td><span class="zone-pill zone-${escapeHtml(a.cdc_zone)}">${escapeHtml(a.cdc_zone)}</span></td>
            <td class="text-right num">${fmtPrice(a.price, a.quote_currency || "USDT")}</td>
            <td class="text-right num">${parseNumOrDefault(a.rsi, 50).toFixed(1)}</td>
            <td class="text-right num">${parseNumOrDefault(a.volume_ratio, 1).toFixed(2)}x</td>
            <td class="text-right num"><strong>${parseNumOrDefault(a.radar_score, 50).toFixed(1)}</strong></td>
            <td><span class="meta-tag">${escapeHtml(a.channels)}</span> <small class="muted-note">${escapeHtml(a.delivery_status)}</small></td>
            <td style="white-space:normal;min-width:240px;font-size:12px;color:#374151">${escapeHtml(a.message)}</td>
          </tr>
        `
        )
        .join("");
    } catch (err) {
      if (reqId !== state.reqSeq.alerts) return;
      showToast("โหลดประวัติแจ้งเตือนไม่สำเร็จ: " + err.message);
    }
  }

  // ---- Tab 5: Settings & Watchlist ----
  function syncSavedSecretBadges(cfg) {
    if ($("tgSavedTag")) $("tgSavedTag").hidden = !cfg?.has_telegram_bot_token;
    if ($("discordSavedTag")) $("discordSavedTag").hidden = !cfg?.has_discord_webhook_url;
    if ($("webhookSavedTag")) $("webhookSavedTag").hidden = !cfg?.has_generic_webhook_url;
  }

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

      syncSavedSecretBadges(cfg);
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
    if (allBtn) allBtn.textContent = `ทั้งหมด (${state.watchlist.length})`;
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
    const rsiOs = parseNumOrDefault($("setRsiOversold").value, 30);
    const rsiOb = parseNumOrDefault($("setRsiOverbought").value, 70);
    if (rsiOs >= rsiOb) {
      showToast("ค่า RSI Oversold ต้องน้อยกว่า RSI Overbought");
      return;
    }
    const body = {
      timeframe: $("setTimeframe").value,
      exchange: $("setExchange").value,
      scan_interval_sec: Math.round(parseNumOrDefault($("setScanInterval").value, 60)),
      rsi_oversold: rsiOs,
      rsi_overbought: rsiOb,
      volume_spike_threshold: parseNumOrDefault($("setVolSpike").value, 1.8),
      min_alert_score: parseNumOrDefault($("setMinScore").value, 72),
      cooldown_minutes: Math.round(parseNumOrDefault($("setCooldown").value, 30)),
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
    const btn = $("saveAllSettingsBtn");
    if (btn) btn.disabled = true;
    try {
      const updated = await apiJson("/api/settings", { method: "PUT", body: JSON.stringify(body) });
      state.settings = updated;
      state.timeframe = updated.timeframe;
      state.backtestData = null; // Ensure Backtest tab reflects updated RSI / Volume settings
      $("setTgToken").value = updated.telegram_bot_token || "";
      $("setDiscordUrl").value = updated.discord_webhook_url || "";
      $("setWebhookUrl").value = updated.generic_webhook_url || "";
      syncSavedSecretBadges(updated);
      syncDynamicThresholdLabels();
      showToast("บันทึกการตั้งค่าแล้ว");
      loadScan(updated.timeframe);
    } catch (err) {
      showToast("บันทึกไม่สำเร็จ: " + err.message);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function saveWatchlist() {
    const checked = [...document.querySelectorAll(".wl-checkbox:checked")].map((el) => el.value);
    if (!checked.length) {
      showToast("กรุณาเลือกเหรียญอย่างน้อย 1 เหรียญ");
      return;
    }
    const btn = $("saveWatchlistBtn");
    if (btn) btn.disabled = true;
    try {
      const data = await apiJson("/api/watchlist", {
        method: "PUT",
        body: JSON.stringify({ enabled_symbols: checked }),
      });
      state.watchlist = data.coins || [];
      renderWatchlistGrid();
      showToast(`บันทึก Watchlist (${data.enabled_count} เหรียญ) แล้ว`);
      loadScan();
    } catch (err) {
      showToast("บันทึก Watchlist ไม่สำเร็จ: " + err.message);
    } finally {
      if (btn) btn.disabled = false;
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
      showToast(`ทดสอบแจ้งเตือน ${sym} สำเร็จ (${res.status})`);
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
      btn.textContent = running ? "หยุด Auto-Scan" : "เปิด Auto-Scan";
      btn.className = running ? "btn btn-danger-soft btn-sm" : "btn btn-outline btn-sm";
    }
    if (dot) {
      dot.classList.toggle("live", running);
      dot.classList.toggle("paused", !running);
    }
    if (lbl) lbl.textContent = running ? "Auto-Scan ทำงาน" : "พร้อมสแกน";
  }

  async function toggleAutoScan() {
    const btn = $("toggleAutoScanBtn");
    if (btn) btn.disabled = true;
    try {
      const endpoint = state.autoRunning ? "/api/scanner/stop" : "/api/scanner/start";
      const st = await apiJson(endpoint, { method: "POST" });
      updateAutoScanUi(st.auto_running);
      showToast(st.auto_running ? "เปิด Auto-Scan แล้ว" : "หยุด Auto-Scan แล้ว");
    } catch (err) {
      showToast("เปลี่ยนสถานะ Auto-Scan ไม่สำเร็จ: " + err.message);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function connectWebSocket() {
    if (state.ws && (state.ws.readyState === WebSocket.OPEN || state.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${location.host}/ws/radar`;
    try {
      const ws = new WebSocket(wsUrl);
      state.ws = ws;
      ws.onopen = () => {
        state.wsRetryMs = 2500;
      };
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.event === "connected" && msg.status) {
            updateAutoScanUi(msg.status.auto_running);
          } else if (msg.event === "scanner_status") {
            updateAutoScanUi(msg.auto_running);
          } else if (msg.event === "scan_update" && msg.scan) {
            // Only overwrite table if matching active timeframe so manual TF browsing isn't clobbered
            if (msg.scan.timeframe === state.timeframe) {
              state.scanData = msg.scan;
              renderScanDashboard(msg.scan);
            }
            if (msg.triggered_alerts && msg.triggered_alerts.length > 0) {
              showToast(`พบสัญญาณใหม่ ${msg.triggered_alerts.length} รายการ`);
            }
          }
        } catch (_) {}
      };
      ws.onclose = () => {
        state.ws = null;
        clearTimeout(state.wsReconnectTimer);
        state.wsReconnectTimer = setTimeout(connectWebSocket, state.wsRetryMs);
        state.wsRetryMs = Math.min(20000, Math.round(state.wsRetryMs * 1.5));
      };
    } catch (_) {}
  }

  // ---- Event Wiring ----
  function wireEvents() {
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

    $("quickScanBtn")?.addEventListener("click", async () => {
      const btn = $("quickScanBtn");
      if (btn) btn.disabled = true;
      try {
        await loadScan(state.timeframe);
        if (state.activeTab === "inspector") {
          await loadCoinInspector(state.selectedSymbol, $("inspectorTfSelect")?.value || state.timeframe);
        } else if (state.activeTab === "alerts") {
          await loadAlerts();
        }
        showToast("อัปเดตข้อมูลสแกนแล้ว");
      } finally {
        if (btn) btn.disabled = false;
      }
    });
    $("toggleAutoScanBtn")?.addEventListener("click", toggleAutoScan);

    document.querySelectorAll("#tfGroup .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => loadScan(btn.dataset.tf));
    });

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
        syncSortHeaders();
        renderRadarTable();
      });
    });

    $("radarTableBody")?.addEventListener("click", (e) => {
      const btn = e.target.closest(".inspect-coin-btn");
      if (!btn) return;
      state.selectedSymbol = btn.dataset.symbol;
      switchTab("inspector");
    });

    $("inspectorSymbolSelect")?.addEventListener("change", (e) => loadCoinInspector(e.target.value, $("inspectorTfSelect").value));
    $("inspectorTfSelect")?.addEventListener("change", (e) => loadCoinInspector($("inspectorSymbolSelect").value, e.target.value));
    $("inspectorTestAlertBtn")?.addEventListener("click", () =>
      sendTestNotification(state.selectedSymbol, $("inspectorTfSelect")?.value || state.timeframe)
    );

    $("btSymbolSelect")?.addEventListener("change", loadBacktest);
    $("btEma200Toggle")?.addEventListener("change", loadBacktest);
    $("btVolToggle")?.addEventListener("change", loadBacktest);
    $("btRsiToggle")?.addEventListener("change", loadBacktest);
    $("btVolThreshold")?.addEventListener("input", (e) => {
      $("btVolThresholdVal").textContent = `${Number(e.target.value).toFixed(1)}x`;
    });
    $("btVolThreshold")?.addEventListener("change", loadBacktest);
    $("runBacktestBtn")?.addEventListener("click", loadBacktest);

    $("refreshAlertsBtn")?.addEventListener("click", loadAlerts);
    $("alertSearchInput")?.addEventListener("input", debounce(loadAlerts, 220));
    $("alertTypeFilter")?.addEventListener("change", loadAlerts);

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
      const sym = e.target.value;
      const checked = e.target.checked;
      const item = state.watchlist.find((c) => c.symbol === sym);
      if (item) item.enabled = checked;
      const chip = e.target.closest(".wl-chip");
      if (chip) chip.classList.toggle("enabled", checked);
      $("wlCountBadge").textContent = state.watchlist.filter((c) => c.enabled).length;
    });

    $("wlSelectAllBtn")?.addEventListener("click", () => {
      state.watchlist.forEach((c) => (c.enabled = true));
      renderWatchlistGrid();
    });
    $("wlTop10Btn")?.addEventListener("click", () => {
      state.watchlist.forEach((c, i) => (c.enabled = i < 10));
      renderWatchlistGrid();
    });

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
