"""Shared plain-English interpretation text, verdict builder, and guide data for TPC v2."""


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
            f"(High-Heat {heat['hh_21d_avg']:+.1f}% vs. Defensive {heat['def_21d_avg']:+.1f}% over 21 trading days)."
        )
    return head, f"{s1} {s2}"


WHAT_TO_WATCH = [
    ("TPC-Bottom crossing 75+", "Marks broad fear/washout across volatility, correlation, credit, and breadth (strongest at 90+ Extreme)."),
    ("TPC-Top crossing 70+", "Marks rising macro fragility, narrow leadership, or complacency (watch 75+ High and 85+ Extreme closely)."),
    ("TPC-Heat flipping to True Rotation", "When High-Heat 40 turns negative over 21d while Defensive 40 stays flat or positive—classic stealth de-risking."),
    ("TPC-Heat flipping to Broad Liquidation", "When both High-Heat and Defensive fall together—typically confirms systemic V-bottom stress."),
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
    ("Risk-On Rally", "High-Heat >= 0% and leads Defensive", "Healthy speculative risk appetite pushing growth/AI/high-beta higher."),
    ("Defensive Lead", "Both >= 0%, Defensive > High-Heat", "Market still climbing, but investors quietly favor staples/utilities/healthcare."),
    ("True Rotation", "High-Heat < 0%, Defensive >= 0%", "Pre-drop caution: growth sold while defensive shelters hold green."),
    ("Broad Liquidation", "Both < 0%", "Systemic risk-off selling everything together—often lines up with TPC-Bottom spikes."),
]

REAL_EXAMPLES = [
    ("Sep–Nov 2008 (Early-Fire Lesson)", "TPC-Bottom hit Extreme 90+ several months BEFORE the final March 2009 solvency trough. Washout tools can fire early during deep credit/banking crises."),
    ("Dec 2018 & Oct 2022", "Classic inflation/rate-hike selloffs where TPC-Bottom surged cleanly into the final lows before multi-month rebounds."),
    ("Mar 2020 (COVID-19 Shock)", "Exogenous shocks cannot be forecast by TPC-Top beforehand, but TPC-Bottom spiked rapidly during forced liquidation right at the trough."),
    ("Apr 2025 (-18.9% Pullback)", "TPC-Bottom crossed well above 90 during the spring vol spike, marking the rebound window."),
]

CHART_CAPTIONS = {
    "main": (
        "How to read this chart: The top panel plots the S&P 500 on a log scale so a 10% move looks the same size in 2000 as in 2026. "
        "Green shaded zones mark days when TPC-Bottom >= 75 (rebound/washout watch); amber zones mark days when TPC-Top >= 70 (fragility caution). "
        "The middle panel shows both 0–100 scores with dashed trigger lines. The bottom panel shows the point-in-time sector proxy XLK / (0.5·XLP + 0.5·XLU) "
        "so we never backtest today's AI winners into the year 2000 (zero hindsight bias)."
    ),
    "heat": (
        "How to read this chart: Both baskets start at 100 on the first day of the window so you can compare percentage growth apples-to-apples. "
        "When the red line (High-Heat) drops while the blue line (Defensive) holds flat or climbs, that's 'True Rotation' (pre-drop caution). "
        "When both drop sharply together, that's 'Broad Liquidation' (systemic stress)."
    ),
    "ratio": (
        "How to read this chart: The High-Heat / Defensive ratio rises when speculative stocks outperform and falls when defensive stocks take over. "
        "Sharp 21d–42d rollovers often appear before headline index weakness shows up."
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
