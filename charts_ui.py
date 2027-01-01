"""Shared TradingView Lightweight Charts v4.2.1 builder for TPC v2 (Local + Web).

Produces clean, self-contained HTML/CSS/JS widgets with:
- Exact Lightweight Charts v4.2.1 API (zero v3/v5 mismatches)
- Dynamic Y-axis auto-scale ON by default
- Scroll-wheel zoom, drag-pan, right Y-axis drag + double-click reset
- Live top-left OHLC / score readout bar
- Independent panels + optional global 'Link X-Axis Time' toggle (OFF by default)
- Range pills: 1M | 3M | 6M | YTD | 1Y | 3Y | 5Y | 10Y | ALL (default 1Y)
- Candle/Line, Lin/Log, and Signal Markers toggles on S&P 500
- Framed Fullscreen modal (96vw x 92vh, Esc to close) powered by ResizeObserver
"""
import json
import numpy as np
import pandas as pd

LWC_CDN = "https://unpkg.com/lightweight-charts@4.2.1/dist/lightweight-charts.standalone.production.js"


def _fmt_date(idx) -> str:
    return pd.Timestamp(idx).strftime("%Y-%m-%d")


def prepare_chart_payload(core: dict, heat: dict) -> dict:
    """Serialize all 4 time-series datasets into compact JSON-safe arrays for LWC v4."""
    df = core["df"]
    ohlc = core.get("spx_ohlc")
    if ohlc is None or len(ohlc) == 0:
        ohlc = pd.DataFrame({
            "Open": df["SPX"], "High": df["SPX"], "Low": df["SPX"], "Close": df["SPX"]
        }, index=df.index)
    else:
        ohlc = ohlc.reindex(df.index).ffill().bfill()

    spx_candles = []
    spx_line = []
    bot_line = []
    top_line = []
    markers = []

    prev_close = None
    prev_bot_hi = False
    prev_top_hi = False
    for dt in df.index:
        ds = _fmt_date(dt)
        o = float(ohlc.loc[dt, "Open"])
        h = float(ohlc.loc[dt, "High"])
        l = float(ohlc.loc[dt, "Low"])
        c = float(ohlc.loc[dt, "Close"])
        if not all(np.isfinite([o, h, l, c])):
            continue
        chg = ((c / prev_close - 1.0) * 100.0) if (prev_close and prev_close > 0) else 0.0
        prev_close = c
        spx_candles.append({"time": ds, "open": round(o, 2), "high": round(h, 2), "low": round(l, 2), "close": round(c, 2), "chg": round(chg, 2)})
        spx_line.append({"time": ds, "value": round(c, 2), "chg": round(chg, 2)})

        bv = float(df.loc[dt, "TPC_Bottom"])
        tv = float(df.loc[dt, "TPC_Top"])
        if np.isfinite(bv):
            bot_line.append({"time": ds, "value": round(bv, 2)})
        if np.isfinite(tv):
            top_line.append({"time": ds, "value": round(tv, 2)})

        # Subtle entry markers when crossing into trigger zones (avoids cluttering every consecutive day)
        is_bot_hi = np.isfinite(bv) and bv >= 75.0
        is_top_hi = np.isfinite(tv) and tv >= 70.0
        if is_bot_hi and not prev_bot_hi:
            markers.append({"time": ds, "position": "belowBar", "color": "#059669", "shape": "arrowUp", "text": "B75"})
        if is_top_hi and not prev_top_hi:
            markers.append({"time": ds, "position": "aboveBar", "color": "#d97706", "shape": "arrowDown", "text": "T70"})
        prev_bot_hi = is_bot_hi
        prev_top_hi = is_top_hi

    # TPC-Heat 40-vs-40 curves (full 2y history from tpc_heat)
    hh_c = heat["hh_curve"].dropna()
    df_c = heat["def_curve"].dropna()
    common_h = hh_c.index.intersection(df_c.index)
    heat_hh = [{"time": _fmt_date(dt), "value": round(float(hh_c.loc[dt]), 2)} for dt in common_h]
    heat_def = [{"time": _fmt_date(dt), "value": round(float(df_c.loc[dt]), 2)} for dt in common_h]

    # Daily Rotation Spread (trailing ~2y from hh_curve/def_curve daily % change)
    hh_r = hh_c.reindex(common_h).pct_change().fillna(0.0) * 100.0
    df_r = df_c.reindex(common_h).pct_change().fillna(0.0) * 100.0
    spread_bars = []
    for dt in common_h:
        sp = float(hh_r.loc[dt] - df_r.loc[dt])
        spread_bars.append({
            "time": _fmt_date(dt),
            "value": round(sp, 3),
            "color": "#10b981" if sp >= 0 else "#ef4444",
        })

    return {
        "spx_candles": spx_candles,
        "spx_line": spx_line,
        "bot_line": bot_line,
        "top_line": top_line,
        "markers": markers,
        "heat_hh": heat_hh,
        "heat_def": heat_def,
        "spread_bars": spread_bars,
        "hh_count": int(heat["hh_count"]),
        "def_count": int(heat["def_count"]),
        "latest_date": core["latest_date"],
    }


def charts_css() -> str:
    return """
.tv-global-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:10px 14px;margin-bottom:14px;font-size:13px;color:#334155}
.tv-link-toggle{display:inline-flex;align-items:center;gap:8px;cursor:pointer;font-weight:600;color:#0f172a;user-select:none}
.tv-link-toggle input{width:16px;height:16px;cursor:pointer;accent-color:#0f172a}
.tv-card{width:100%;max-width:100%;background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:14px 16px;margin-bottom:16px;overflow:hidden;box-sizing:border-box}
.tv-card.is-fs{position:fixed!important;inset:4vh 2vw!important;width:96vw!important;height:92vh!important;max-width:none!important;z-index:9999!important;margin:0!important;display:flex!important;flex-direction:column!important;box-shadow:0 24px 64px rgba(15,23,42,0.38)}
.tv-head{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;margin-bottom:6px}
.tv-title{font-size:15.5px;font-weight:700;color:#0f172a;margin:0}
.tv-controls{display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.tv-btn{border:1px solid #cbd5e1;background:#fff;color:#334155;border-radius:7px;padding:4px 8px;font:600 11.5px/1.1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer;transition:background 0.12s}
.tv-btn:hover{background:#f1f5f9;color:#0f172a}
.tv-btn.active{background:#0f172a;color:#fff;border-color:#0f172a}
.tv-readout{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;color:#334155;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:5px 10px;margin-bottom:8px;min-height:26px;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.tv-canvas{width:100%;height:360px;position:relative;min-height:220px}
.tv-canvas.short{height:260px}
.tv-card.is-fs .tv-canvas{flex:1 1 auto!important;height:auto!important;min-height:0!important}
.tv-cap{background:#f8fafc;border-left:3px solid #64748b;border-radius:8px;padding:9px 12px;font-size:12.4px;color:#334155;margin-top:8px;line-height:1.45}
.tv-grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
@media(max-width:900px){.tv-grid2{grid-template-columns:1fr}}
.tv-backdrop{display:none;position:fixed;inset:0;background:rgba(15,23,42,0.58);z-index:9990}
.tv-backdrop.active{display:block}
"""


def charts_html_markup(hh_count: int, def_count: int) -> str:
    pills = "".join(
        f'<button type="button" class="tv-btn tv-rng{" active" if r == "1Y" else ""}" data-range="{r}">{r}</button>'
        for r in ["1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y", "ALL"]
    )
    pills_heat = "".join(
        f'<button type="button" class="tv-btn tv-rng{" active" if r == "1Y" else ""}" data-range="{r}">{r}</button>'
        for r in ["1M", "3M", "6M", "YTD", "1Y", "ALL"]
    )
    return f"""
<div class="tv-backdrop" id="tvBackdrop"></div>
<div class="tv-global-bar">
  <div><b>Interactive Controls:</b> Scroll-wheel zooms · Drag pans · Drag right Y-axis scales height (<b>double-click Y-axis</b> resets auto-fit).</div>
  <label class="tv-link-toggle"><input type="checkbox" id="tvLinkTime"> Link X-Axis Time (OFF by default)</label>
</div>

<!-- CHART 1: S&P 500 OHLC -->
<div class="tv-card" id="tv-card-spx" data-chart="spx">
  <div class="tv-head">
    <h3 class="tv-title">1. S&amp;P 500 (^GSPC)</h3>
    <div class="tv-controls">
      {pills}
      <button type="button" class="tv-btn active" id="spxModeCandle">Candle</button>
      <button type="button" class="tv-btn" id="spxModeLine">Line</button>
      <button type="button" class="tv-btn active" id="spxScaleLin">Lin</button>
      <button type="button" class="tv-btn" id="spxScaleLog">Log</button>
      <button type="button" class="tv-btn active" id="spxToggleMarkers">Markers</button>
      <button type="button" class="tv-btn tv-reset" data-chart="spx">Reset / Fit</button>
      <button type="button" class="tv-btn tv-fs" data-target="tv-card-spx">Fullscreen</button>
    </div>
  </div>
  <div class="tv-readout" id="ro-spx">Hover chart for OHLC readout…</div>
  <div class="tv-canvas" id="el-spx"></div>
  <div class="tv-cap"><b>How to read:</b> Real OHLC candles (emerald up, red down). Optional <b>B75</b> green arrows mark days TPC-Bottom crossed &ge;75 (rebound/heavy selloff watch); <b>T70</b> amber arrows mark days TPC-Top crossed &ge;70 (fragility caution). Toggle <b>Log</b> for multi-year views so percentage moves look equal.</div>
</div>

<!-- CHART 2: TPC-BOTTOM & TPC-TOP -->
<div class="tv-card" id="tv-card-scores" data-chart="scores">
  <div class="tv-head">
    <h3 class="tv-title">2. TPC-Bottom &amp; TPC-Top Signal Scores (0–100)</h3>
    <div class="tv-controls">
      {pills}
      <button type="button" class="tv-btn tv-reset" data-chart="scores">Reset / Fit</button>
      <button type="button" class="tv-btn tv-fs" data-target="tv-card-scores">Fullscreen</button>
    </div>
  </div>
  <div class="tv-readout" id="ro-scores">Hover chart for Bottom / Top score readout…</div>
  <div class="tv-canvas short" id="el-scores"></div>
  <div class="tv-cap"><b>How to read:</b> Green line = <b>TPC-Bottom</b> (rebound setup — higher = more selling panic; trigger &ge;75, Extreme &ge;90). Amber line = <b>TPC-Top</b> (pre-drop fragility; caution &ge;70, Extreme &ge;85). Scores are causal 2-year rolling percentiles (not probabilities).</div>
</div>

<div class="tv-grid2">
  <!-- CHART 3: TPC-HEAT 40-vs-40 -->
  <div class="tv-card" id="tv-card-heat" data-chart="heat">
    <div class="tv-head">
      <h3 class="tv-title">3. TPC-Heat ({hh_count} vs {def_count}) Indexed</h3>
      <div class="tv-controls">
        {pills_heat}
        <button type="button" class="tv-btn tv-reset" data-chart="heat">Reset / Fit</button>
        <button type="button" class="tv-btn tv-fs" data-target="tv-card-heat">Fullscreen</button>
      </div>
    </div>
    <div class="tv-readout" id="ro-heat">Hover chart for HH / Def values…</div>
    <div class="tv-canvas short" id="el-heat"></div>
    <div class="tv-cap"><b>How to read:</b> Rebased to <b>100</b> at the selected range start. Red = High-Heat basket; Blue = Defensive basket. Red dropping while Blue holds/rises signals <i>Risk-Off Rotation</i>; both dropping together signals <i>Broad Selloff</i>.</div>
  </div>

  <!-- CHART 4: DAILY ROTATION SPREAD -->
  <div class="tv-card" id="tv-card-spread" data-chart="spread">
    <div class="tv-head">
      <h3 class="tv-title">4. Daily Rotation Spread (HH &minus; Def %)</h3>
      <div class="tv-controls">
        {pills_heat}
        <button type="button" class="tv-btn tv-reset" data-chart="spread">Reset / Fit</button>
        <button type="button" class="tv-btn tv-fs" data-target="tv-card-spread">Fullscreen</button>
      </div>
    </div>
    <div class="tv-readout" id="ro-spread">Hover chart for daily spread…</div>
    <div class="tv-canvas short" id="el-spread"></div>
    <div class="tv-cap"><b>How to read:</b> Green bars = High-Heat led Defensive that day. Coral/red bars = Defensive led High-Heat that day. Clusters of red bars mark active defensive rotation.</div>
  </div>
</div>
"""


def charts_js(payload: dict) -> str:
    data_json = json.dumps(payload, separators=(",", ":"))
    return f"""
(function() {{
  if (typeof LightweightCharts === "undefined") {{
    document.querySelectorAll(".tv-readout").forEach(el => {{
      el.textContent = "Unable to load TradingView Lightweight Charts CDN (check internet connection).";
    }});
    return;
  }}

  const DATA = {data_json};
  const charts = {{}};
  let isSyncing = false;
  const linkCheckbox = document.getElementById("tvLinkTime");

  const baseOpts = () => ({{
    layout: {{
      background: {{ type: "solid", color: "#ffffff" }},
      textColor: "#334155",
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      fontSize: 11.5,
    }},
    grid: {{
      vertLines: {{ color: "#f1f5f9" }},
      horzLines: {{ color: "#e2e8f0" }},
    }},
    crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
    rightPriceScale: {{
      borderColor: "#cbd5e1",
      autoScale: true,
      scaleMargins: {{ top: 0.10, bottom: 0.08 }},
    }},
    timeScale: {{
      borderColor: "#cbd5e1",
      timeVisible: false,
      rightOffset: 4,
    }},
    handleScroll: {{ mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false }},
    handleScale: {{ mouseWheel: true, pinch: true, axisPressedMouseMove: {{ time: true, price: true }} }},
  }});

  function rangeDates(arr, key) {{
    if (!arr || !arr.length) return null;
    if (key === "ALL") return null;
    const lastStr = arr[arr.length - 1].time;
    const last = new Date(lastStr + "T00:00:00Z");
    const d = new Date(last.getTime());
    if (key === "1M") d.setUTCMonth(d.getUTCMonth() - 1);
    else if (key === "3M") d.setUTCMonth(d.getUTCMonth() - 3);
    else if (key === "6M") d.setUTCMonth(d.getUTCMonth() - 6);
    else if (key === "YTD") d.setUTCMonth(0, 1);
    else if (key === "1Y") d.setUTCFullYear(d.getUTCFullYear() - 1);
    else if (key === "3Y") d.setUTCFullYear(d.getUTCFullYear() - 3);
    else if (key === "5Y") d.setUTCFullYear(d.getUTCFullYear() - 5);
    else if (key === "10Y") d.setUTCFullYear(d.getUTCFullYear() - 10);
    const fromStr = d.toISOString().slice(0, 10);
    const firstStr = arr[0].time;
    return {{ from: fromStr < firstStr ? firstStr : fromStr, to: lastStr }};
  }}

  function rebaseHeat(rangeKey) {{
    const rng = rangeDates(DATA.heat_hh, rangeKey);
    const from = rng ? rng.from : DATA.heat_hh[0].time;
    let baseHH = DATA.heat_hh[0].value || 100;
    let baseDF = DATA.heat_def[0].value || 100;
    for (let i = 0; i < DATA.heat_hh.length; i++) {{
      if (DATA.heat_hh[i].time >= from) {{
        baseHH = DATA.heat_hh[i].value || 100;
        baseDF = DATA.heat_def[i].value || 100;
        break;
      }}
    }}
    const hh = DATA.heat_hh.map(p => ({{ time: p.time, value: +(p.value / baseHH * 100).toFixed(2) }}));
    const df = DATA.heat_def.map(p => ({{ time: p.time, value: +(p.value / baseDF * 100).toFixed(2) }}));
    return {{ hh, df }};
  }}

  function applyRange(name, rangeKey) {{
    const entry = charts[name];
    if (!entry) return;
    if (name === "heat") {{
      const rb = rebaseHeat(rangeKey);
      entry.hhSeries.setData(rb.hh);
      entry.dfSeries.setData(rb.df);
    }}
    entry.chart.priceScale("right").applyOptions({{ autoScale: true }});
    const rng = rangeDates(entry.refData, rangeKey);
    if (rng) entry.chart.timeScale().setVisibleRange(rng);
    else entry.chart.timeScale().fitContent();
  }}

  function bindResize(name, el, chart) {{
    const doResize = () => {{
      const rect = el.getBoundingClientRect();
      if (rect.width > 10 && rect.height > 10) {{
        chart.applyOptions({{ width: Math.floor(rect.width), height: Math.floor(rect.height) }});
      }}
    }};
    if (window.ResizeObserver) {{
      new ResizeObserver(doResize).observe(el);
    }}
    window.addEventListener("resize", doResize);
    // Double-click right area resets Y auto-scale
    el.addEventListener("dblclick", () => {{
      chart.priceScale("right").applyOptions({{ autoScale: true }});
    }});
    return doResize;
  }}

  function bindLinkSync(sourceName, sourceChart) {{
    sourceChart.timeScale().subscribeVisibleLogicalRangeChange(() => {{
      if (!linkCheckbox || !linkCheckbox.checked || isSyncing) return;
      const tr = sourceChart.timeScale().getVisibleRange();
      if (!tr || !tr.from || !tr.to) return;
      isSyncing = true;
      Object.keys(charts).forEach(k => {{
        if (k === sourceName) return;
        try {{ charts[k].chart.timeScale().setVisibleRange(tr); }} catch (e) {{}}
      }});
      isSyncing = false;
    }});
  }}

  // ---- 1. S&P 500 OHLC ----
  const elSpx = document.getElementById("el-spx");
  const roSpx = document.getElementById("ro-spx");
  const cSpx = LightweightCharts.createChart(elSpx, baseOpts());
  const sCandle = cSpx.addCandlestickSeries({{
    upColor: "#10b981", downColor: "#ef4444",
    borderVisible: false, wickUpColor: "#10b981", wickDownColor: "#ef4444",
  }});
  const sLine = cSpx.addLineSeries({{ color: "#0f172a", lineWidth: 2, visible: false }});
  sCandle.setData(DATA.spx_candles);
  sLine.setData(DATA.spx_line);
  let showMarkers = true;
  sCandle.setMarkers(DATA.markers);
  const candleMap = Object.fromEntries(DATA.spx_candles.map(d => [d.time, d]));

  function showSpxReadout(d) {{
    if (!d) return;
    const col = d.chg >= 0 ? "#059669" : "#dc2626";
    roSpx.innerHTML =
      "<b>" + d.time + "</b> &nbsp; O: " + d.open.toLocaleString() +
      " &nbsp; H: " + d.high.toLocaleString() +
      " &nbsp; L: " + d.low.toLocaleString() +
      " &nbsp; C: <b>" + d.close.toLocaleString() + "</b>" +
      " &nbsp; <span style='color:" + col + ";font-weight:700'>" + (d.chg >= 0 ? "+" : "") + d.chg.toFixed(2) + "%</span>";
  }}
  showSpxReadout(DATA.spx_candles[DATA.spx_candles.length - 1]);
  cSpx.subscribeCrosshairMove(p => {{
    if (!p || !p.time) {{ showSpxReadout(DATA.spx_candles[DATA.spx_candles.length - 1]); return; }}
    showSpxReadout(candleMap[p.time]);
  }});
  charts.spx = {{ chart: cSpx, refData: DATA.spx_candles, resize: bindResize("spx", elSpx, cSpx) }};
  bindLinkSync("spx", cSpx);

  // S&P 500 mode toggles
  const bCandle = document.getElementById("spxModeCandle");
  const bLine = document.getElementById("spxModeLine");
  bCandle.addEventListener("click", () => {{
    bCandle.classList.add("active"); bLine.classList.remove("active");
    sCandle.applyOptions({{ visible: true }}); sLine.applyOptions({{ visible: false }});
  }});
  bLine.addEventListener("click", () => {{
    bLine.classList.add("active"); bCandle.classList.remove("active");
    sCandle.applyOptions({{ visible: false }}); sLine.applyOptions({{ visible: true }});
  }});
  const bLin = document.getElementById("spxScaleLin");
  const bLog = document.getElementById("spxScaleLog");
  bLin.addEventListener("click", () => {{
    bLin.classList.add("active"); bLog.classList.remove("active");
    cSpx.priceScale("right").applyOptions({{ mode: LightweightCharts.PriceScaleMode.Normal, autoScale: true }});
  }});
  bLog.addEventListener("click", () => {{
    bLog.classList.add("active"); bLin.classList.remove("active");
    cSpx.priceScale("right").applyOptions({{ mode: LightweightCharts.PriceScaleMode.Logarithmic, autoScale: true }});
  }});
  const bMk = document.getElementById("spxToggleMarkers");
  bMk.addEventListener("click", () => {{
    showMarkers = !showMarkers;
    bMk.classList.toggle("active", showMarkers);
    sCandle.setMarkers(showMarkers ? DATA.markers : []);
  }});

  // ---- 2. TPC-BOTTOM & TPC-TOP ----
  const elSc = document.getElementById("el-scores");
  const roSc = document.getElementById("ro-scores");
  const cSc = LightweightCharts.createChart(elSc, baseOpts());
  const sBot = cSc.addLineSeries({{ color: "#059669", lineWidth: 2, title: "Bottom" }});
  const sTop = cSc.addLineSeries({{ color: "#d97706", lineWidth: 2, title: "Top" }});
  sBot.setData(DATA.bot_line);
  sTop.setData(DATA.top_line);
  sBot.createPriceLine({{ price: 75, color: "#059669", lineWidth: 1, lineStyle: LightweightCharts.LineStyle.Dashed, axisLabelVisible: true, title: "V-Bot 75" }});
  sBot.createPriceLine({{ price: 90, color: "#047857", lineWidth: 1, lineStyle: LightweightCharts.LineStyle.Dotted, axisLabelVisible: false, title: "Ext 90" }});
  sTop.createPriceLine({{ price: 70, color: "#d97706", lineWidth: 1, lineStyle: LightweightCharts.LineStyle.Dashed, axisLabelVisible: true, title: "Caution 70" }});
  sTop.createPriceLine({{ price: 85, color: "#b45309", lineWidth: 1, lineStyle: LightweightCharts.LineStyle.Dotted, axisLabelVisible: false, title: "Ext 85" }});
  const botMap = Object.fromEntries(DATA.bot_line.map(d => [d.time, d.value]));
  const topMap = Object.fromEntries(DATA.top_line.map(d => [d.time, d.value]));
  function showScoreReadout(t) {{
    const bv = botMap[t]; const tv = topMap[t];
    if (bv === undefined && tv === undefined) return;
    roSc.innerHTML =
      "<b>" + t + "</b> &nbsp; <span style='color:#059669;font-weight:700'>TPC-Bottom: " + (bv !== undefined ? bv.toFixed(1) : "—") + "</span>" +
      " &nbsp; <span style='color:#d97706;font-weight:700'>TPC-Top: " + (tv !== undefined ? tv.toFixed(1) : "—") + "</span>";
  }}
  const lastScDate = DATA.bot_line[DATA.bot_line.length - 1].time;
  showScoreReadout(lastScDate);
  cSc.subscribeCrosshairMove(p => showScoreReadout((p && p.time) ? p.time : lastScDate));
  charts.scores = {{ chart: cSc, refData: DATA.bot_line, resize: bindResize("scores", elSc, cSc) }};
  bindLinkSync("scores", cSc);

  // ---- 3. TPC-HEAT 40-vs-40 ----
  const elHt = document.getElementById("el-heat");
  const roHt = document.getElementById("ro-heat");
  const cHt = LightweightCharts.createChart(elHt, baseOpts());
  const sHH = cHt.addLineSeries({{ color: "#dc2626", lineWidth: 2, title: "HH" }});
  const sDF = cHt.addLineSeries({{ color: "#0284c7", lineWidth: 2, title: "Def" }});
  const rbInit = rebaseHeat("1Y");
  sHH.setData(rbInit.hh);
  sDF.setData(rbInit.df);
  function showHeatReadout(t, hv, dv) {{
    roHt.innerHTML =
      "<b>" + t + "</b> &nbsp; <span style='color:#dc2626;font-weight:700'>High-Heat: " + hv.toFixed(1) + "</span>" +
      " &nbsp; <span style='color:#0284c7;font-weight:700'>Defensive: " + dv.toFixed(1) + "</span>";
  }}
  if (rbInit.hh.length) {{
    const li = rbInit.hh.length - 1;
    showHeatReadout(rbInit.hh[li].time, rbInit.hh[li].value, rbInit.df[li].value);
  }}
  cHt.subscribeCrosshairMove(p => {{
    if (!p || !p.time) return;
    const hpt = p.seriesData.get(sHH);
    const dpt = p.seriesData.get(sDF);
    if (hpt && dpt) showHeatReadout(p.time, hpt.value, dpt.value);
  }});
  charts.heat = {{ chart: cHt, hhSeries: sHH, dfSeries: sDF, refData: DATA.heat_hh, resize: bindResize("heat", elHt, cHt) }};
  bindLinkSync("heat", cHt);

  // ---- 4. DAILY ROTATION SPREAD ----
  const elSp = document.getElementById("el-spread");
  const roSp = document.getElementById("ro-spread");
  const cSp = LightweightCharts.createChart(elSp, baseOpts());
  const sSp = cSp.addHistogramSeries({{ base: 0, priceFormat: {{ type: "custom", formatter: v => (v >= 0 ? "+" : "") + v.toFixed(2) + "%" }} }});
  sSp.setData(DATA.spread_bars);
  const spMap = Object.fromEntries(DATA.spread_bars.map(d => [d.time, d.value]));
  function showSpreadReadout(t) {{
    const v = spMap[t];
    if (v === undefined) return;
    const col = v >= 0 ? "#059669" : "#dc2626";
    const who = v >= 0 ? "High-Heat led" : "Defensive led";
    roSp.innerHTML = "<b>" + t + "</b> &nbsp; <span style='color:" + col + ";font-weight:700'>HH − Def: " + (v >= 0 ? "+" : "") + v.toFixed(2) + "%</span> &nbsp; (" + who + ")";
  }}
  const lastSpDate = DATA.spread_bars[DATA.spread_bars.length - 1].time;
  showSpreadReadout(lastSpDate);
  cSp.subscribeCrosshairMove(p => showSpreadReadout((p && p.time) ? p.time : lastSpDate));
  charts.spread = {{ chart: cSp, refData: DATA.spread_bars, resize: bindResize("spread", elSp, cSp) }};
  bindLinkSync("spread", cSp);

  // Default 1Y visible range across all 4 charts
  ["spx", "scores", "heat", "spread"].forEach(n => applyRange(n, "1Y"));

  // Per-card range pills
  document.querySelectorAll(".tv-card").forEach(card => {{
    const name = card.dataset.chart;
    if (!name) return;
    card.querySelectorAll(".tv-rng").forEach(btn => {{
      btn.addEventListener("click", () => {{
        card.querySelectorAll(".tv-rng").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        applyRange(name, btn.dataset.range);
      }});
    }});
  }});

  // Reset / Fit button
  document.querySelectorAll(".tv-reset").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const name = btn.dataset.chart;
      const card = btn.closest(".tv-card");
      const act = card.querySelector(".tv-rng.active");
      applyRange(name, act ? act.dataset.range : "1Y");
    }});
  }});

  // Fullscreen Modal
  const backdrop = document.getElementById("tvBackdrop");
  let activeFs = null;
  function closeFs() {{
    if (!activeFs) return;
    const card = activeFs;
    activeFs = null;
    card.classList.remove("is-fs");
    const btn = card.querySelector(".tv-fs");
    if (btn) btn.textContent = "Fullscreen";
    backdrop.classList.remove("active");
    const name = card.dataset.chart;
    setTimeout(() => {{
      if (charts[name]) {{
        charts[name].resize();
        charts[name].chart.priceScale("right").applyOptions({{ autoScale: true }});
      }}
    }}, 80);
  }}
  document.querySelectorAll(".tv-fs").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const card = document.getElementById(btn.dataset.target);
      if (activeFs === card) {{ closeFs(); return; }}
      closeFs();
      activeFs = card;
      card.classList.add("is-fs");
      btn.textContent = "Close (Esc)";
      backdrop.classList.add("active");
      const name = card.dataset.chart;
      setTimeout(() => {{
        if (charts[name]) {{
          charts[name].resize();
          charts[name].chart.priceScale("right").applyOptions({{ autoScale: true }});
        }}
      }}, 80);
    }});
  }});
  backdrop.addEventListener("click", closeFs);
  document.addEventListener("keydown", e => {{ if (e.key === "Escape") closeFs(); }});

  window.tpcResizeAllCharts = function() {{
    Object.keys(charts).forEach(k => charts[k].resize());
  }};
}})();
"""


def render_streamlit_charts_doc(core: dict, heat: dict) -> str:
    """Standalone HTML document containing all 4 TradingView LWC v4 charts for Streamlit components.v1.html."""
    payload = prepare_chart_payload(core, heat)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<script src="{LWC_CDN}"></script>
<style>
*,*::before,*::after{{box-sizing:border-box}}
html,body{{margin:0;padding:4px 2px 16px;background:transparent;font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;overflow-x:hidden}}
{charts_css()}
</style>
</head>
<body>
{charts_html_markup(payload['hh_count'], payload['def_count'])}
<script>{charts_js(payload)}</script>
</body>
</html>"""
