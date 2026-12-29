"""TPC-Web v2: Generates modern 5-tab standalone interactive index.html.

Upgrades:
- 3-speed TPC-Heat strip (Daily Pulse 1d/5d, Tactical 10d/21d, Structural 42d/63d + Drawdown From Peak)
- Multi-horizon regime headline classifier
- Real S&P 500 OHLC Candlesticks (emerald/red) + Candlestick/Line toggle + default 1Y window (3M/6M/1Y/3Y/5Y/10Y/ALL)
- Daily Rotation Spread bar chart (HH - Def %)
- Bulletproof Expand / Fullscreen overlay modal (96vw x 96vh, Esc close, Plotly.Plots.resize)
- Cache-busting meta tags, Data Freshness bar, Full Guide, and Settings panel
"""
import argparse
from datetime import datetime, timezone
import html as htmllib
import json
import os

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from guide_content import (
    BOTTOM_BANDS,
    CHART_CAPTIONS,
    HEAT_REGIMES,
    LIMITATIONS,
    MATRIX_QUADRANTS,
    PERCENTILE_EXPLAINER,
    REAL_EXAMPLES,
    TOP_BANDS,
    WHAT_TO_WATCH,
    build_verdict,
)
from indicator_core import compute_tpc_core
from tpc_heat import compute_tpc_heat

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _badge_cls(status: str) -> str:
    s = (status or "").lower()
    if s in ("extreme", "strong", "confirmed rotation (risk-off)", "broad liquidation"):
        return "b-red"
    if s in ("watch", "caution", "high", "elevated", "relief bounce in drawdown", "early rollover"):
        return "b-amber"
    if s in ("calm", "low", "true risk-on rally"):
        return "b-green"
    if s in ("moderate", "mixed / chop"):
        return "b-blue"
    return "b-slate"


def _bar_color(side: str, val: float) -> str:
    if side == "bottom":
        return "#16a34a" if val < 50 else ("#d97706" if val < 75 else "#059669")
    return "#16a34a" if val < 50 else ("#d97706" if val < 75 else "#dc2626")


def build_index_html(out_path=None, force_refresh=False):
    if out_path is None:
        out_path = os.path.join(BASE_DIR, "index.html")
    core = compute_tpc_core(force_refresh=force_refresh)
    heat = compute_tpc_heat(force_refresh=force_refresh)
    df = core["df"]
    ohlc = core.get("spx_ohlc")
    verdict_head, verdict_body = build_verdict(core, heat)

    # Default visible range: 1Y (~252 trading days) so candles are immediately crisp!
    x_end = str(df.index[-1].date())
    x_start_1y = str(df.index[max(0, len(df) - 252)].date())
    oplot = ohlc.reindex(df.index).dropna() if ohlc is not None else None

    # ---- Chart 1: Main S&P 500 OHLC Candlestick (toggleable to Line) + Scores + Proxy ----
    fig_main = make_subplots(
        rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06,
        row_heights=[0.48, 0.28, 0.24],
        subplot_titles=(
            "S&P 500 (^GSPC) — Candlesticks (Toggle Line above)",
            "TPC-Bottom (Green) & TPC-Top (Amber) Scores (0–100)",
            "Historical TPC-Heat Proxy: XLK / (0.5·XLP + 0.5·XLU) (Zero Hindsight)",
        ),
    )
    if oplot is not None and len(oplot) > 0:
        fig_main.add_trace(
            go.Candlestick(
                x=oplot.index,
                open=oplot["Open"], high=oplot["High"], low=oplot["Low"], close=oplot["Close"],
                name="S&P 500 OHLC",
                increasing=dict(line=dict(color="#10b981", width=1.1), fillcolor="#10b981"),
                decreasing=dict(line=dict(color="#ef4444", width=1.1), fillcolor="#ef4444"),
                whiskerwidth=0.6,
                visible=True,
            ),
            row=1, col=1,
        )
    fig_main.add_trace(
        go.Scatter(
            x=df.index, y=df["SPX"], name="S&P 500 Line",
            line=dict(color="#0f172a", width=1.8),
            hovertemplate="%{x|%Y-%m-%d}<br>SPX: %{y:,.2f}<extra></extra>",
            visible=False if (oplot is not None and len(oplot) > 0) else True,
        ),
        row=1, col=1,
    )
    fig_main.update_xaxes(rangeslider_visible=False, range=[x_start_1y, x_end], row=1, col=1)
    fig_main.update_yaxes(automargin=True, row=1, col=1)

    fig_main.add_trace(go.Scatter(x=df.index, y=df["TPC_Bottom"], name="TPC-Bottom", line=dict(color="#059669", width=1.4)), row=2, col=1)
    fig_main.add_trace(go.Scatter(x=df.index, y=df["TPC_Top"], name="TPC-Top", line=dict(color="#d97706", width=1.4)), row=2, col=1)
    fig_main.add_hline(y=75, line_dash="dash", line_color="#059669", row=2, col=1)
    fig_main.add_hline(y=70, line_dash="dash", line_color="#d97706", row=2, col=1)
    fig_main.update_yaxes(range=[0, 102], automargin=True, row=2, col=1)

    fig_main.add_trace(go.Scatter(x=df.index, y=df["Heat_Proxy"], name="Heat Proxy (XLK/Def)", line=dict(color="#6366f1", width=1.35)), row=3, col=1)
    fig_main.update_yaxes(automargin=True, row=3, col=1)
    fig_main.update_xaxes(
        range=[x_start_1y, x_end], automargin=True,
        rangeselector=dict(
            y=1.02,
            buttons=[
                dict(count=3, label="3M", step="month", stepmode="backward"),
                dict(count=6, label="6M", step="month", stepmode="backward"),
                dict(count=1, label="1Y", step="year", stepmode="backward"),
                dict(count=3, label="3Y", step="year", stepmode="backward"),
                dict(count=5, label="5Y", step="year", stepmode="backward"),
                dict(count=10, label="10Y", step="year", stepmode="backward"),
                dict(step="all", label="ALL"),
            ],
        ),
        row=3, col=1,
    )
    fig_main.update_layout(
        autosize=True, height=740, hovermode="x unified",
        margin=dict(l=56, r=24, t=72, b=44),
        legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="center", x=0.5),
        paper_bgcolor="#fff", plot_bgcolor="#fff",
    )
    main_chart_html = fig_main.to_html(full_html=False, include_plotlyjs="cdn", div_id="mainChart", config={"responsive": True, "displayModeBar": True})

    # ---- Chart 2: Daily Rotation Spread Bar Chart ----
    ds = heat["daily_spread_series"]
    fig_spread = go.Figure()
    fig_spread.add_trace(go.Bar(
        x=ds.index, y=ds.values, name="1d Spread (HH − Def)",
        marker_color=["#10b981" if v >= 0 else "#ef4444" for v in ds.values],
        hovertemplate="%{x|%Y-%m-%d}<br>Spread: %{y:+.2f}%<extra></extra>",
    ))
    fig_spread.add_hline(y=0, line_color="#64748b", line_width=1)
    fig_spread.update_layout(
        autosize=True, height=300, margin=dict(l=56, r=24, t=44, b=44),
        yaxis=dict(title="HH − Def (%)", automargin=True), xaxis=dict(automargin=True),
        paper_bgcolor="#fff", plot_bgcolor="#fff",
    )
    spread_chart_html = fig_spread.to_html(full_html=False, include_plotlyjs=False, div_id="spreadChart", config={"responsive": True, "displayModeBar": True})

    # ---- Chart 3: TPC-Heat Indexed Curves ----
    fig_heat = go.Figure()
    fig_heat.add_trace(go.Scatter(x=heat["hh_curve"].index, y=heat["hh_curve"], name=f"High-Heat ({heat['hh_count']})", line=dict(color="#dc2626", width=1.9)))
    fig_heat.add_trace(go.Scatter(x=heat["def_curve"].index, y=heat["def_curve"], name=f"Defensive ({heat['def_count']})", line=dict(color="#0284c7", width=1.9)))
    fig_heat.update_layout(
        autosize=True, height=340, hovermode="x unified", margin=dict(l=56, r=24, t=54, b=44),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        yaxis=dict(automargin=True), xaxis=dict(automargin=True),
        paper_bgcolor="#fff", plot_bgcolor="#fff",
    )
    heat_chart_html = fig_heat.to_html(full_html=False, include_plotlyjs=False, div_id="heatChart", config={"responsive": True, "displayModeBar": True})

    # ---- Chart 4: Rotation Ratio ----
    fig_ratio = go.Figure()
    fig_ratio.add_trace(go.Scatter(x=heat["rot_ratio"].index, y=heat["rot_ratio"], name="HH / Def Ratio", line=dict(color="#4f46e5", width=1.8)))
    fig_ratio.update_layout(
        autosize=True, height=340, hovermode="x unified", margin=dict(l=56, r=24, t=54, b=44),
        yaxis=dict(automargin=True), xaxis=dict(automargin=True),
        paper_bgcolor="#fff", plot_bgcolor="#fff",
    )
    ratio_chart_html = fig_ratio.to_html(full_html=False, include_plotlyjs=False, div_id="ratioChart", config={"responsive": True, "displayModeBar": True})

    # ---- Chart 5: 6-Pillar Dual Bars ----
    fig_p = go.Figure()
    p_names = [p["pillar"] for p in core["pillar_rows"]]
    fig_p.add_trace(go.Bar(y=p_names, x=[p["bot_score"] for p in core["pillar_rows"]], orientation="h", name="TPC-Bottom", marker_color="#059669"))
    fig_p.add_trace(go.Bar(y=p_names, x=[p["top_score"] for p in core["pillar_rows"]], orientation="h", name="TPC-Top", marker_color="#d97706"))
    fig_p.add_vline(x=75, line_dash="dash", line_color="#059669")
    fig_p.add_vline(x=70, line_dash="dash", line_color="#d97706")
    fig_p.update_layout(
        barmode="group", autosize=True, height=320,
        xaxis=dict(range=[0, 100], automargin=True), yaxis=dict(autorange="reversed", automargin=True),
        margin=dict(l=84, r=24, t=50, b=44),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        paper_bgcolor="#fff", plot_bgcolor="#fff",
    )
    pillar_chart_html = fig_p.to_html(full_html=False, include_plotlyjs=False, div_id="pillarChart", config={"responsive": True, "displayModeBar": True})

    # ---- Tables HTML ----
    p_rows = "".join(
        f"<tr><td><b>{htmllib.escape(p['pillar'])}</b><br><span class='muted'>{htmllib.escape(p['description'])}</span></td>"
        f"<td class='num'>{p['bot_wt']}</td><td class='num'><b>{p['bot_score']:.1f}</b> <span class='badge {_badge_cls(p['bot_status'])}'>{p['bot_status']}</span></td>"
        f"<td class='num'>{p['top_wt']}</td><td class='num'><b>{p['top_score']:.1f}</b> <span class='badge {_badge_cls(p['top_status'])}'>{p['top_status']}</span></td></tr>"
        for p in core["pillar_rows"]
    )
    ind_row_parts = []
    for r in core["indicator_rows"]:
        raw_s = "" if r["raw"] is None else f"{r['raw']:.3f}"
        scr_s = "" if r["score"] is None else f"{r['score']:.1f}"
        ind_row_parts.append(
            f"<tr data-side='{htmllib.escape(r['side'])}'>"
            f"<td><b>{htmllib.escape(r['side'])}</b></td>"
            f"<td>{htmllib.escape(r['pillar'])}</td>"
            f"<td><b>{htmllib.escape(r['indicator'])}</b><br><span class='muted'>{htmllib.escape(r['meaning'])}</span></td>"
            f"<td class='mono'>{htmllib.escape(r['tickers'])}</td>"
            f"<td class='num'>{raw_s}</td>"
            f"<td class='num'><b>{scr_s}</b></td>"
            f"<td><span class='badge {_badge_cls(r['status'])}'>{htmllib.escape(r['status'])}</span></td>"
            f"</tr>"
        )
    ind_rows = "".join(ind_row_parts)

    def _tbl_rows(tuples):
        return "".join("<tr>" + "".join(f"<td>{htmllib.escape(str(c))}</td>" for c in row) + "</tr>" for row in tuples)

    watch_li = "".join(f"<li><b>{htmllib.escape(t)}:</b> {htmllib.escape(b)}</li>" for t, b in WHAT_TO_WATCH)
    examples_li = "".join(f"<li><b>{htmllib.escape(t)}:</b> {htmllib.escape(b)}</li>" for t, b in REAL_EXAMPLES)
    lims_li = "".join(f"<li>{htmllib.escape(x)}</li>" for x in LIMITATIONS)
    pillars_li = "".join(
        f"<li><b>{htmllib.escape(p['pillar'])}</b> (Bottom {p['bot_wt']}, Top {p['top_wt']}): {htmllib.escape(p['description'])}</li>"
        for p in core["pillar_rows"]
    )

    active_q = core["matrix_name"]
    q_order = [
        ("Fragile / Caution", "Top ≥ 70, Bottom < 75", "298d (4.5%) · 21d −0.37%"),
        ("Conflicted", "Top ≥ 70, Bottom ≥ 75", "0d (0.0%) · Rare clash"),
        ("Neutral / Trend", "Top < 70, Bottom < 75", "5,286d (79.5%) · 63d +1.67%"),
        ("Rebound Zone", "Top < 70, Bottom ≥ 75", "1,004d (15.1%) · 63d +3.47%"),
    ]
    mat_parts = []
    for qn, qr, qh in q_order:
        act_cls = " active" if qn == active_q else ""
        tag = ' <span class="badge b-blue">TODAY</span>' if qn == active_q else ""
        mat_parts.append(f"<div class='mat-cell{act_cls}'><b>{qn}</b>{tag}<div class='muted' style='margin-top:4px'>{qr}<br>{qh}</div></div>")
    mat_cells = "".join(mat_parts)

    built_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    baskets = heat["baskets"]
    hh_tickers = [x["ticker"] if isinstance(x, dict) else str(x) for x in baskets.get("high_heat", [])]
    def_tickers = [x["ticker"] if isinstance(x, dict) else str(x) for x in baskets.get("defensive", [])]
    cur_hh_str = ", ".join(hh_tickers)
    cur_def_str = ", ".join(def_tickers)
    cur_mode = baskets.get("mode", "auto")
    cur_notes = baskets.get("notes", "")
    meta_json = json.dumps({"as_of": heat["as_of"], "today": today_iso})

    bval = core["latest_bottom"]
    tval = core["latest_top"]
    bdlt = bval - core["latest_bottom_prev"]
    tdlt = tval - core["latest_top_prev"]
    hs = heat["signal_name"]

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<title>Turning-Point Compass (TPC) v2</title>
<style>
*,*::before,*::after{{box-sizing:border-box}}
html,body{{margin:0;padding:0;max-width:100%;overflow-x:hidden;background:#f8fafc;color:#0f172a;font:14.5px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
.wrap{{width:100%;max-width:1240px;margin:0 auto;padding:22px 16px 56px;overflow-x:hidden}}
h1{{margin:0 0 4px;font-size:26px;letter-spacing:-0.02em}}
h2{{margin:0;font-size:17.5px;letter-spacing:-0.01em}}
.sub{{margin:0 0 12px;color:#475569;font-size:13.5px}}
.fresh{{background:#f1f5f9;border:1px solid #cbd5e1;border-radius:12px;padding:10px 14px;font-size:12.8px;color:#334155;margin-bottom:14px;line-height:1.5}}
.tabs{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px;border-bottom:1px solid #cbd5e1;padding-bottom:8px}}
.tab-btn{{border:1px solid transparent;background:transparent;color:#475569;padding:8px 14px;border-radius:10px;font:600 13.5px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer}}
.tab-btn:hover{{background:#e2e8f0;color:#0f172a}}
.tab-btn.active{{background:#0f172a;color:#fff}}
.panel{{display:none;width:100%;max-width:100%}}.panel.active{{display:block}}
.verdict{{background:linear-gradient(135deg,#ffffff 0%,#eef2ff 100%);border:1px solid #cbd5e1;border-radius:16px;padding:18px 20px;margin-bottom:16px}}
.verdict h3{{margin:0 0 6px;font-size:19px}}.verdict p{{margin:0;color:#334155;font-size:14.5px}}
.kpis{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:14px}}
.speeds{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:16px}}
@media(max-width:920px){{.kpis{{grid-template-columns:repeat(2,1fr)}}.speeds{{grid-template-columns:1fr}}}}
@media(max-width:520px){{.kpis{{grid-template-columns:1fr}}}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:15px 16px}}
.lbl{{font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:0.04em}}
.val{{font-size:27px;font-weight:800;margin:4px 0;line-height:1.1;font-variant-numeric:tabular-nums}}
.val-sm{{font-size:18px;font-weight:800;margin:6px 0 4px;line-height:1.18}}
.bar{{height:8px;background:#e2e8f0;border-radius:999px;overflow:hidden;margin:10px 0 6px}}.bar>div{{height:100%;border-radius:999px}}
.badge{{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11.5px;font-weight:700}}
.b-green{{background:#dcfce7;color:#166534}}.b-amber{{background:#fef3c7;color:#92400e}}.b-red{{background:#fee2e2;color:#991b1b}}.b-blue{{background:#dbeafe;color:#1e40af}}.b-slate{{background:#e2e8f0;color:#334155}}
.card{{width:100%;max-width:100%;background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:18px;margin-bottom:16px;overflow-x:hidden}}
.card-head{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;margin-bottom:10px}}
.card-tools{{display:flex;flex-wrap:wrap;gap:6px;align-items:center}}
.chart-wrap{{width:100%;max-width:100%;overflow:hidden}}
.chart-card.is-fs{{position:fixed!important;inset:2vh 2vw!important;width:96vw!important;height:96vh!important;max-width:none!important;z-index:9999!important;margin:0!important;display:flex;flex-direction:column;box-shadow:0 24px 64px rgba(15,23,42,0.35);overflow:auto}}
.chart-card.is-fs .chart-wrap{{flex:1 1 auto;min-height:0}}
.fs-backdrop{{display:none;position:fixed;inset:0;background:rgba(15,23,42,0.55);z-index:9990}}
.fs-backdrop.active{{display:block}}
.grid2{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}
@media(max-width:860px){{.grid2{{grid-template-columns:1fr}}}}
.mat-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}
.mat-cell{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px;font-size:13px}}
.mat-cell.active{{background:#eff6ff;border:2px solid #2563eb}}
.cap{{background:#f8fafc;border-left:3px solid #64748b;border-radius:8px;padding:10px 14px;font-size:12.8px;color:#334155;margin-top:8px}}
.muted{{color:#64748b;font-size:12.2px;line-height:1.45}}.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}}
.tbl-scroll{{width:100%;overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{text-align:left;padding:9px 10px;border-bottom:1px solid #eef2f6;vertical-align:top}}
th{{font-size:11.5px;color:#64748b;text-transform:uppercase;white-space:nowrap}}.num{{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}}
textarea,input[type=text],select{{width:100%;border:1px solid #cbd5e1;border-radius:10px;padding:9px 10px;font:13.5px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#fbfcfd;color:#0f172a}}
textarea{{min-height:150px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;resize:vertical}}
.btn-row{{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px;align-items:center}}
button.action,button.mini{{border:1px solid #cbd5e1;background:#fff;color:#0f172a;border-radius:10px;padding:8px 13px;font:600 13px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer}}
button.mini{{padding:6px 10px;font-size:12px;border-radius:8px}}
button.mini.active{{background:#0f172a;color:#fff;border-color:#0f172a}}
button.primary{{background:#0f172a;color:#fff;border-color:#0f172a}}
.steps{{margin-top:12px;padding:12px 14px;background:#f1f5f9;border-radius:12px;font-size:13px;color:#334155;line-height:1.55}}
.filter-row{{display:grid;grid-template-columns:180px 1fr;gap:10px;margin-bottom:12px}}
@media(max-width:600px){{.filter-row{{grid-template-columns:1fr}}}}
ul{{margin:6px 0 0;padding-left:18px}}li{{margin-bottom:6px}}
</style>
</head>
<body>
<div class="fs-backdrop" id="fsBackdrop"></div>
<div class="wrap">
  <h1>Turning-Point Compass (TPC) v2</h1>
  <p class="sub">3-speed rotation · real S&amp;P 500 OHLC candlesticks · plain-English market guide.</p>

  <div class="fresh">
    <b>Data Freshness:</b> Latest Market Close: <b>{core['latest_date']}</b> (S&amp;P 500 <b>{core['latest_spx']:,.2f}</b>, {core['latest_spx_chg']:+.2f}%) &nbsp;·&nbsp;
    Fetched: <b>{core['fetched_at_et']}</b> ({built_utc}) &nbsp;·&nbsp;
    Active Pillars: <b>{core['latest_active']} / 6</b> &nbsp;·&nbsp;
    Basket Mode: <b>{htmllib.escape(cur_mode.upper())}</b> ({heat['hh_count']} vs {heat['def_count']})<br>
    <span class="muted">TPC-Web (GitHub Pages) shows the latest scheduled build (weekdays ~5:00 PM EST / 6:00 PM EDT). Reloading Chrome pulls the newest deployed build; to update immediately, click <b>Run workflow</b> under GitHub Actions. (In TPC-Local, click <b>Refresh Latest Data</b> to fetch live from Yahoo Finance.)</span>
  </div>

  <div class="tabs" role="tablist">
    <button type="button" class="tab-btn active" data-tab="ov">Overview</button>
    <button type="button" class="tab-btn" data-tab="ch">Charts</button>
    <button type="button" class="tab-btn" data-tab="pi">Pillars &amp; Indicators</button>
    <button type="button" class="tab-btn" data-tab="gu">Full Guide &amp; How to Interpret</button>
    <button type="button" class="tab-btn" data-tab="st">Settings (Edit 40/40 Lists)</button>
  </div>

  <!-- TAB 1: OVERVIEW -->
  <section class="panel active" id="tab-ov">
    <div class="verdict">
      <h3>{htmllib.escape(verdict_head)}</h3>
      <p>{htmllib.escape(verdict_body)}</p>
    </div>
    <div class="kpis">
      <div class="kpi">
        <div class="lbl">TPC-Bottom (Rebound)</div>
        <div class="val">{bval:.1f}</div>
        <span class="badge {_badge_cls(core['latest_bottom_status'])}">{core['latest_bottom_status']}</span>
        <div class="bar"><div style="width:{min(100,max(0,bval)):.1f}%;background:{_bar_color('bottom',bval)}"></div></div>
        <div class="muted">1d chg: <b>{bdlt:+.1f}</b> · Trigger ≥ 75</div>
      </div>
      <div class="kpi">
        <div class="lbl">TPC-Top (Fragility)</div>
        <div class="val">{tval:.1f}</div>
        <span class="badge {_badge_cls(core['latest_top_status'])}">{core['latest_top_status']}</span>
        <div class="bar"><div style="width:{min(100,max(0,tval)):.1f}%;background:{_bar_color('top',tval)}"></div></div>
        <div class="muted">1d chg: <b>{tdlt:+.1f}</b> · Trigger ≥ 70</div>
      </div>
      <div class="kpi">
        <div class="lbl">TPC-Matrix Quadrant</div>
        <div class="val-sm">{htmllib.escape(core['matrix_name'])}</div>
        <span class="badge b-blue">2×2 Regime</span>
        <div class="muted" style="margin-top:10px">{htmllib.escape(core['matrix_desc'])}</div>
      </div>
      <div class="kpi">
        <div class="lbl">TPC-Heat ({heat['hh_count']} vs {heat['def_count']})</div>
        <div class="val-sm">{htmllib.escape(hs)}</div>
        <span class="badge {_badge_cls(hs)}">Risk-Off {heat['risk_off_pct']:.1f}/100</span>
        <div class="bar"><div style="width:{min(100,max(0,heat['risk_off_pct'])):.1f}%;background:#0284c7"></div></div>
        <div class="muted">HH DD63: <b>{heat['hh_dd63']:.1f}%</b> · Ratio DD63: <b>{heat['ratio_dd63']:.1f}%</b></div>
      </div>
    </div>

    <div class="speeds">
      <div class="kpi">
        <div class="lbl">Daily Pulse (1d / 5d)</div>
        <div class="val-sm">1d Spread: {heat['spread_1d']:+.2f}%</div>
        <div class="muted">
          <b>1d:</b> HH {heat['hh_1d']:+.2f}% vs Def {heat['def_1d']:+.2f}%<br>
          <b>5d:</b> HH {heat['hh_5d']:+.2f}% vs Def {heat['def_5d']:+.2f}% · ROC <b>{heat['roc5']:+.2f}%</b><br>
          <b>Breadth:</b> Def &gt; HH med <b>{heat['breadth_def_1d']:.1f}%</b> · Def &gt; 0% <b>{heat['breadth_def_pos_1d']:.1f}%</b>
        </div>
      </div>
      <div class="kpi">
        <div class="lbl">Tactical (10d / 21d)</div>
        <div class="val-sm">21d ROC: {heat['roc21']:+.2f}%</div>
        <div class="muted">
          <b>10d:</b> HH {heat['hh_10d']:+.2f}% vs Def {heat['def_10d']:+.2f}% · ROC <b>{heat['roc10']:+.2f}%</b><br>
          <b>21d:</b> HH {heat['hh_21d_avg']:+.2f}% vs Def {heat['def_21d_avg']:+.2f}%<br>
          <b>Def &gt; HH med:</b> 10d <b>{heat['breadth_def_10d']:.1f}%</b> · 21d <b>{heat['breadth_def_21']:.1f}%</b>
        </div>
      </div>
      <div class="kpi">
        <div class="lbl">Structural (42d / 63d + Drawdown)</div>
        <div class="val-sm">63d ROC: {heat['roc63']:+.2f}%</div>
        <div class="muted">
          <b>42d:</b> ROC <b>{heat['roc42']:+.2f}%</b> · Def &gt; HH med <b>{heat['breadth_def_42']:.1f}%</b><br>
          <b>HH DD:</b> 63d <b>{heat['hh_dd63']:.2f}%</b> · 126d <b>{heat['hh_dd126']:.2f}%</b><br>
          <b>Ratio DD:</b> 63d <b>{heat['ratio_dd63']:.2f}%</b> · 126d <b>{heat['ratio_dd126']:.2f}%</b>
        </div>
      </div>
    </div>

    <div class="grid2">
      <div class="card">
        <h2>TPC-Matrix: Where Today Sits</h2>
        <div class="mat-grid" style="margin-top:10px">{mat_cells}</div>
      </div>
      <div class="card">
        <h2>What to Watch Next</h2>
        <ul>{watch_li}</ul>
      </div>
    </div>
  </section>

  <!-- TAB 2: CHARTS -->
  <section class="panel" id="tab-ch">
    <div class="card chart-card" id="card-main">
      <div class="card-head">
        <h2>S&amp;P 500 OHLC &amp; TPC Signal Scores</h2>
        <div class="card-tools">
          <button type="button" class="mini active" id="btnCandle">Candlestick</button>
          <button type="button" class="mini" id="btnLine">Line</button>
          <button type="button" class="mini fs-btn" data-target="card-main">Expand / Fullscreen</button>
        </div>
      </div>
      <div class="chart-wrap">{main_chart_html}</div>
      <div class="cap">{htmllib.escape(CHART_CAPTIONS["main"])}</div>
    </div>

    <div class="card chart-card" id="card-spread">
      <div class="card-head">
        <h2>Daily Rotation Spread (HH − Def %, Trailing 63 Trading Days)</h2>
        <div class="card-tools">
          <button type="button" class="mini fs-btn" data-target="card-spread">Expand / Fullscreen</button>
        </div>
      </div>
      <div class="chart-wrap">{spread_chart_html}</div>
      <div class="cap">Green bars show days when High-Heat 40 outperformed Defensive 40; coral/red bars show days when Defensive led. Clusters of red bars mark active risk-off rotation.</div>
    </div>

    <div class="grid2">
      <div class="card chart-card" id="card-heat">
        <div class="card-head">
          <h2>TPC-Heat Indexed Curves ({heat['hh_count']} vs {heat['def_count']})</h2>
          <button type="button" class="mini fs-btn" data-target="card-heat">Expand / Fullscreen</button>
        </div>
        <div class="chart-wrap">{heat_chart_html}</div>
        <div class="cap">{htmllib.escape(CHART_CAPTIONS["heat"])}</div>
      </div>
      <div class="card chart-card" id="card-ratio">
        <div class="card-head">
          <h2>High-Heat / Defensive Rotation Ratio</h2>
          <button type="button" class="mini fs-btn" data-target="card-ratio">Expand / Fullscreen</button>
        </div>
        <div class="chart-wrap">{ratio_chart_html}</div>
        <div class="cap">{htmllib.escape(CHART_CAPTIONS["ratio"])}</div>
      </div>
    </div>
  </section>

  <!-- TAB 3: PILLARS & INDICATORS -->
  <section class="panel" id="tab-pi">
    <div class="card chart-card" id="card-pillars">
      <div class="card-head">
        <h2>Live 6-Pillar Dual Reading (0–100 Causal Percentile)</h2>
        <button type="button" class="mini fs-btn" data-target="card-pillars">Expand / Fullscreen</button>
      </div>
      <div class="chart-wrap">{pillar_chart_html}</div>
      <div class="tbl-scroll">
        <table>
          <thead><tr><th>Pillar</th><th class="num">Bot Wt</th><th class="num">TPC-Bottom</th><th class="num">Top Wt</th><th class="num">TPC-Top</th></tr></thead>
          <tbody>{p_rows}</tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <h2 style="margin-bottom:10px">All 32 Constituent Indicators (20 TPC-Bottom + 12 TPC-Top)</h2>
      <div class="filter-row">
        <select id="sideFilter">
          <option value="ALL">All sides (32)</option>
          <option value="TPC-Bottom">TPC-Bottom (20)</option>
          <option value="TPC-Top">TPC-Top (12)</option>
        </select>
        <input type="text" id="indSearch" placeholder="Search indicator, ticker, or pillar (e.g., HYG, VIX, P3 Corr)...">
      </div>
      <div class="tbl-scroll">
        <table id="indTable">
          <thead><tr><th>Side</th><th>Pillar</th><th>Indicator &amp; Takeaway</th><th>Tickers</th><th class="num">Raw</th><th class="num">Pct (0–100)</th><th>Status</th></tr></thead>
          <tbody>{ind_rows}</tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 4: FULL GUIDE -->
  <section class="panel" id="tab-gu">
    <div class="card">
      <h2 style="margin-bottom:8px">What Does a 0–100 Percentile Score Actually Mean?</h2>
      <p style="margin:0">{htmllib.escape(PERCENTILE_EXPLAINER)}</p>
    </div>
    <div class="grid2">
      <div class="card">
        <h2 style="margin-bottom:8px">TPC-Bottom Bands (Rebound Exhaustion)</h2>
        <div class="tbl-scroll"><table><thead><tr><th>Score</th><th>Status</th><th>Plain-English Meaning</th></tr></thead><tbody>{_tbl_rows(BOTTOM_BANDS)}</tbody></table></div>
      </div>
      <div class="card">
        <h2 style="margin-bottom:8px">TPC-Top Bands (Pre-Drop Fragility)</h2>
        <div class="tbl-scroll"><table><thead><tr><th>Score</th><th>Status</th><th>Plain-English Meaning</th></tr></thead><tbody>{_tbl_rows(TOP_BANDS)}</tbody></table></div>
      </div>
    </div>
    <div class="card">
      <h2 style="margin-bottom:8px">TPC-Matrix 2×2 Regime Quadrants (2000–2026)</h2>
      <div class="tbl-scroll"><table><thead><tr><th>Quadrant</th><th>Cutoffs</th><th>Frequency</th><th>Avg 21d / 63d</th><th>P(dd ≤ −7%)</th><th>Notes</th></tr></thead><tbody>{_tbl_rows(MATRIX_QUADRANTS)}</tbody></table></div>
    </div>
    <div class="card">
      <h2 style="margin-bottom:8px">TPC-Heat Regimes (3-Speed Multi-Horizon)</h2>
      <div class="tbl-scroll"><table><thead><tr><th>Regime</th><th>Rule</th><th>What It Means</th></tr></thead><tbody>{_tbl_rows(HEAT_REGIMES)}</tbody></table></div>
    </div>
    <div class="grid2">
      <div class="card">
        <h2 style="margin-bottom:8px">Real-World Historical Examples</h2>
        <ul>{examples_li}</ul>
      </div>
      <div class="card">
        <h2 style="margin-bottom:8px">The 6 Pillars (P1–P6)</h2>
        <ul>{pillars_li}</ul>
      </div>
    </div>
    <div class="card">
      <h2 style="margin-bottom:8px">Honest Limitations &amp; Refresh Behavior</h2>
      <ul>{lims_li}</ul>
    </div>
  </section>

  <!-- TAB 5: SETTINGS -->
  <section class="panel" id="tab-st">
    <div class="card">
      <h2 style="margin-bottom:6px">Edit TPC-Heat Ticker Lists (No API Key Required)</h2>
      <p class="sub" style="margin-bottom:8px">Paste comma-, space-, semicolon-, or newline-separated tickers below. Exporting sets <code>"mode": "manual"</code> so monthly auto-rebalancing will not overwrite your custom lists.</p>
      <div class="grid2">
        <div>
          <label for="hhBox"><b>High-Heat / Volatile Basket</b></label>
          <textarea id="hhBox">{htmllib.escape(cur_hh_str)}</textarea>
          <div class="muted" id="hhCount" style="margin-top:4px"></div>
        </div>
        <div>
          <label for="defBox"><b>Defensive Basket</b></label>
          <textarea id="defBox">{htmllib.escape(cur_def_str)}</textarea>
          <div class="muted" id="defCount" style="margin-top:4px"></div>
        </div>
      </div>
      <div style="margin-top:10px">
        <label for="notesBox"><b>Notes (optional)</b></label>
        <input type="text" id="notesBox" value="{htmllib.escape(cur_notes)}" placeholder="e.g., Custom AI/semis vs. staples/utilities list">
      </div>
      <div class="btn-row">
        <button type="button" class="action primary" id="dlBtn">Download baskets.json</button>
        <button type="button" class="action" id="copyBtn">Copy baskets.json</button>
        <span id="exportStatus" style="font-size:13px;font-weight:600;color:#065f46"></span>
      </div>
      <div class="steps">
        <b>How to update your live GitHub Pages site (3 steps):</b><br>
        1. Click <b>Download baskets.json</b> above (exports clean, uppercase, deduplicated tickers with <code>"mode": "manual"</code>).<br>
        2. Open your GitHub repo in Chrome, click <b>Add file → Upload files</b>, and drag &amp; drop <code>baskets.json</code> to replace the existing file.<br>
        3. Click <b>Commit changes</b> — <code>update_dashboard.yml</code> triggers automatically and rebuilds this site with your custom tickers!
      </div>
    </div>
  </section>
</div>

<script>
(function() {{
  function resizePlotsIn(container) {{
    if (!window.Plotly || !container) return;
    container.querySelectorAll(".plotly-graph-div").forEach(g => {{
      try {{ Plotly.Plots.resize(g); }} catch (e) {{}}
    }});
  }}

  // Tabs
  const btns = document.querySelectorAll(".tab-btn");
  const panels = document.querySelectorAll(".panel");
  btns.forEach(btn => {{
    btn.addEventListener("click", () => {{
      btns.forEach(b => b.classList.remove("active"));
      panels.forEach(p => p.classList.remove("active"));
      btn.classList.add("active");
      const activePanel = document.getElementById("tab-" + btn.dataset.tab);
      activePanel.classList.add("active");
      setTimeout(() => resizePlotsIn(activePanel), 60);
    }});
  }});

  // Candlestick / Line Toggle
  const btnCandle = document.getElementById("btnCandle");
  const btnLine = document.getElementById("btnLine");
  const mainChart = document.getElementById("mainChart");
  if (btnCandle && btnLine && mainChart) {{
    btnCandle.addEventListener("click", () => {{
      btnCandle.classList.add("active");
      btnLine.classList.remove("active");
      Plotly.restyle(mainChart, {{ visible: true }}, [0]);
      Plotly.restyle(mainChart, {{ visible: false }}, [1]);
    }});
    btnLine.addEventListener("click", () => {{
      btnLine.classList.add("active");
      btnCandle.classList.remove("active");
      Plotly.restyle(mainChart, {{ visible: false }}, [0]);
      Plotly.restyle(mainChart, {{ visible: true }}, [1]);
    }});
  }}

  // Fullscreen / Expand overlay modal (fixed 96vw x 96vh)
  const backdrop = document.getElementById("fsBackdrop");
  let activeFsCard = null;
  function closeFs() {{
    if (!activeFsCard) return;
    activeFsCard.classList.remove("is-fs");
    const btn = activeFsCard.querySelector(".fs-btn");
    if (btn) btn.textContent = "Expand / Fullscreen";
    backdrop.classList.remove("active");
    const card = activeFsCard;
    activeFsCard = null;
    setTimeout(() => resizePlotsIn(card), 60);
  }}
  document.querySelectorAll(".fs-btn").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const card = document.getElementById(btn.dataset.target);
      if (activeFsCard === card) {{
        closeFs();
      }} else {{
        closeFs();
        activeFsCard = card;
        card.classList.add("is-fs");
        btn.textContent = "Close (Esc)";
        backdrop.classList.add("active");
        setTimeout(() => resizePlotsIn(card), 80);
      }}
    }});
  }});
  backdrop.addEventListener("click", closeFs);
  document.addEventListener("keydown", e => {{ if (e.key === "Escape") closeFs(); }});
  window.addEventListener("resize", () => {{
    document.querySelectorAll(".panel.active, .chart-card.is-fs").forEach(el => resizePlotsIn(el));
  }});

  // Indicator filter/search
  const sideSel = document.getElementById("sideFilter");
  const indSearch = document.getElementById("indSearch");
  const rows = Array.from(document.querySelectorAll("#indTable tbody tr"));
  function filterInds() {{
    const s = sideSel.value;
    const q = (indSearch.value || "").trim().toLowerCase();
    rows.forEach(tr => {{
      const matchSide = (s === "ALL" || tr.dataset.side === s);
      const matchQ = (!q || tr.textContent.toLowerCase().includes(q));
      tr.style.display = (matchSide && matchQ) ? "" : "none";
    }});
  }}
  sideSel.addEventListener("change", filterInds);
  indSearch.addEventListener("input", filterInds);

  // Settings JSON exporter
  const META = {meta_json};
  const hhBox = document.getElementById("hhBox");
  const defBox = document.getElementById("defBox");
  const notesBox = document.getElementById("notesBox");
  const hhCount = document.getElementById("hhCount");
  const defCount = document.getElementById("defCount");
  const statusEl = document.getElementById("exportStatus");

  function parseTickers(raw) {{
    const parts = (raw || "").trim().split(/[\\s,;]+/);
    const seen = new Set();
    const out = [];
    for (const p of parts) {{
      const t = p.trim().replace(/^\\$+/, "").toUpperCase();
      if (!t || !/^[A-Z0-9.\\-]{{1,10}}$/.test(t)) continue;
      if (!seen.has(t)) {{ seen.add(t); out.push(t); }}
    }}
    return out;
  }}
  function updateCounts() {{
    hhCount.textContent = "Live count: " + parseTickers(hhBox.value).length + " unique tickers";
    defCount.textContent = "Live count: " + parseTickers(defBox.value).length + " unique tickers";
  }}
  function buildJson() {{
    const hh = parseTickers(hhBox.value);
    const df = parseTickers(defBox.value);
    return JSON.stringify({{
      mode: "manual",
      as_of: META.today,
      updated_at: new Date().toISOString().replace(/\\.\\d{{3}}Z$/, "Z"),
      notes: (notesBox.value || "").trim(),
      pool_screened: hh.length + df.length,
      high_heat: hh.map(t => ({{ ticker: t }})),
      defensive: df.map(t => ({{ ticker: t }}))
    }}, null, 2);
  }}
  hhBox.addEventListener("input", updateCounts);
  defBox.addEventListener("input", updateCounts);
  updateCounts();

  document.getElementById("dlBtn").addEventListener("click", () => {{
    const blob = new Blob([buildJson()], {{ type: "application/json" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "baskets.json";
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
    statusEl.textContent = "Downloaded baskets.json (mode: manual)";
  }});
  document.getElementById("copyBtn").addEventListener("click", () => {{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(buildJson()).then(() => {{
        statusEl.textContent = "Copied baskets.json to clipboard!";
      }}).catch(() => {{ statusEl.textContent = "Copy blocked — use Download baskets.json."; }});
    }} else {{
      statusEl.textContent = "Copy unavailable — use Download baskets.json.";
    }}
  }});
}})();
</script>
</body>
</html>"""
    open(out_path, "w", encoding="utf-8").write(page)
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build standalone TPC-Web v2 index.html.")
    parser.add_argument("--force-refresh", action="store_true", help="Bypass 15-min cache and fetch fresh Yahoo Finance data.")
    args = parser.parse_args()
    p = build_index_html(force_refresh=args.force_refresh)
    print(f"Built {p} ({os.path.getsize(p)/1024:.1f} KB)")
