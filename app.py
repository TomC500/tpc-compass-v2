"""TPC-Local v2: Modern 5-Tab Turning-Point Compass Streamlit Dashboard.

Features:
- Plain-English Daily Briefing (zero API key, 100% live data)
- Distance-to-Trigger Checklist
- 1-Day Delta Badges on TPC-Bottom, TPC-Top & every P1-P6 pillar
- TradingView Lightweight Charts v4.2.1 (via shared charts_ui.py)
- TPC-Heat Top Movers (Top 5 / Bottom 5 for 1d & 21d + DD63)
- Recent Regime Alerts Log (last 15 discrete triggers with fwd 21d/63d)
"""
import math

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from charts_ui import render_streamlit_charts_doc
from guide_content import (
    BOTTOM_BANDS,
    CHART_CAPTIONS,
    CHART_PATTERN_GUIDES,
    HEAT_REGIMES,
    INDICATOR_GUIDE,
    LIMITATIONS,
    MATRIX_QUADRANTS,
    PERCENTILE_EXPLAINER,
    PILLAR_GUIDE,
    REVIEW_CADENCE_NOTE,
    REAL_EXAMPLES,
    TOP_BANDS,
    WHAT_TO_WATCH,
    build_daily_briefing,
    build_data_health_report,
    build_trigger_checklist,
)
from indicator_core import compute_tpc_core
from pattern_examples import generate_pattern_examples
from tpc_heat import compute_tpc_heat, parse_ticker_list, save_manual_baskets

st.set_page_config(page_title="Turning-Point Compass v2", page_icon="🧭", layout="wide")

st.markdown("""
<style>
  .block-container { padding-top: 1.4rem; padding-bottom: 2.5rem; max-width: 1260px; }
  .tpc-fresh {
    background: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 12px;
    padding: 10px 14px; font-size: 13px; color: #334155; margin-bottom: 14px;
  }
  .tpc-brief {
    background: linear-gradient(135deg, #ffffff 0%, #eef2ff 100%);
    border: 1px solid #c7d2fe; border-radius: 16px;
    padding: 18px 20px; margin-bottom: 16px;
  }
  .tpc-brief h3 { margin: 0 0 6px; font-size: 18px; color: #0f172a; }
  .tpc-brief p { margin: 0 0 8px; font-size: 14px; color: #334155; line-height: 1.5; }
  .tpc-brief p:last-child { margin-bottom: 0; }
  .tpc-brief-headline { font-size: 16px; font-weight: 700; color: #0f172a; margin: 0 0 12px; line-height: 1.4; }
  .tpc-brief-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  .tpc-brief-beat { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px; }
  .tpc-brief-beat .bb-lbl { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: #475569; margin-bottom: 4px; }
  .tpc-brief-beat .bb-txt { font-size: 13.2px; color: #1e293b; line-height: 1.48; }
  .tpc-brief-beat.bb-caution { background: #fffbeb; border-color: #fde68a; }
  .tpc-brief-beat.bb-caution .bb-lbl { color: #92400e; }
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
  .mat-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .mat-cell { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px; }
  .mat-cell.active { background: #eff6ff; border: 2px solid #2563eb; }
  .pbar-row { display: grid; grid-template-columns: 100px 1fr; gap: 12px; align-items: center; padding: 8px 0; border-bottom: 1px solid #eef2f6; }
  .pbar-track { height: 11px; background: #eef2f6; border-radius: 999px; overflow: hidden; flex: 1; }
  .pbar-fill { height: 100%; border-radius: 999px; }
  .dlt { font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: 6px; white-space: nowrap; }
  .dlt-up { background: #dcfce7; color: #166534; }
  .dlt-dn { background: #fee2e2; color: #991b1b; }
  .dlt-flat { background: #e2e8f0; color: #475569; }
</style>
""", unsafe_allow_html=True)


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


def _is_num(v) -> bool:
    if v is None:
        return False
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def _fmt(v, spec: str = ".1f", suffix: str = "", fallback: str = "—") -> str:
    if not _is_num(v):
        return fallback
    return f"{float(v):{spec}}{suffix}"


def _clamp_pct(v) -> float:
    if not _is_num(v):
        return 0.0
    return min(100.0, max(0.0, float(v)))


def bar_color(side: str, val) -> str:
    if not _is_num(val):
        return "#94a3b8"
    fv = float(val)
    if side == "bottom":
        return "#16a34a" if fv < 50 else ("#d97706" if fv < 75 else "#059669")
    return "#16a34a" if fv < 50 else ("#d97706" if fv < 75 else "#dc2626")


def delta_pill(d) -> str:
    if not _is_num(d):
        return '<span class="dlt dlt-flat">—</span>'
    fv = float(d)
    if fv > 0:
        return f'<span class="dlt dlt-up">+{fv:.1f} pts</span>'
    if fv < 0:
        return f'<span class="dlt dlt-dn">{fv:.1f} pts</span>'
    return '<span class="dlt dlt-flat">0.0 pts</span>'


def render_pillar_bars_html(pillar_rows: list) -> str:
    out = []
    for p in pillar_rows:
        bs = p.get("bot_score")
        ts = p.get("top_score")
        out.append(
            f'<div class="pbar-row">'
            f'<div><b>{p.get("pillar") or "—"}</b></div>'
            f'<div>'
            f'<div style="display:flex;align-items:center;gap:8px;font-size:12px;margin:2px 0;">'
            f'<span style="width:58px;color:#059669;font-weight:700;">Bot {_fmt(bs, ".1f")}</span>'
            f'<div class="pbar-track"><div class="pbar-fill" style="width:{_clamp_pct(bs):.1f}%;background:#059669;"></div></div>'
            f'{delta_pill(p.get("bot_delta"))}'
            f'</div>'
            f'<div style="display:flex;align-items:center;gap:8px;font-size:12px;margin:2px 0;">'
            f'<span style="width:58px;color:#d97706;font-weight:700;">Top {_fmt(ts, ".1f")}</span>'
            f'<div class="pbar-track"><div class="pbar-fill" style="width:{_clamp_pct(ts):.1f}%;background:#d97706;"></div></div>'
            f'{delta_pill(p.get("top_delta"))}'
            f'</div>'
            f'</div></div>'
        )
    return "".join(out)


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
    st.caption("TradingView-style charts · daily briefing · 3-speed rotation · plain-English guide")
with h2:
    st.write("")
    if st.button("Refresh Latest Data", type="primary", use_container_width=True):
        st.session_state.rc += 1
        st.cache_data.clear()
        st.rerun()

core, heat = load_all(st.session_state.rc)
brief = build_daily_briefing(core, heat)
health = build_data_health_report(core, heat)
dh_pill_bg = {"ok": "#dcfce7;color:#166534;border:1px solid #bbf7d0", "warn": "#fef3c7;color:#92400e;border:1px solid #fde68a", "bad": "#fee2e2;color:#991b1b;border:1px solid #fecaca"}.get(health["overall_level"], "#fef3c7;color:#92400e")
dh_pill_txt = (
    f"Data Health: {health['overall_status']}"
    if health["issue_count"] == 0
    else f"Data Health: {health['overall_status']} ({health['issue_count']} {'item' if health['issue_count'] == 1 else 'items'})"
)
checklist = build_trigger_checklist(core, heat)

st.markdown(
    f"""<div class="tpc-fresh">
    <b>Data Freshness:</b> Latest Market Close: <b>{core['latest_date']}</b> (S&amp;P 500 <b>{_fmt(core.get('latest_spx'), ',.2f')}</b>, {_fmt(core.get('latest_spx_chg'), '+.2f', '%')}) &nbsp;·&nbsp;
    Fetched: <b>{core['fetched_at_et']}</b> ({core['fetched_at_utc']}) &nbsp;·&nbsp;
    Active Pillars: <b>{core['latest_active']} / 6</b> &nbsp;·&nbsp;
    Basket Mode: <b>{heat['mode'].upper()}</b> ({heat['hh_count']} vs {heat['def_count']})
    &nbsp;<span style="display:inline-block;border-radius:999px;padding:2px 9px;font-size:11.5px;font-weight:700;background:{dh_pill_bg};">{dh_pill_txt}</span><br>
    <span style="color:#475569;font-size:12px;">In <b>TPC-Local</b>, clicking <i>Refresh Latest Data</i> clears the 15-min cache and re-fetches live from Yahoo Finance. In <b>TPC-Web (GitHub Pages)</b>, refreshing Chrome shows the latest scheduled build (weekdays at 2:17 PM PCT and 3:37 PM PCT; 4:17/5:37 PM EST in winter, 5:17/6:37 PM EDT in summer) — or click Run workflow in GitHub Actions.</span>
    </div>""",
    unsafe_allow_html=True,
)

dh_tab_label = f"Data Health ({health['issue_count']})" if health["issue_count"] > 0 else "Data Health"
tab_ov, tab_ch, tab_pi, tab_gu, tab_st, tab_dh = st.tabs([
    "Overview",
    "Charts",
    "Pillars & Indicators",
    "Full Guide & How to Interpret",
    "Settings (Edit 40/40 Lists)",
    dh_tab_label,
])

# ------------------------------------------------------------------ TAB 1: OVERVIEW
with tab_ov:
    st.markdown(
        f"""<div class="tpc-brief">
          <h3>Plain-English Daily Briefing</h3>
          <div class="tpc-brief-headline">{brief['headline']}</div>
          <div class="tpc-brief-grid">
            <div class="tpc-brief-beat">
              <div class="bb-lbl">What&#x27;s Actually Happening</div>
              <div class="bb-txt">{brief['happening']}</div>
            </div>
            <div class="tpc-brief-beat">
              <div class="bb-lbl">Sensible Posture</div>
              <div class="bb-txt">{brief['posture']}</div>
            </div>
            <div class="tpc-brief-beat bb-caution">
              <div class="bb-lbl">Key Caution</div>
              <div class="bb-txt">{brief['caution']}</div>
            </div>
          </div>
        </div>""",
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        bval = core.get("latest_bottom")
        bprev = core.get("latest_bottom_prev")
        bdlt = (float(bval) - float(bprev)) if (_is_num(bval) and _is_num(bprev)) else None
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">TPC-Bottom (Rebound)</div>
              <div class="tpc-val">{_fmt(bval, '.1f')} {delta_pill(bdlt)}</div>
              <span class="tpc-badge {badge_cls(core['latest_bottom_status'])}">{core['latest_bottom_status']}</span>
              <div class="tpc-bar"><div style="width:{_clamp_pct(bval):.1f}%;background:{bar_color('bottom',bval)};"></div></div>
              <div class="tpc-sub">Prior: <b>{_fmt(bprev, '.1f')}</b> · Trigger &ge; 75<br>Higher = stronger rebound setup</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k2:
        tval = core.get("latest_top")
        tprev = core.get("latest_top_prev")
        tdlt = (float(tval) - float(tprev)) if (_is_num(tval) and _is_num(tprev)) else None
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">TPC-Top (Fragility)</div>
              <div class="tpc-val">{_fmt(tval, '.1f')} {delta_pill(tdlt)}</div>
              <span class="tpc-badge {badge_cls(core['latest_top_status'])}">{core['latest_top_status']}</span>
              <div class="tpc-bar"><div style="width:{_clamp_pct(tval):.1f}%;background:{bar_color('top',tval)};"></div></div>
              <div class="tpc-sub">Prior: <b>{_fmt(tprev, '.1f')}</b> · Trigger &ge; 70<br>Higher = more fragility / caution</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">2×2 Market Mood Matrix</div>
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
              <span class="tpc-badge {badge_cls(hs)}" title="Where today's HH/Def ratio level sits vs. the past 2 years — not the 3-month pullback">2Y Ratio Rank: {_fmt(heat.get('risk_off_pct'), '.1f')}/100</span>
              <div class="tpc-bar"><div style="width:{_clamp_pct(heat.get('risk_off_pct')):.1f}%;background:#0284c7;"></div></div>
              <div class="tpc-sub">3M Drop: HH <b>{_fmt(heat.get('hh_dd63'), '.1f', '%')}</b> · HH/Def <b>{_fmt(heat.get('ratio_dd63'), '.1f', '%')}</b><br>Rank compares today's ratio level vs. past 2 yrs</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.subheader("Distance-to-Trigger Checklist")
    st.caption("“Below” means the alarm has not fired yet — use these distances to plan gradual, staged adjustments rather than all-or-nothing bets.")
    st.dataframe(pd.DataFrame(checklist), use_container_width=True, hide_index=True)

    st.subheader("TPC-Heat 3-Speed Rotation & Drawdown From Peak")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">Daily Pulse (1d / 5d)</div>
              <div class="tpc-val-sm">1d Gap (HH − Def): {_fmt(heat.get('spread_1d'), '+.2f', '%')}</div>
              <div class="tpc-sub">
                <b>1d Move:</b> HH {_fmt(heat.get('hh_1d'), '+.2f', '%')} vs Def {_fmt(heat.get('def_1d'), '+.2f', '%')}<br>
                <b>5d Move:</b> HH {_fmt(heat.get('hh_5d'), '+.2f', '%')} vs Def {_fmt(heat.get('def_5d'), '+.2f', '%')} · HH vs. Def Trend <b>{_fmt(heat.get('roc5'), '+.2f', '%')}</b><br>
                <b>% of Safe Stocks Beating High-Heat Today:</b> <b>{_fmt(heat.get('breadth_def_1d'), '.1f', '%')}</b> · Safe &gt; 0% <b>{_fmt(heat.get('breadth_def_pos_1d'), '.1f', '%')}</b>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">Tactical (10d / 21d)</div>
              <div class="tpc-val-sm">HH vs. Def Trend (1M): {_fmt(heat.get('roc21'), '+.2f', '%')}</div>
              <div class="tpc-sub">
                <b>10d Move:</b> HH {_fmt(heat.get('hh_10d'), '+.2f', '%')} vs Def {_fmt(heat.get('def_10d'), '+.2f', '%')} · Trend <b>{_fmt(heat.get('roc10'), '+.2f', '%')}</b><br>
                <b>21d Avg:</b> HH {_fmt(heat.get('hh_21d_avg'), '+.2f', '%')} vs Def {_fmt(heat.get('def_21d_avg'), '+.2f', '%')}<br>
                <b>Safe Beating HH:</b> 10d <b>{_fmt(heat.get('breadth_def_10d'), '.1f', '%')}</b> · 21d <b>{_fmt(heat.get('breadth_def_21'), '.1f', '%')}</b>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            f"""<div class="tpc-card">
              <div class="tpc-lbl">Structural (42d / 63d + Pullback)</div>
              <div class="tpc-val-sm">HH vs. Def Trend (3M): {_fmt(heat.get('roc63'), '+.2f', '%')}</div>
              <div class="tpc-sub">
                <b>42d Trend:</b> <b>{_fmt(heat.get('roc42'), '+.2f', '%')}</b> · Safe Beating HH <b>{_fmt(heat.get('breadth_def_42'), '.1f', '%')}</b><br>
                <b>Drop From 3-Month High:</b> HH <b>{_fmt(heat.get('hh_dd63'), '.2f', '%')}</b> · HH/Def <b>{_fmt(heat.get('ratio_dd63'), '.2f', '%')}</b><br>
                <b>Drop From 6-Month High:</b> HH <b>{_fmt(heat.get('hh_dd126'), '.2f', '%')}</b> · HH/Def <b>{_fmt(heat.get('ratio_dd126'), '.2f', '%')}</b>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )
    st.caption("**What to take away:** Compare the 1d/5d pulse on the left with the 3-month trend on the right. A green day inside a negative 3-month trend is usually a short bounce, not a full trend change.")

    st.subheader("2×2 Market Mood Matrix & Recent Signal Triggers (Last 15)")
    left, right = st.columns([1.05, 1.35])
    with left:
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
        st.caption("**Note:** The Matrix only flips at the official trigger lines (Bottom ≥ 75, Top ≥ 70). Scores in **Watch** (70–74.9) or **Caution** (65–69.9) stay inside Neutral / Trend as an early heads-up.")
        st.markdown("#### What to Watch Next")
        for w in WHAT_TO_WATCH:
            st.markdown(f"- {w}")
    with right:
        st.caption("**Fwd 21d / 63d:** How the S&P 500 actually moved 1 and 3 months later.")
        st.dataframe(pd.DataFrame(core["recent_alerts"]), use_container_width=True, hide_index=True, height=280)

# ------------------------------------------------------------------ TAB 2: CHARTS (TradingView LWC v4)
with tab_ch:
    components.html(render_streamlit_charts_doc(core, heat), height=1500, scrolling=False)

    st.subheader("Chart 2 Visual Pattern Library — 6 Real Historical Examples")
    st.caption("Generated directly from our real 2000–2026 dataset. Click any card below to inspect the annotated chart and plain-English takeaway.")
    pat_examples = generate_pattern_examples(core["df"])
    pcols = st.columns(3)
    for idx, ex in enumerate(pat_examples):
        with pcols[idx % 3]:
            with st.expander(f"{ex['title']} ({ex['badge']})", expanded=False):
                st.image(ex["png_bytes"], use_container_width=True)
                st.caption(f"Real window: **{ex['dates']}**")
                st.write(ex["takeaway"])

    st.subheader("How to Read All 4 Charts — Patterns, Crossovers & Traps")
    g1, g2 = st.columns(2)
    with g1:
        st.markdown("**Chart 1: S&P 500 OHLC Candlesticks**")
        for t, d in CHART_PATTERN_GUIDES["chart1"]:
            st.markdown(f"- **{t}:** {d}")
        st.markdown("**Chart 3: TPC-Heat 40-vs-40 Indexed Curves**")
        for t, d in CHART_PATTERN_GUIDES["chart3"]:
            st.markdown(f"- **{t}:** {d}")
    with g2:
        st.markdown("**Chart 2: TPC-Bottom & TPC-Top Signal Scores**")
        for t, d in CHART_PATTERN_GUIDES["chart2"]:
            st.markdown(f"- **{t}:** {d}")
        st.markdown("**Chart 4: Daily Rotation Spread (HH − Def %)**")
        for t, d in CHART_PATTERN_GUIDES["chart4"]:
            st.markdown(f"- **{t}:** {d}")

# ------------------------------------------------------------------ TAB 3: PILLARS & INDICATORS
with tab_pi:
    st.subheader("Live 6-Pillar Dual Reading (with 1-Day Delta Badges)")
    st.markdown(render_pillar_bars_html(core["pillar_rows"]), unsafe_allow_html=True)
    p_df = pd.DataFrame(core["pillar_rows"])
    st.dataframe(p_df[["pillar", "bot_wt", "bot_score", "bot_delta", "bot_status", "top_wt", "top_score", "top_delta", "top_status", "description"]], use_container_width=True, hide_index=True)

    st.caption("Displayed % weights are rounded to the nearest whole number (TPC-Top exact weights total 1.001 and auto-normalize to 100%).")
    with st.expander("Pillar Deep-Dives: What It Measures / Why Weighted / High vs. Low / Blind Spot", expanded=False):
        for pr in core["pillar_rows"]:
            pname = pr.get("pillar", "—")
            pg = PILLAR_GUIDE.get(pname, {})
            bg = pg.get("bottom", {})
            tg = pg.get("top", {})
            st.markdown(f"#### {pname} — Bot {_fmt(pr.get('bot_score'), '.1f')} ({pr.get('bot_wt', '—')}) | Top {_fmt(pr.get('top_score'), '.1f')} ({pr.get('top_wt', '—')})")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**TPC-Bottom ({pr.get('bot_wt', '—')} wt)**\n- **What it measures:** {bg.get('what', '—')}\n- **Why this weight:** {bg.get('weight_why', '—')}\n- **High vs. Low:** {bg.get('high_low', '—')}\n- **Blind spot:** {bg.get('blind_spot', '—')}")
            with c2:
                st.markdown(f"**TPC-Top ({pr.get('top_wt', '—')} wt)**\n- **What it measures:** {tg.get('what', '—')}\n- **Why this weight:** {tg.get('weight_why', '—')}\n- **High vs. Low:** {tg.get('high_low', '—')}\n- **Blind spot:** {tg.get('blind_spot', '—')}")

    st.subheader("TPC-Heat Top Movers (Top 5 Gainers & Bottom 5 Losers)")
    st.caption("Check whether drops are concentrated in 1–2 headline stocks or spread across the whole basket.")
    mv = heat["movers"]
    m1, m2 = st.columns(2)
    with m1:
        st.markdown("**High-Heat 40 — 1d Gainers / Losers**")
        st.dataframe(pd.DataFrame(mv["high_heat"]["top_1d"] + mv["high_heat"]["bot_1d"]), use_container_width=True, hide_index=True)
        st.markdown("**High-Heat 40 — 21d Gainers / Losers**")
        st.dataframe(pd.DataFrame(mv["high_heat"]["top_21d"] + mv["high_heat"]["bot_21d"]), use_container_width=True, hide_index=True)
    with m2:
        st.markdown("**Defensive 40 — 1d Gainers / Losers**")
        st.dataframe(pd.DataFrame(mv["defensive"]["top_1d"] + mv["defensive"]["bot_1d"]), use_container_width=True, hide_index=True)
        st.markdown("**Defensive 40 — 21d Gainers / Losers**")
        st.dataframe(pd.DataFrame(mv["defensive"]["top_21d"] + mv["defensive"]["bot_21d"]), use_container_width=True, hide_index=True)

    st.subheader("All 32 Market Signals (20 Bottom + 12 Top)")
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

    with st.expander(f"Indicator Deep-Dive Cards ({len(idf)} matching shown)", expanded=False):
        for _, ir in idf.iterrows():
            side = str(ir.get("side", ""))
            name = str(ir.get("indicator", ""))
            ig = INDICATOR_GUIDE.get((side, name), {})
            st.markdown(
                f"**{name}** · `{side}` · `{ir.get('pillar', '')}` · `{ir.get('tickers', '')}` · Score **{_fmt(ir.get('score'), '.1f')}** ({ir.get('status', 'No Data')})\n"
                f"- **What it measures:** {ig.get('what', ir.get('meaning', '—'))}\n"
                f"- **Why it was chosen:** {ig.get('why', '—')}\n"
                f"- **How to read High vs. Low:** {ig.get('high_low', '—')}\n"
                f"- **Blind spot / limitation:** {ig.get('blind_spot', '—')}"
            )
            st.divider()

# ------------------------------------------------------------------ TAB 4: FULL GUIDE
with tab_gu:
    st.subheader("How to Use the Interactive Charts")
    st.success(CHART_CAPTIONS["controls"])
    st.subheader("What Does a 0–100 Percentile Score Actually Mean?")
    st.info(PERCENTILE_EXPLAINER)
    def _render_band_table(rows):
        trs = "".join(
            f'<tr><td style="font-weight:700;white-space:nowrap;">{sc}</td>'
            f'<td><span class="tpc-badge {badge_cls(st_lbl)}">{st_lbl}</span></td>'
            f'<td>{desc}</td>'
            f'<td style="color:#475569;font-size:12px;">{hist}</td></tr>'
            for sc, st_lbl, desc, hist in rows
        )
        return (
            '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:13px;">'
            '<thead><tr style="border-bottom:1px solid #cbd5e1;text-align:left;color:#64748b;font-size:11.5px;text-transform:uppercase;">'
            '<th style="padding:7px 8px;">Score</th><th style="padding:7px 8px;">Status</th>'
            '<th style="padding:7px 8px;">What It Feels Like &amp; How to Use It</th>'
            '<th style="padding:7px 8px;">History Since 2000</th></tr></thead>'
            f'<tbody>{trs}</tbody></table></div>'
        )

    g1, g2 = st.columns(2)
    with g1:
        st.markdown("### TPC-Bottom Bands (Selling Panic & Rebound Setup)")
        st.markdown(_render_band_table(BOTTOM_BANDS), unsafe_allow_html=True)
    with g2:
        st.markdown("### TPC-Top Bands (Pre-Drop Fragility & Caution)")
        st.markdown(_render_band_table(TOP_BANDS), unsafe_allow_html=True)
    st.markdown("### 2×2 Market Mood Matrix (2000–2026)")
    st.dataframe(pd.DataFrame(MATRIX_QUADRANTS, columns=["Quadrant", "Cutoffs", "Frequency", "Avg 21d / 63d", "P(dd <= -7%)", "Notes"]), use_container_width=True, hide_index=True)
    st.markdown("### TPC-Heat Regimes (3-Speed Rotation)")
    st.dataframe(pd.DataFrame(HEAT_REGIMES, columns=["Regime", "Rule", "What It Means"]), use_container_width=True, hide_index=True)
    st.markdown("### Real-World Historical Examples")
    for title, desc in REAL_EXAMPLES:
        st.markdown(f"- **{title}:** {desc}")
    st.markdown("### The 6 Pillars (P1–P6) — 4-Part Guide")
    for row in core["pillar_rows"]:
        pname = row.get("pillar", "—")
        pg = PILLAR_GUIDE.get(pname, {})
        bg = pg.get("bottom", {})
        tg = pg.get("top", {})
        with st.expander(f"{pname} (Bottom {row.get('bot_wt', '—')}, Top {row.get('top_wt', '—')})", expanded=False):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**TPC-Bottom**\n- **What it measures:** {bg.get('what', '—')}\n- **Why this weight:** {bg.get('weight_why', '—')}\n- **High vs. Low:** {bg.get('high_low', '—')}\n- **Blind spot:** {bg.get('blind_spot', '—')}")
            with c2:
                st.markdown(f"**TPC-Top**\n- **What it measures:** {tg.get('what', '—')}\n- **Why this weight:** {tg.get('weight_why', '—')}\n- **High vs. Low:** {tg.get('high_low', '—')}\n- **Blind spot:** {tg.get('blind_spot', '—')}")
    st.markdown("### How to Review & Upgrade Indicators Safely")
    st.warning(REVIEW_CADENCE_NOTE)
    st.markdown("### Honest Limitations & Refresh Behavior")
    for lim in LIMITATIONS:
        st.markdown(f"- {lim}")

# ------------------------------------------------------------------ TAB 5: SETTINGS
with tab_st:
    st.subheader("Edit High-Heat & Defensive Stock Lists")
    st.caption("Saves directly to local `baskets.json` with `mode: manual` so monthly auto-rebalancing will not overwrite your lists.")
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

# ------------------------------------------------------------------ TAB 6: DATA HEALTH
with tab_dh:
    st.subheader("Today's Data Health Summary")
    if health["overall_level"] == "ok":
        st.success(f"**{health['overall_status']}** — {health['summary']}")
    elif health["overall_level"] == "warn":
        st.warning(f"**{health['overall_status']}** — {health['summary']}")
    else:
        st.error(f"**{health['overall_status']}** — {health['summary']}")

    st.subheader(f"Plain-English Issue & Recovery Notes ({health['issue_count']})")
    st.caption("100% deterministic checks — zero API keys or AI guessing. Every note explains what happened, which indicators are affected, how to interpret it, and what to do.")
    if health["issues"]:
        for iss in health["issues"]:
            with st.container(border=True):
                st.markdown(f"**[{iss['badge']}] {iss['title']}**")
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown(f"**What Happened:** {iss['what_happened']}")
                    st.markdown(f"**How to Interpret It:** {iss['interpret']}")
                with c2:
                    st.markdown(f"**How It Affects the Indicator:** {iss['affects']}")
                    st.markdown(f"**What to Do:** {iss['action']}")
    else:
        st.info("No missing, delayed, skipped, or fallback datapoints today. Every core ticker, all 6 pillars, and both TPC-Heat baskets loaded cleanly.")

    st.subheader("Quick Data Coverage Checklist")
    st.dataframe(
        pd.DataFrame(health["checklist"])[["item", "coverage", "status", "note"]],
        use_container_width=True,
        hide_index=True,
    )
