"""TPC-Local v2: Modern 5-Tab Turning-Point Compass Streamlit Dashboard.

Includes 3-speed TPC-Heat rotation + drawdown from peak, real ^GSPC OHLC
candlesticks (with Line toggle), Daily Rotation Spread bar chart, and
bulletproof responsive/fullscreen Plotly framing.
"""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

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
from tpc_heat import compute_tpc_heat, parse_ticker_list, save_manual_baskets

st.set_page_config(page_title="Turning-Point Compass v2", page_icon="🧭", layout="wide")

st.markdown("""
<style>
  .block-container { padding-top: 1.4rem; padding-bottom: 2.5rem; max-width: 1240px; }
  .tpc-fresh {
    background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 12px;
    padding: 10px 14px; font-size: 13px; color: #334155; margin-bottom: 14px;
  }
  .tpc-verdict {
    background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%);
    border: 1px solid #cbd5e1; border-radius: 16px;
    padding: 18px 20px; margin-bottom: 16px;
  }
  .tpc-verdict h3 { margin: 0 0 6px; font-size: 19px; color: #0f172a; }
  .tpc-verdict p { margin: 0; font-size: 14.5px; color: #334155; line-height: 1.5; }
  .tpc-card {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px;
    padding: 15px 16px; margin-bottom: 12px; height: 100%;
  }
  .tpc-lbl { font-size: 11px; font-weight: 700; color: #64748b; text-transform: uppercase; letter-spacing: 0.04em; }
  .tpc-val { font-size: 27px; font-weight: 800; color: #0f172a; margin: 4px 0; line-height: 1.1; }
  .tpc-val-sm { font-size: 18px; font-weight: 800; color: #0f172a; margin: 6px 0 4px; line-height: 1.18; }
  .tpc-badge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; }
  .b-green { background: #dcfce7; color: #166534; }
  .b-amber { background: #fef3c7; color: #92400e; }
  .b-red { background: #fee2e2; color: #991b1b; }
  .b-blue { background: #dbeafe; color: #1e40af; }
  .b-slate { background: #e2e8f0; color: #334155; }
  .tpc-bar { height: 8px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin: 10px 0 6px; }
  .tpc-bar > div { height: 100%; border-radius: 999px; }
  .tpc-sub { font-size: 12.2px; color: #475569; line-height: 1.45; }
  .tpc-cap {
    background: #f8fafc; border-left: 3px solid #64748b; border-radius: 8px;
    padding: 10px 14px; font-size: 13px; color: #334155; margin: 6px 0 18px;
  }
  .mat-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .mat-cell { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px; }
  .mat-cell.active { background: #eff6ff; border: 2px solid #2563eb; }
</style>
""", unsafe_allow_html=True)

PLOT_CFG = {"responsive": True, "displayModeBar": True}


def badge_cls(status: str) -> str:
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


def bar_color(side: str, val: float) -> str:
    if side == "bottom":
        return "#16a34a" if val < 50 else ("#d97706" if val < 75 else "#059669")
    return "#16a34a" if val < 50 else ("#d97706" if val < 75 else "#dc2626")


@st.cache_data(ttl=900, show_spinner="Loading live market data from Yahoo Finance...")
def load_all(n: int):
    return compute_tpc_core(force_refresh=(n > 0)), compute_tpc_heat(force_refresh=(n > 0))


if "rc" not in st.session_state:
    st.session_state.rc = 0
if "settings_msg" not in st.session_state:
    st.session_state.settings_msg = None

h1, h2 = st.columns([4.2, 1.3])
with h1:
    st.title("Turning-Point Compass (TPC) v2")
    st.caption("3-speed rotation · real S&P 500 OHLC candlesticks · plain-English market guide")
with h2:
    st.write("")
    if st.button("Refresh Latest Data", type="primary", use_container_width=True):
        st.session_state.rc += 1
        st.cache_data.clear()
        st.rerun()

core, heat = load_all(st.session_state.rc)
df = core["df"]
ohlc = core.get("spx_ohlc")
verdict_head, verdict_body = build_verdict(core, heat)

st.markdown(
    f"""<div class="tpc-fresh">
    <b>Data Freshness:</b> Latest Market Close: <b>{core['latest_date']}</b> (S&amp;P 500 <b>{core['latest_spx']:,.2f}</b>, {core['latest_spx_chg']:+.2f}%) &nbsp;·&nbsp;
    Fetched: <b>{core['fetched_at_et']}</b> ({core['fetched_at_utc']}) &nbsp;·&nbsp;
    Active Pillars: <b>{core['latest_active']} / 6</b> &nbsp;·&nbsp;
    Basket Mode: <b>{heat['mode'].upper()}</b> ({heat['hh_count']} vs {heat['def_count']})<br>
    <span style="color:#475569;font-size:12px;">In <b>TPC-Local</b>, clicking <i>Refresh Latest Data</i> clears the 15-min cache and re-fetches live from Yahoo Finance. In <b>TPC-Web (GitHub Pages)</b>, refreshing Chrome shows the latest scheduled post-close build (or click Run workflow in GitHub Actions).</span>
    </div>""",
    unsafe_allow_html=True,
)

tab_ov, tab_ch, tab_pi, tab_gu, tab_st = st.tabs([
    "Overview",
    "Charts",
    "Pillars & Indicators",
    "Full Guide & How to Interpret",
    "Settings (Edit 40/40 Lists)",
])

# ------------------------------------------------------------------ TAB 1: OVERVIEW
with tab_ov:
    st.markdown(
        f"""<div class="tpc-verdict"><h3>{verdict_head}</h3><p>{verdict_body}</p></div>""",
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        bval = core["latest_bottom"]
        bdlt = bval - core["latest_bottom_prev"]
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">TPC-Bottom (Rebound)</div>
              <div class="tpc-val">{bval:.1f}</div>
              <span class="tpc-badge {badge_cls(core['latest_bottom_status'])}">{core['latest_bottom_status']}</span>
              <div class="tpc-bar"><div style="width:{min(100,max(0,bval)):.1f}%;background:{bar_color('bottom',bval)};"></div></div>
              <div class="tpc-sub">1d chg: <b>{bdlt:+.1f}</b> · Trigger &ge; 75</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k2:
        tval = core["latest_top"]
        tdlt = tval - core["latest_top_prev"]
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">TPC-Top (Fragility)</div>
              <div class="tpc-val">{tval:.1f}</div>
              <span class="tpc-badge {badge_cls(core['latest_top_status'])}">{core['latest_top_status']}</span>
              <div class="tpc-bar"><div style="width:{min(100,max(0,tval)):.1f}%;background:{bar_color('top',tval)};"></div></div>
              <div class="tpc-sub">1d chg: <b>{tdlt:+.1f}</b> · Trigger &ge; 70</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">TPC-Matrix Quadrant</div>
              <div class="tpc-val-sm">{core['matrix_name']}</div>
              <span class="tpc-badge b-blue">2&times;2 Regime</span>
              <div class="tpc-sub" style="margin-top:12px;">{core['matrix_desc']}</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k4:
        hs = heat["signal_name"]
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">TPC-Heat ({heat['hh_count']} vs {heat['def_count']})</div>
              <div class="tpc-val-sm">{hs}</div>
              <span class="tpc-badge {badge_cls(hs)}">Risk-Off {heat['risk_off_pct']:.1f}/100</span>
              <div class="tpc-bar"><div style="width:{min(100,max(0,heat['risk_off_pct'])):.1f}%;background:#0284c7;"></div></div>
              <div class="tpc-sub">HH DD63: <b>{heat['hh_dd63']:.1f}%</b> · Ratio DD63: <b>{heat['ratio_dd63']:.1f}%</b></div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.subheader("TPC-Heat 3-Speed Rotation & Drawdown From Peak")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">Daily Pulse (1d / 5d)</div>
              <div class="tpc-val-sm">1d Spread: {heat['spread_1d']:+.2f}%</div>
              <div class="tpc-sub">
                <b>1d:</b> HH {heat['hh_1d']:+.2f}% vs Def {heat['def_1d']:+.2f}%<br>
                <b>5d:</b> HH {heat['hh_5d']:+.2f}% vs Def {heat['def_5d']:+.2f}% · Ratio ROC <b>{heat['roc5']:+.2f}%</b><br>
                <b>Daily Breadth:</b> Def &gt; HH med <b>{heat['breadth_def_1d']:.1f}%</b> · Def &gt; 0% <b>{heat['breadth_def_pos_1d']:.1f}%</b>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">Tactical (10d / 21d)</div>
              <div class="tpc-val-sm">21d ROC: {heat['roc21']:+.2f}%</div>
              <div class="tpc-sub">
                <b>10d:</b> HH {heat['hh_10d']:+.2f}% vs Def {heat['def_10d']:+.2f}% · Ratio ROC <b>{heat['roc10']:+.2f}%</b><br>
                <b>21d:</b> HH {heat['hh_21d_avg']:+.2f}% vs Def {heat['def_21d_avg']:+.2f}%<br>
                <b>Breadth (Def &gt; HH med):</b> 10d <b>{heat['breadth_def_10d']:.1f}%</b> · 21d <b>{heat['breadth_def_21']:.1f}%</b>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">Structural (42d / 63d + Drawdown)</div>
              <div class="tpc-val-sm">63d ROC: {heat['roc63']:+.2f}%</div>
              <div class="tpc-sub">
                <b>42d:</b> Ratio ROC <b>{heat['roc42']:+.2f}%</b> · Def &gt; HH med <b>{heat['breadth_def_42']:.1f}%</b><br>
                <b>High-Heat DD:</b> 63d <b>{heat['hh_dd63']:.2f}%</b> · 126d <b>{heat['hh_dd126']:.2f}%</b><br>
                <b>HH/Def Ratio DD:</b> 63d <b>{heat['ratio_dd63']:.2f}%</b> · 126d <b>{heat['ratio_dd126']:.2f}%</b>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.write("")
    left, right = st.columns([1.25, 1])
    with left:
        st.subheader("TPC-Matrix: Where Today Sits")
        active_q = core["matrix_name"]
        q_order = [
            ("Fragile / Caution", "Top &ge; 70, Bottom &lt; 75", "298d (4.5%) · 21d -0.37%"),
            ("Conflicted", "Top &ge; 70, Bottom &ge; 75", "0d (0.0%) · Rare clash"),
            ("Neutral / Trend", "Top &lt; 70, Bottom &lt; 75", "5,286d (79.5%) · 63d +1.67%"),
            ("Rebound Zone", "Top &lt; 70, Bottom &ge; 75", "1,004d (15.1%) · 63d +3.47%"),
        ]
        cells_html = []
        for qname, qrule, qhist in q_order:
            is_act = qname == active_q
            tag = ' &nbsp;<span class="tpc-badge b-blue">TODAY</span>' if is_act else ""
            cells_html.append(
                f'<div class="mat-cell {"active" if is_act else ""}">'
                f'<b>{qname}</b>{tag}<div style="font-size:12px;color:#475569;margin-top:4px;">{qrule}<br>{qhist}</div></div>'
            )
        st.markdown(f'<div class="mat-grid">{"".join(cells_html)}</div>', unsafe_allow_html=True)

    with right:
        st.subheader("What to Watch Next")
        for title, body in WHAT_TO_WATCH:
            st.markdown(f"- **{title}:** {body}")

# ------------------------------------------------------------------ TAB 2: CHARTS
with tab_ch:
    st.subheader("S&P 500 with TPC-Bottom & TPC-Top Signal Zones")
    ctrl1, ctrl2 = st.columns([3.2, 1.4])
    with ctrl1:
        rng = st.radio("Time window", ["3M", "6M", "1Y", "3Y", "5Y", "10Y", "ALL"], index=2, horizontal=True)
    with ctrl2:
        chart_style = st.radio("Price style", ["Candlestick", "Line"], index=0, horizontal=True)

    days_map = {"3M": 63, "6M": 126, "1Y": 252, "3Y": 756, "5Y": 1260, "10Y": 2520, "ALL": len(df)}
    dplot = df.tail(days_map[rng])
    oplot = ohlc.reindex(dplot.index).dropna() if ohlc is not None else None

    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06,
        row_heights=[0.48, 0.28, 0.24],
        subplot_titles=(
            "S&P 500 (^GSPC) — Shaded Green: TPC-Bottom ≥75 | Amber: TPC-Top ≥70",
            "TPC-Bottom (Green) & TPC-Top (Amber) Scores (0–100)",
            "Historical TPC-Heat Proxy: XLK / (0.5·XLP + 0.5·XLU) (Zero Hindsight)",
        ),
    )

    if chart_style == "Candlestick" and oplot is not None and len(oplot) > 0:
        fig.add_trace(
            go.Candlestick(
                x=oplot.index,
                open=oplot["Open"], high=oplot["High"], low=oplot["Low"], close=oplot["Close"],
                name="S&P 500 OHLC",
                increasing=dict(line=dict(color="#10b981", width=1.1), fillcolor="#10b981"),
                decreasing=dict(line=dict(color="#ef4444", width=1.1), fillcolor="#ef4444"),
                whiskerwidth=0.6,
            ),
            row=1, col=1,
        )
    else:
        fig.add_trace(
            go.Scatter(
                x=dplot.index, y=dplot["SPX"], name="S&P 500",
                line=dict(color="#0f172a", width=1.8),
                hovertemplate="Date: %{x|%Y-%m-%d}<br>SPX: %{y:,.2f}<extra></extra>",
            ),
            row=1, col=1,
        )

    bot_mask = dplot["TPC_Bottom"] >= 75
    top_mask = dplot["TPC_Top"] >= 70
    ymin = float(dplot["SPX"].min()) * 0.96
    ymax = float(dplot["SPX"].max()) * 1.04
    if bot_mask.any():
        fig.add_trace(
            go.Scatter(
                x=dplot.index, y=[ymax if m else ymin for m in bot_mask],
                mode="lines", line=dict(width=0), fill="tonexty",
                fillcolor="rgba(16,185,129,0.12)", name="Bottom ≥75 zone", hoverinfo="skip",
            ),
            row=1, col=1,
        )
    if top_mask.any():
        fig.add_trace(
            go.Scatter(
                x=dplot.index, y=[ymax if m else ymin for m in top_mask],
                mode="lines", line=dict(width=0), fill="tozeroy",
                fillcolor="rgba(217,119,6,0.09)", name="Top ≥70 zone", hoverinfo="skip",
            ),
            row=1, col=1,
        )

    fig.update_yaxes(type="log" if rng in ("3Y", "5Y", "10Y", "ALL") else "linear", automargin=True, row=1, col=1)
    fig.update_xaxes(rangeslider_visible=False, row=1, col=1)

    fig.add_trace(go.Scatter(x=dplot.index, y=dplot["TPC_Bottom"], name="TPC-Bottom", line=dict(color="#059669", width=1.5)), row=2, col=1)
    fig.add_trace(go.Scatter(x=dplot.index, y=dplot["TPC_Top"], name="TPC-Top", line=dict(color="#d97706", width=1.5)), row=2, col=1)
    fig.add_hline(y=75, line_dash="dash", line_color="#059669", row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="#d97706", row=2, col=1)
    fig.update_yaxes(range=[0, 102], automargin=True, row=2, col=1)

    fig.add_trace(go.Scatter(x=dplot.index, y=dplot["Heat_Proxy"], name="Heat Proxy (XLK/Def)", line=dict(color="#6366f1", width=1.4)), row=3, col=1)
    fig.update_yaxes(automargin=True, row=3, col=1)
    fig.update_layout(
        autosize=True, height=780, hovermode="x unified",
        margin=dict(l=56, r=24, t=72, b=44),
        legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="center", x=0.5),
    )
    st.plotly_chart(fig, use_container_width=True, config=PLOT_CFG)
    st.markdown(f'<div class="tpc-cap">{CHART_CAPTIONS["main"]}</div>', unsafe_allow_html=True)

    # Daily Rotation Spread bar chart
    st.subheader("Daily Rotation Spread (HH − Def %, Trailing 63 Trading Days)")
    ds = heat["daily_spread_series"]
    sf = go.Figure()
    sf.add_trace(go.Bar(
        x=ds.index, y=ds.values, name="1d Spread (HH − Def)",
        marker_color=["#10b981" if v >= 0 else "#ef4444" for v in ds.values],
        hovertemplate="%{x|%Y-%m-%d}<br>Spread: %{y:+.2f}%<extra></extra>",
    ))
    sf.add_hline(y=0, line_color="#64748b", line_width=1)
    sf.update_layout(
        autosize=True, height=300, margin=dict(l=56, r=24, t=34, b=40),
        yaxis=dict(title="HH − Def (%)", automargin=True), xaxis=dict(automargin=True),
    )
    st.plotly_chart(sf, use_container_width=True, config=PLOT_CFG)
    st.markdown(
        '<div class="tpc-cap">Green bars show days when High-Heat 40 outperformed Defensive 40; coral/red bars show days when Defensive led. Clusters of red bars mark active risk-off rotation.</div>',
        unsafe_allow_html=True,
    )

    c_h1, c_h2 = st.columns(2)
    with c_h1:
        st.subheader(f"TPC-Heat Indexed Curves ({heat['hh_count']} vs {heat['def_count']})")
        hf = go.Figure()
        hf.add_trace(go.Scatter(x=heat["hh_curve"].index, y=heat["hh_curve"], name=f"High-Heat ({heat['hh_count']})", line=dict(color="#dc2626", width=1.8)))
        hf.add_trace(go.Scatter(x=heat["def_curve"].index, y=heat["def_curve"], name=f"Defensive ({heat['def_count']})", line=dict(color="#0284c7", width=1.8)))
        hf.update_layout(autosize=True, height=360, hovermode="x unified", margin=dict(l=56, r=20, t=48, b=40), legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0.5, xanchor="center"))
        hf.update_yaxes(automargin=True)
        st.plotly_chart(hf, use_container_width=True, config=PLOT_CFG)
        st.markdown(f'<div class="tpc-cap">{CHART_CAPTIONS["heat"]}</div>', unsafe_allow_html=True)
    with c_h2:
        st.subheader("High-Heat / Defensive Rotation Ratio")
        rf = go.Figure()
        rf.add_trace(go.Scatter(x=heat["rot_ratio"].index, y=heat["rot_ratio"], name="HH / Def Ratio", line=dict(color="#4f46e5", width=1.7)))
        rf.update_layout(autosize=True, height=360, hovermode="x unified", margin=dict(l=56, r=20, t=48, b=40))
        rf.update_yaxes(automargin=True)
        st.plotly_chart(rf, use_container_width=True, config=PLOT_CFG)
        st.markdown(f'<div class="tpc-cap">{CHART_CAPTIONS["ratio"]}</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ TAB 3: PILLARS & INDICATORS
with tab_pi:
    st.subheader("Live 6-Pillar Dual Reading (0–100 Causal Percentile)")
    p_df = pd.DataFrame(core["pillar_rows"])
    pfig = go.Figure()
    pfig.add_trace(go.Bar(y=p_df["pillar"], x=p_df["bot_score"], orientation="h", name="TPC-Bottom", marker_color="#059669"))
    pfig.add_trace(go.Bar(y=p_df["pillar"], x=p_df["top_score"], orientation="h", name="TPC-Top", marker_color="#d97706"))
    pfig.add_vline(x=75, line_dash="dash", line_color="#059669")
    pfig.add_vline(x=70, line_dash="dash", line_color="#d97706")
    pfig.update_layout(
        barmode="group", autosize=True, height=360,
        xaxis=dict(range=[0, 100], automargin=True), yaxis=dict(autorange="reversed", automargin=True),
        margin=dict(l=84, r=24, t=44, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0.5, xanchor="center"),
    )
    st.plotly_chart(pfig, use_container_width=True, config=PLOT_CFG)
    st.dataframe(p_df[["pillar", "bot_wt", "bot_score", "bot_status", "top_wt", "top_score", "top_status", "description"]], use_container_width=True, hide_index=True)

    st.subheader("All 32 Constituent Indicators (20 TPC-Bottom + 12 TPC-Top)")
    f1, f2 = st.columns([1.2, 2.5])
    with f1:
        side_filter = st.selectbox("Filter side", ["All", "TPC-Bottom", "TPC-Top"])
    with f2:
        q = st.text_input("Search indicator, ticker, or pillar", placeholder="e.g., HYG, VIX, P3 Corr...")
    idf = pd.DataFrame(core["indicator_rows"])
    if side_filter != "All":
        idf = idf[idf["side"] == side_filter]
    if q.strip():
        mask = (
            idf["indicator"].str.contains(q, case=False, na=False)
            | idf["tickers"].str.contains(q, case=False, na=False)
            | idf["pillar"].str.contains(q, case=False, na=False)
            | idf["meaning"].str.contains(q, case=False, na=False)
        )
        idf = idf[mask]
    st.dataframe(idf[["side", "pillar", "indicator", "tickers", "raw", "score", "status", "meaning"]], use_container_width=True, hide_index=True, height=520)

# ------------------------------------------------------------------ TAB 4: FULL GUIDE
with tab_gu:
    st.subheader("What Does a 0–100 Percentile Score Actually Mean?")
    st.info(PERCENTILE_EXPLAINER)
    g1, g2 = st.columns(2)
    with g1:
        st.markdown("### TPC-Bottom Bands (Rebound Exhaustion)")
        st.dataframe(pd.DataFrame(BOTTOM_BANDS, columns=["Score", "Status", "Plain-English Meaning"]), use_container_width=True, hide_index=True)
    with g2:
        st.markdown("### TPC-Top Bands (Pre-Drop Fragility)")
        st.dataframe(pd.DataFrame(TOP_BANDS, columns=["Score", "Status", "Plain-English Meaning"]), use_container_width=True, hide_index=True)
    st.markdown("### TPC-Matrix 2×2 Regime Quadrants (2000–2026)")
    st.dataframe(pd.DataFrame(MATRIX_QUADRANTS, columns=["Quadrant", "Cutoffs", "Frequency", "Avg 21d / 63d", "P(dd <= -7%)", "Notes"]), use_container_width=True, hide_index=True)
    st.markdown("### TPC-Heat Regimes (3-Speed Rotation)")
    st.dataframe(pd.DataFrame(HEAT_REGIMES, columns=["Regime", "21d Rule", "What It Means"]), use_container_width=True, hide_index=True)
    st.markdown("### Real-World Historical Examples")
    for title, desc in REAL_EXAMPLES:
        st.markdown(f"- **{title}:** {desc}")
    st.markdown("### The 6 Pillars (P1–P6)")
    for row in core["pillar_rows"]:
        st.markdown(f"- **{row['pillar']}** (Bottom weight {row['bot_wt']}, Top weight {row['top_wt']}): {row['description']}")
    st.markdown("### Honest Limitations & Refresh Behavior")
    for lim in LIMITATIONS:
        st.markdown(f"- {lim}")

# ------------------------------------------------------------------ TAB 5: SETTINGS
with tab_st:
    st.subheader("Edit TPC-Heat Ticker Baskets")
    st.markdown(
        f"Current mode: **`{heat.get('mode', 'auto')}`** · Market close: **`{heat['as_of']}`** · "
        f"Last basket edit: **`{heat.get('updated_at', heat['as_of'])}`** · No Gemini API key required."
    )
    if st.session_state.settings_msg:
        level, msg = st.session_state.settings_msg
        if level == "success":
            st.success(msg)
        elif level == "warning":
            st.warning(msg)
        else:
            st.error(msg)
    cur_hh = ", ".join(x["ticker"] if isinstance(x, dict) else str(x) for x in heat["baskets"].get("high_heat", []))
    cur_def = ", ".join(x["ticker"] if isinstance(x, dict) else str(x) for x in heat["baskets"].get("defensive", []))
    col_hh, col_def = st.columns(2)
    with col_hh:
        hh_text = st.text_area("High-Heat / Volatile Basket", value=cur_hh, height=220, key="hh_paste_box")
        st.caption(f"Live count: **{len(parse_ticker_list(hh_text))}** unique tickers")
    with col_def:
        def_text = st.text_area("Defensive Basket", value=cur_def, height=220, key="def_paste_box")
        st.caption(f"Live count: **{len(parse_ticker_list(def_text))}** unique tickers")
    notes_text = st.text_input("Notes (optional)", value=heat.get("notes", ""), placeholder="e.g., Custom AI/semis vs. staples/utilities watchlist")
    b1, b2, _ = st.columns([1.4, 1.4, 3.2])
    with b1:
        save_clicked = st.button("Save & Recalculate", type="primary", use_container_width=True)
    with b2:
        reset_clicked = st.button("Reset to Auto Screener", use_container_width=True)
    if save_clicked:
        try:
            with st.spinner("Saving custom baskets and fetching Yahoo Finance closes..."):
                payload, missing = save_manual_baskets(hh_text, def_text, notes=notes_text, force_refresh=True)
            st.cache_data.clear()
            st.session_state.rc += 1
            if missing:
                st.session_state.settings_msg = ("warning", f"Saved {len(payload['high_heat'])} High-Heat + {len(payload['defensive'])} Defensive tickers (mode='manual'). Skipped: {', '.join(missing)}.")
            else:
                st.session_state.settings_msg = ("success", f"Saved {len(payload['high_heat'])} High-Heat + {len(payload['defensive'])} Defensive tickers (mode='manual').")
            st.rerun()
        except Exception as exc:
            st.session_state.settings_msg = ("error", f"Could not save baskets: {exc}")
            st.rerun()
    if reset_clicked:
        try:
            with st.spinner("Running automatic 40+40 volatility + beta screener..."):
                compute_tpc_heat(force_refresh=True, force_rebalance=True, force_override_manual=True)
            st.cache_data.clear()
            st.session_state.rc += 1
            st.session_state.settings_msg = ("success", "Restored auto-screened 40+40 baskets (mode='auto').")
            st.rerun()
        except Exception as exc:
            st.session_state.settings_msg = ("error", f"Auto screener failed: {exc}")
            st.rerun()
