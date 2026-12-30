"""Shared plain-English briefing, trigger checklist, verdict builder, and guide data for TPC v2."""


import math


def _fmt(v, spec: str = ".1f", suffix: str = "", fallback: str = "—") -> str:
    if v is None:
        return fallback
    try:
        fv = float(v)
        if not math.isfinite(fv):
            return fallback
        return f"{fv:{spec}}{suffix}"
    except (TypeError, ValueError):
        return fallback


def build_verdict(core: dict, heat: dict) -> tuple[str, str]:
    """Return (headline, two_sentence_summary) in plain everyday English."""
    bot = core["latest_bottom"]
    top = core["latest_top"]
    mat = core["matrix_name"]
    hsig = heat["signal_name"]

    if mat == "Rebound Zone":
        head = "Rebound Zone active — elevated panic/washout conditions"
        s1 = (
            f"TPC-Bottom is {bot:.1f} ({core['latest_bottom_status']}), above the 75 threshold, "
            f"while TPC-Top is {top:.1f} ({core['latest_top_status']})."
        )
        s2 = (
            "Historically this setup favors 1–3 month rebounds (+3.47% avg 63d S&P 500), "
            "though early signals can still see short-term volatility before the final low."
        )
    elif mat == "Fragile / Caution":
        head = "Fragile / Caution — pre-drop warning zone active"
        s1 = (
            f"TPC-Top is {top:.1f} ({core['latest_top_status']}), above the 70 caution cutoff, "
            f"while TPC-Bottom is calm at {bot:.1f}."
        )
        s2 = (
            "Historically 21-day returns soften here (-0.37% avg) with higher drawdown risk, "
            "so risk management matters more than chasing breakouts."
        )
    elif mat == "Conflicted":
        head = "Conflicted signals — rare clash between panic and fragility"
        s1 = f"Both TPC-Bottom ({bot:.1f}) and TPC-Top ({top:.1f}) are elevated at the same time."
        s2 = "This never occurred together in the 2000–2026 baseline; keep position sizing cautious until one side clears."
    else:
        head = "Neutral / Trend — neither panic washout nor high pre-drop fragility"
        s1 = (
            f"TPC-Bottom sits at {bot:.1f} ({core['latest_bottom_status']}, below the 75 trigger) "
            f"and TPC-Top sits at {top:.1f} ({core['latest_top_status']}, below the 70 trigger)."
        )
        s2 = (
            f"On the auxiliary 40-vs-40 sleeve, TPC-Heat reads '{hsig}' "
            f"(High-Heat {_fmt(heat.get('hh_21d_avg'), '+.1f', '%')} vs. Defensive {_fmt(heat.get('def_21d_avg'), '+.1f', '%')} over 21 trading days)."
        )
    return head, f"{s1} {s2}"


def build_daily_briefing(core: dict, heat: dict) -> dict:
    """Deterministic, 100% live-number-driven Plain-English Daily Briefing (zero API key)."""
    bot = core["latest_bottom"]
    top = core["latest_top"]
    bd = bot - core["latest_bottom_prev"]
    td = top - core["latest_top_prev"]
    mat = core["matrix_name"]
    hsig = heat["signal_name"]

    # Identify leading pillar on each side dynamically
    prows = core["pillar_rows"]
    lead_bot = max(prows, key=lambda r: r["bot_score"] if r["bot_score"] is not None else -1)
    lead_top = max(prows, key=lambda r: r["top_score"] if r["top_score"] is not None else -1)

    intro = (
        "The Turning-Point Compass tracks six cross-asset pillars (credit, volatility, correlation, rates, breadth, "
        "and global macro) plus a live 40-vs-40 growth-vs-defensive stock basket to flag washed-out bottoms and fragile tops."
    )

    verdict = (
        f"As of the {core['latest_date']} close (S&P 500 {_fmt(core.get('latest_spx'), ',.2f')}, {_fmt(core.get('latest_spx_chg'), '+.2f', '%')}), "
        f"the market sits in {mat}. TPC-Bottom is {bot:.1f} ({core['latest_bottom_status']}, {bd:+.1f} pts vs. prior close), "
        f"led by {lead_bot['pillar']} at {_fmt(lead_bot.get('bot_score'), '.1f')}; TPC-Top is {top:.1f} ({core['latest_top_status']}, {td:+.1f} pts), "
        f"with {lead_top['pillar']} highest at {_fmt(lead_top.get('top_score'), '.1f')}."
    )

    surface = (
        f"Under the surface, TPC-Heat reads '{hsig}'. Today's 1-day pulse shows High-Heat {_fmt(heat.get('hh_1d'), '+.2f', '%')} vs. Defensive {_fmt(heat.get('def_1d'), '+.2f', '%')} "
        f"(spread {_fmt(heat.get('spread_1d'), '+.2f', '%')}; 5d ratio ROC {_fmt(heat.get('roc5'), '+.2f', '%')}). Over tactical 10d/21d windows, the ratio moved "
        f"{_fmt(heat.get('roc10'), '+.2f', '%')} / {_fmt(heat.get('roc21'), '+.2f', '%')}. Structurally, the 42d/63d ratio is {_fmt(heat.get('roc42'), '+.2f', '%')} / {_fmt(heat.get('roc63'), '+.2f', '%')}, "
        f"and High-Heat remains {_fmt(heat.get('hh_dd63'), '.2f', '%')} below its 63-day high (HH/Def ratio {_fmt(heat.get('ratio_dd63'), '.2f', '%')} off its peak)."
    )

    gap_b75 = max(0.0, 75.0 - bot)
    gap_t70 = max(0.0, 70.0 - top)
    if mat == "Rebound Zone":
        bottom_line = (
            f"Rebound watch is active. A move to Extreme (90+) is {max(0.0, 90.0 - bot):.1f} pts away; "
            f"watch whether TPC-Heat turns from selling into stabilization before leaning aggressively."
        )
    elif mat == "Fragile / Caution":
        bottom_line = (
            f"Caution is active. Keep an eye on whether TPC-Top pushes toward Extreme (85+, {max(0.0, 85.0 - top):.1f} pts away) "
            f"and whether High-Heat breaks below recent support."
        )
    else:
        bottom_line = (
            f"No extreme trigger is firing today. TPC-Bottom needs +{gap_b75:.1f} pts to enter the 75+ Rebound Zone, "
            f"while TPC-Top needs +{gap_t70:.1f} pts to trigger the 70+ Caution Zone. For TPC-Heat to shift back to a True Risk-On Rally, "
            f"42d/63d ratio momentum needs to turn positive and High-Heat needs to reclaim its peak drawdown (currently {_fmt(heat.get('hh_dd63'), '.2f', '%')})."
        )

    return {
        "intro": intro,
        "verdict": verdict,
        "surface": surface,
        "bottom_line": bottom_line,
    }


def build_trigger_checklist(core: dict, heat: dict) -> list[dict]:
    """Exact distance-to-threshold checklist rows for Overview."""
    bot = core["latest_bottom"]
    top = core["latest_top"]
    rows = []

    def _dist_row(label: str, current: float, target: float, unit: str = "pts"):
        diff = target - current
        if diff <= 0:
            return {"metric": label, "current": f"{current:.1f}", "threshold": f"≥ {target:.0f}", "status": "TRIGGERED", "distance": f"{abs(diff):.1f} {unit} past"}
        return {"metric": label, "current": f"{current:.1f}", "threshold": f"≥ {target:.0f}", "status": "Below", "distance": f"{diff:.1f} {unit} away"}

    rows.append(_dist_row("TPC-Bottom → Watch", bot, 75))
    rows.append(_dist_row("TPC-Bottom → Strong", bot, 80))
    rows.append(_dist_row("TPC-Bottom → Extreme", bot, 90))
    rows.append(_dist_row("TPC-Top → Caution", top, 65))
    rows.append(_dist_row("TPC-Top → Fragile", top, 70))
    rows.append(_dist_row("TPC-Top → Extreme", top, 85))

    # Timeframe alignment check for TPC-Heat
    signs = [
        ("1d", heat["spread_1d"]),
        ("5d", heat["roc5"]),
        ("21d", heat["roc21"]),
        ("42d", heat["roc42"]),
        ("63d", heat["roc63"]),
    ]
    pos_cnt = sum(1 for _, v in signs if v is not None and math.isfinite(float(v)) and float(v) >= 0)
    align_str = " / ".join(
        f"{k}:{'?' if (v is None or not math.isfinite(float(v))) else ('+' if float(v) >= 0 else '−')}"
        for k, v in signs
    )
    dd63_val = heat.get("hh_dd63")
    dd63_ok = dd63_val is not None and math.isfinite(float(dd63_val))
    rows.append({
        "metric": "TPC-Heat High-Heat DD63 / DD126",
        "current": f"{_fmt(dd63_val, '.1f', '%')} / {_fmt(heat.get('hh_dd126'), '.1f', '%')}",
        "threshold": "> -8.0%",
        "status": ("In Drawdown" if float(dd63_val) <= -8.0 else "Near Highs") if dd63_ok else "No Data",
        "distance": f"Ratio DD63: {_fmt(heat.get('ratio_dd63'), '.1f', '%')}",
    })
    rows.append({
        "metric": "TPC-Heat Horizon Agreement",
        "current": f"{pos_cnt}/5 positive",
        "threshold": "5/5 aligned",
        "status": "Aligned" if pos_cnt in (0, 5) else "Mixed",
        "distance": align_str,
    })
    return rows


WHAT_TO_WATCH = [
    ("TPC-Bottom crossing 75+", "Marks broad fear/washout across volatility, correlation, credit, and breadth (strongest at 90+ Extreme)."),
    ("TPC-Top crossing 70+", "Marks rising macro fragility, narrow leadership, or complacency (watch 75+ High and 85+ Extreme closely)."),
    ("TPC-Heat flipping to Confirmed Rotation", "When High-Heat turns negative across tactical + structural windows while Defensive stays flat or positive."),
    ("TPC-Heat flipping to Broad Liquidation", "When both High-Heat and Defensive fall sharply together—typically confirms systemic V-bottom stress."),
]

BOTTOM_BANDS = [
    ("0–49", "Calm", "Normal market backdrop; no washout signal."),
    ("50–69", "Elevated", "Some pullback stress building, but not yet a trough trigger."),
    ("70–79", "Watch", "Early capitulation signs; monitor closely for reversal confirmation."),
    ("80–89", "Strong", "High rebound odds across multiple pillars."),
    ("90–100", "Extreme", "Rare peak panic (3.5% of days since 2000). Avg +3.55% (21d), +6.03% (42d), +6.94% (63d) with 81.8% 63d win rate."),
]

TOP_BANDS = [
    ("0–49", "Low", "Low measured fragility; baseline favorable backdrop (+2.97% to +5.15% avg 63d in 0–50 buckets)."),
    ("50–64", "Moderate", "Mixed/late-cycle signals; baseline returns moderate (+1.01% avg 63d)."),
    ("65–74", "Caution", "Fragility rising (-0.52% avg 63d; 34.2% chance of >=-7% drop inside 63d)."),
    ("75–84", "High", "Elevated drawdown risk; defensive sizing or hedging warranted."),
    ("85–100", "Extreme", "Rare extreme fragility (15 days since 2000). Avg -7.41% over 63d (100% >=-7% drawdown rate)."),
]

MATRIX_QUADRANTS = [
    ("Rebound Zone", "Bottom >= 75, Top < 70", "1,004 days (15.1%)", "+1.42% / +3.47%", "36.7%",
     "Fear washout dominates. Nailed exact bottoms in Dec 2018, Mar 2020, Oct 2022, and Apr 2025 (-18.9%)."),
    ("Fragile / Caution", "Bottom < 75, Top >= 70", "298 days (4.5%)", "-0.37% / +0.10%", "34.6%",
     "Pre-drop fragility dominates without panic yet. Favor disciplined risk management."),
    ("Neutral / Trend", "Bottom < 75, Top < 70", "5,286 days (79.5%)", "+0.56% / +1.67%", "23.2%",
     "Normal trending or chopping market where neither extreme trigger is active."),
    ("Conflicted", "Bottom >= 75, Top >= 70", "0 days (0.0%)", "N/A", "N/A",
     "Rare tug-of-war never triggered simultaneously in 2000–2026."),
]

HEAT_REGIMES = [
    ("True Risk-On Rally", "10d/21d & 42d/63d positive near highs", "Broad speculative leadership with healthy trend."),
    ("Relief Bounce in Drawdown", "10d/21d positive, BUT 42d/63d negative or DD63 <= -8%", "Short-term rebound inside a deeper pullback."),
    ("Early Rollover", "5d/10d negative while 42d/63d still positive", "Early warning of momentum cooling."),
    ("Confirmed Rotation (Risk-Off)", "High-Heat < 0%, Defensive >= 0%", "Active defensive rotation out of high-beta names."),
    ("Broad Liquidation", "Both falling sharply together", "Systemic risk-off selling often aligning with TPC-Bottom spikes."),
]

REAL_EXAMPLES = [
    ("Sep–Nov 2008 (Early-Fire Lesson)", "TPC-Bottom hit Extreme 90+ several months BEFORE the final March 2009 solvency trough. Washout tools can fire early during deep credit/banking crises."),
    ("Dec 2018 & Oct 2022", "Classic inflation/rate-hike selloffs where TPC-Bottom surged cleanly into the final lows before multi-month rebounds."),
    ("Mar 2020 (COVID-19 Shock)", "Exogenous shocks cannot be forecast by TPC-Top beforehand, but TPC-Bottom spiked rapidly during forced liquidation right at the trough."),
    ("Apr 2025 (-18.9% Pullback)", "TPC-Bottom crossed well above 90 during the spring vol spike, marking the rebound window."),
]

CHART_CAPTIONS = {
    "controls": (
        "TradingView / Yahoo Finance Controls: Scroll-wheel (or trackpad pinch) zooms smoothly around the cursor. "
        "Click-and-drag pans left/right through history. Drag the right Y-axis to stretch/compress height, and double-click "
        "the Y-axis (or press Reset / Fit) to restore dynamic Y-axis auto-fit. All 4 charts are independent by default — "
        "flip the optional 'Link X-Axis Time' toggle ON if you want them to pan together. Fullscreen opens a framed 96vw×92vh view (Esc to close)."
    ),
    "main": (
        "S&P 500 OHLC (^GSPC): Real candlesticks (emerald up, red down). Optional B75 green arrows mark days TPC-Bottom crossed >=75; "
        "T70 amber arrows mark days TPC-Top crossed >=70. Toggle Lin / Log scale for multi-year views so percentage moves look equal."
    ),
    "heat": (
        "TPC-Heat Indexed Curves: Rebased to 100 at the start of the selected range. Red = High-Heat 40; Blue = Defensive 40. "
        "Red dropping while Blue holds or rises marks Risk-Off Rotation; both dropping together marks Broad Liquidation."
    ),
    "ratio": (
        "Daily Rotation Spread (HH - Def %): Green bars mean High-Heat outperformed Defensive that day; coral/red bars mean Defensive led."
    ),
}

PERCENTILE_EXPLAINER = (
    "A score of 85 does NOT mean an 85% probability of a crash or rebound. It means today's raw market reading is "
    "higher than 85% of all trading days over the past 2 years (504 trading days, strictly causal—never peeking into the future). "
    "Because scores normalize to a 0–100 scale, 50 is roughly average for recent conditions, 70–85 is unusually stretched, and 90+ is rare."
)

LIMITATIONS = [
    "Tops are much harder and noisier than bottoms: TPC-Bottom achieved an out-of-sample ROC-AUC of 0.886 (2017–2026), while TPC-Top achieved +0.347 63d IC and 0.586 AUC for >=-7% drops.",
    "Exogenous shocks (pandemics, sudden geopolitical events) do not leave long chart footprints before hitting markets.",
    "Pre-2007 ticker history is phased in dynamically without backfilling: 4/6 pillars run from Oct 2000, LQD/IEF joins Feb 2003, EEM Oct 2003, GLD Nov 2004, DBC Feb 2006, ^VIX3M Jul 2006, and HYG Apr 2007.",
    "Legacy ticker SQ was renamed/delisted on Yahoo Finance and is skipped gracefully during auto-screening.",
    "TPC-Local vs. TPC-Web: clicking Refresh in TPC-Local reloads live Yahoo Finance data. In TPC-Web (GitHub Pages), reloading Chrome shows the latest scheduled GitHub Actions build (weekdays ~5:00 PM EST / 6:00 PM EDT), or run it immediately in GitHub → Actions → Run workflow.",
    "Educational quantitative research tool only — not personalized financial or investment advice.",
]
