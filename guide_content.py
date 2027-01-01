"""Shared plain-English briefing, trigger checklist, 4-part pillar & indicator guides, and review cadence for TPC v2."""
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
        head = "Rebound Zone active — elevated panic/heavy selloff conditions"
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
        head = "Neutral / Trend — neither panic heavy selloff nor high pre-drop fragility"
        s1 = (
            f"TPC-Bottom sits at {bot:.1f} ({core['latest_bottom_status']}, below the 75 trigger) "
            f"and TPC-Top sits at {top:.1f} ({core['latest_top_status']}, below the 70 trigger)."
        )
        s2 = (
            f"On the auxiliary 40-vs-40 sleeve, TPC-Heat reads '{hsig}' "
            f"(High-Heat {_fmt(heat.get('hh_21d_avg'), '+.1f', '%')} vs. Defensive {_fmt(heat.get('def_21d_avg'), '+.1f', '%')} over 21 trading days)."
        )
    return head, f"{s1} {s2}"


PILLAR_PLAIN_GLOSS = {
    "P1_Credit": "corporate bond stress",
    "P2_Vol": "stock market fear (volatility)",
    "P3_Corr": "sectors moving together in lockstep",
    "P4_Rates": "bond yield & Treasury swings",
    "P5_Breadth": "how many sectors are weakening",
    "P6_Cross": "global macro proxies (dollar, gold, commodities, EM)",
}

def build_daily_briefing(core: dict, heat: dict) -> dict:
    """Redesigned 4-beat Plain-English Daily Briefing (zero API key, pre-trigger aware)."""
    mat = core.get("matrix_name", "Neutral / Trend")
    hsig = heat.get("signal_name", "")
    prows = core.get("pillar_rows") or []

    b_score = core.get("latest_bottom")
    t_score = core.get("latest_top")
    spx_chg = core.get("latest_spx_chg")
    b_val = float(b_score) if b_score is not None else 0.0
    t_val = float(t_score) if t_score is not None else 0.0
    chg_val = float(spx_chg) if spx_chg is not None else 0.0

    def _p_gloss(row):
        return PILLAR_PLAIN_GLOSS.get(row.get("key", ""), row.get("pillar", "market stress"))

    def _p_fmt(row, side):
        sc = row.get("bot_score") if side == "bot" else row.get("top_score")
        st = row.get("bot_status") if side == "bot" else row.get("top_status")
        d = row.get("bot_delta") if side == "bot" else row.get("top_delta")
        sc_s = f"{float(sc):.1f}" if sc is not None else "—"
        d_s = f", {float(d):+.1f} today" if d is not None else ""
        return f"{_p_gloss(row)} ({row.get('pillar', '—')}, {sc_s} {st}{d_s})"

    lead_bot = max(prows, key=lambda r: r["bot_score"] if r.get("bot_score") is not None else -1) if prows else {"key": "", "pillar": "—", "bot_score": None, "bot_status": "—", "bot_delta": None}
    lead_top = max(prows, key=lambda r: r["top_score"] if r.get("top_score") is not None else -1) if prows else {"key": "", "pillar": "—", "top_score": None, "top_status": "—", "top_delta": None}

    big_movers_bot = [
        r for r in prows
        if r.get("key") != lead_bot.get("key")
        and r.get("bot_delta") is not None
        and abs(float(r["bot_delta"])) >= 8.0
    ]
    big_movers_bot.sort(key=lambda r: abs(float(r["bot_delta"])), reverse=True)
    mover_note = ""
    if big_movers_bot:
        m = big_movers_bot[0]
        verb = "jumped" if float(m["bot_delta"]) > 0 else "dropped"
        sc_m = f"{float(m['bot_score']):.1f}" if m.get("bot_score") is not None else "—"
        extra = ""
        if len(big_movers_bot) >= 2:
            m2 = big_movers_bot[1]
            v2 = "jumped" if float(m2["bot_delta"]) > 0 else "dropped"
            sc_m2 = f"{float(m2['bot_score']):.1f}" if m2.get("bot_score") is not None else "—"
            extra = f" and {_p_gloss(m2)} ({m2['pillar']}) {v2} {float(m2['bot_delta']):+.1f} to {sc_m2}"
        mover_note = f" Big shift: {_p_gloss(m)} ({m['pillar']}) {verb} {float(m['bot_delta']):+.1f} to {sc_m}{extra}."

    bot_desc = _p_fmt(lead_bot, "bot")
    top_desc = _p_fmt(lead_top, "top")

    hs_lower = (hsig or "").lower()
    if "relief bounce" in hs_lower:
        heat_story = "a short-term bounce inside a deeper pullback for High-Heat stocks (AI/Tech/high-beta)"
        heat_caution = "Avoid assuming a short bounce in high-beta stocks means the bigger pullback is over until longer-term leadership turns back up."
    elif "confirmed rotation" in hs_lower:
        heat_story = "active money rotating out of High-Heat stocks and into safer defensive names"
        heat_caution = "Avoid chasing beaten-down high-beta bounces while safe sectors keep outperforming."
    elif ("broad liquidation" in hs_lower) or ("broad selloff" in hs_lower):
        heat_story = "both High-Heat and safer stocks falling hard together (broad market selling)"
        heat_caution = "Avoid knee-jerk all-in or panic-sell decisions while everything is moving down in lockstep."
    elif "early rollover" in hs_lower:
        heat_story = "early cooling in High-Heat momentum even though longer-term trends are still positive"
        heat_caution = "Avoid ignoring early momentum cracks just because the headline S&P 500 looks calm."
    elif "true risk-on" in hs_lower:
        heat_story = "healthy, broad leadership with High-Heat stocks trending higher near recent highs"
        heat_caution = "Avoid over-hedging a healthy trend without warning signals turning on."
    else:
        heat_story = "mixed, tug-of-war action between High-Heat and safer defensive stocks"
        heat_caution = "Avoid over-reading a single choppy day between growth and defensive stocks."

    bot_watch = 70.0 <= b_val < 75.0
    top_caution = 65.0 <= t_val < 70.0

    if mat == "Rebound Zone":
        headline = "Broad panic selling is firing — rebound watch is officially active."
        happening = (
            f"Rebound pressure is elevated, led by {bot_desc}, while pre-drop fragility remains below trigger (top driver: {top_desc})."
            f"{mover_note} Beneath the surface, High-Heat vs. safe stocks show {heat_story}."
        )
        posture = "Favor gradual, staged buying or patient rebalancing rather than trying to nail one exact bottom day."
        caution = "Remember 2008: rebound alarms can fire months early during deep bank-crisis slides. Never go all-in on the very first spike."
    elif mat == "Fragile / Caution":
        headline = "Underlying cracks are building — time for caution, not chasing."
        happening = (
            f"Pre-drop fragility is elevated, led by {top_desc}, while broad panic remains contained (rebound driver: {bot_desc})."
            f"{mover_note} Beneath the surface, High-Heat vs. safe stocks show {heat_story}."
        )
        posture = "Favor tighter risk controls, trimming stretched winners, and keeping spare cash ready instead of chasing breakouts."
        caution = "Top signals are noisier than bottom signals — markets can stay fragile for weeks before dropping, so adjust calmly rather than dumping everything."
    elif mat == "Conflicted":
        headline = "Rare tug-of-war: panic and fragility alarms are both ringing."
        happening = (
            f"Rebound pressure ({bot_desc}) and pre-drop fragility ({top_desc}) are elevated at the same time — "
            f"a choppy setup rarely seen since 2000.{mover_note} Beneath the surface, stocks show {heat_story}."
        )
        posture = "Keep position sizes smaller and stay disciplined until one side clearly fades."
        caution = "Avoid treating mixed, whipsawing signals as a clear green light in either direction."
    elif bot_watch:
        headline = "Stress is heating up — rebound watch is nearing the trigger line, though no official alarm has fired yet."
        happening = (
            f"TPC-Bottom is in Watch territory just under the 75 trigger: rebound pressure is led by {bot_desc}. "
            f"On the fragility side, pre-drop caution is led by {top_desc}.{mover_note} "
            f"Under the surface, High-Heat vs. safe stocks show {heat_story}."
        )
        posture = "Stay alert and review your buying checklist — prepare staged entries in case stress crosses 75, without jumping in early."
        caution = heat_caution
    elif top_caution:
        headline = "Early cracks are showing — fragility watch is warming up, though no official caution alarm has fired yet."
        happening = (
            f"TPC-Top is in Caution territory just under the 70 trigger: pre-drop fragility is led by {top_desc}. "
            f"On the rebound side, selling stress is led by {bot_desc}.{mover_note} "
            f"Under the surface, High-Heat vs. safe stocks show {heat_story}."
        )
        posture = "Stay selective on new buys and check risk levels on stretched holdings while watching whether fragility crosses 70."
        caution = heat_caution
    elif chg_val <= -0.75:
        headline = f"Red day on the index ({chg_val:+.2f}%) — stress is picking up, though neither official alarm has fired yet."
        happening = (
            f"Today's drop lifted selling pressure without crossing the 75 rebound or 70 fragility trigger: "
            f"rebound pressure is led by {bot_desc}, and pre-drop fragility is led by {top_desc}.{mover_note} "
            f"Under the surface, High-Heat vs. safe stocks show {heat_story}."
        )
        posture = "Stick with your normal plan for now — wait to see whether today's pullback builds into a real Watch/Trigger setup."
        caution = heat_caution
    else:
        headline = "Calm index, choppy leadership — no urgent buy or sell alarm yet."
        happening = (
            f"Neither the rebound alarm (≥75) nor the fragility alarm (≥70) is active right now: "
            f"rebound pressure is led by {bot_desc}, and pre-drop fragility is led by {top_desc}.{mover_note} "
            f"Under the surface, High-Heat vs. safe stocks show {heat_story}."
        )
        posture = "Stick with your normal, steady plan. Watch for clear trend breaks before making major portfolio shifts."
        caution = heat_caution

    return {
        "headline": headline,
        "happening": happening,
        "posture": posture,
        "caution": caution,
        # Keep backward-compatible keys mapped cleanly
        "intro": headline,
        "verdict": happening,
        "surface": posture,
        "bottom_line": caution,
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


# ------------------------------------------------------------------ 4-PART PILLAR GUIDES
PILLAR_GUIDE = {
    "P1 Credit": {
        "bottom": {
            "what": "Watches whether corporate bonds — especially riskier high-yield 'junk' bonds (HYG) and investment-grade bonds (LQD) — are under heavy forced selling compared with safe US Treasuries (IEF) or stocks (SPY).",
            "weight_why": "19% weight (#3 of 6). In our saved 240-indicator test (pillars_summary.json), Credit's top 25 indicators averaged score 59.8, OOS IC +0.0892, OOS V-bottom AUC 0.696, and the highest V-bottom lift of any pillar at 4.18× (+1.84% avg 21d return, 67.7% hit rate).",
            "high_low": "High (75–100) means credit stress is stretched and starting to exhaust — historically strong rebound fuel. Low (0–40) means bond markets are calm with no panic heavy selloff.",
            "blind_spot": "HYG didn't launch until April 2007 (LQD/IEF started Feb 2003). In slow bank-crisis slides like 2008, credit can stay deeply stressed for months before stocks finally bottom.",
        },
        "top": {
            "what": "Checks for a quiet disagreement ('negative divergence') where the S&P 500 stays near recent highs while corporate bonds (HYG and LQD/IEF) quietly slip lower.",
            "weight_why": "12.7% weight (#6 of 6). In our saved two-sided backtest (two_sided_summary.json), its two selected indicators scored 41.1 and 27.4 — strong OOS 63d ICs (+0.241 and +0.146), but weak ≥-7% drop AUCs (0.443 and 0.421), keeping its weight lowest.",
            "high_low": "High (70–100) means stocks are running ahead of weaker credit markets. Low (0–40) means bond investors are confirming the equity uptrend.",
            "blind_spot": "Stock buyers often ignore mild credit cracks for months before a pullback starts, and Fed liquidity programs can artificially stabilize bond ETFs.",
        },
    },
    "P2 Vol": {
        "bottom": {
            "what": "Measures investor fear and price turbulence using the VIX ('fear gauge'), short-term vs. 3-month VIX pricing (^VIX / ^VIX3M), and how violently the S&P 500 (SPY) has actually swung.",
            "weight_why": "24% weight (#2 of 6). In pillars_summary.json, Volatility's top 25 indicators averaged score 62.9, OOS IC +0.1049, and the #1 highest average OOS V-bottom AUC across all six pillars at 0.7681 (3.32× V-lift, 66.9% 21d hit rate).",
            "high_low": "High (75–100) means fear is extreme and near-term insurance is expensive relative to 3-month insurance — classic heavy panic selling territory. Low (0–40) means calm, orderly trading.",
            "blind_spot": "Volatility spikes happen fast and can stay high through multi-week crashes (like Mar 2020 or Oct 2008). ^VIX3M only launched in July 2006.",
        },
        "top": {
            "what": "Flips volatility upside down to spot 'complacency' — times when VIX is unusually quiet and short-term protection is dirt-cheap compared with 3-month protection (^VIX3M / ^VIX).",
            "weight_why": "12.8% weight (#5 of 6). In two_sided_summary.json, its two selected indicators scored 35.3 and 33.7 with solid 63d OOS ICs (+0.236 and +0.187), though lower ≥-7% drop AUCs (0.452 and 0.399) because quiet markets can stay quiet for long stretches.",
            "high_low": "High (70–100) means investors have stopped hedging and are exposed to any surprise shock. Low (0–40) means markets already carry healthy caution.",
            "blind_spot": "Low volatility is a poor standalone timing tool — bull markets regularly grind higher for quarters while VIX sits in the low teens.",
        },
    },
    "P3 Corr": {
        "bottom": {
            "what": "Tracks whether all 9 major US market sectors (Tech, Banks, Energy, Healthcare, etc.) are crashing together in lockstep panic instead of moving on their own company news.",
            "weight_why": "28% weight (#1 of 6). In pillars_summary.json, Dispersion & Correlation ranked #1 overall: top 25 average score 74.9, #1 OOS IC at +0.1754, OOS AUC 0.7302, +2.01% avg 21d return, and #1 hit rate at 71.9%.",
            "high_low": "High (75–100) means 'sell everything' liquidation is dominating — historically the strongest single clue that forced selling is near exhaustion. Low (0–40) means normal stock-picking.",
            "blind_spot": "Only tracks 9 broad SPDR sectors (not individual stocks), so single-theme meltdowns (like narrow Tech pullbacks) can stay muted here even when growth stocks drop hard.",
        },
        "top": {
            "what": "Watches the opposite extreme: unusually LOW sector correlation where sectors drift apart calmly and investors feel overly confident picking winners.",
            "weight_why": "15.0% weight (#4 of 6). In two_sided_summary.json, its two selected indicators scored 48.3 and 32.6 — including the single highest OOS 63d IC of all 12 fragility indicators (+0.291 for -c21) — though moderate ≥-7% drop AUCs (0.533 and 0.483).",
            "high_low": "High (70–100) means dispersion is unusually calm/complacent, leaving portfolios vulnerable if a macro shock forces correlation back up. Low (0–40) means macro stress is already active.",
            "blind_spot": "Low correlation is also a normal feature of healthy bull markets, so it flags vulnerability rather than an imminent drop date.",
        },
    },
    "P4 Rates": {
        "bottom": {
            "what": "Measures bond-market swings (TLT 21d realized volatility), sharp drops in the 10-year Treasury yield (^TNX), and whether safe bonds have sharply outperformed stocks over the past month.",
            "weight_why": "8% weight (#5 of 6). In pillars_summary.json, Rates & Macro's top 25 averaged score 47.1, OOS IC +0.0786, and the lowest average OOS AUC of the six pillars at 0.5486 (2.46× V-lift, 71.2% 21d hit rate).",
            "high_low": "High (75–100) means a flight-to-safety bond rush is underway — typical of growth scares that often set up equity rebounds. Low (0–40) means orderly rate moves.",
            "blind_spot": "Built for deflation/growth scares (when bonds rally as stocks fall). During inflation-driven rate shocks like 2022, stocks AND bonds fell together, temporarily breaking flight-to-safety signals.",
        },
        "top": {
            "what": "Watches fast-rising 10-year Treasury yields (^TNX 63d jump) and sustained losses in long-term bonds (TLT 126d drawdown) that squeeze stock valuations.",
            "weight_why": "21.7% weight (tied #1 of 6). In two_sided_summary.json, Rates & Macro produced the #1 highest-scoring TPC-Top indicator (10Y Yield Spike: score 70.2, OOS ≥-7% drop AUC 0.651, IC +0.229) plus TLT Drawdown Stress (score 46.9, AUC 0.610).",
            "high_low": "High (70–100) means rising yields are actively tightening financial conditions and pressuring stocks. Low (0–40) means interest rates are calm or falling.",
            "blind_spot": "Rising yields during early economic recoveries can actually accompany rising stocks; this signal works best when rates jump abruptly from already-stretched valuations.",
        },
    },
    "P5 Breadth": {
        "bottom": {
            "what": "Measures internal market damage: how deep the S&P 500's 3-month pullback is, how few of the 9 sectors remain above their 50-day average, and whether short-term momentum (14d RSI) is oversold.",
            "weight_why": "17% weight (#4 of 6). In pillars_summary.json, Factor & Breadth's top 25 averaged score 59.4, OOS IC +0.0863, OOS AUC 0.7227, 3.20× V-lift (+1.79% avg 21d, 68.2% hit rate).",
            "high_low": "High (75–100) means damage is broad and deeply oversold — good rebound territory. Low (0–40) means most sectors are healthy and trading above trend.",
            "blind_spot": "Oversold markets can get MORE oversold during true bear markets. Breadth uses 9 sector ETFs (equal weight), not all 500 individual stocks.",
        },
        "top": {
            "what": "Detects stealth weakening under a calm S&P 500: small-cap stocks (IWM) lagging large caps (SPY), and defensive Utilities (XLU) quietly beating Tech (XLK).",
            "weight_why": "16.2% weight (#3 of 6). In two_sided_summary.json, both indicators showed standout OOS ≥-7% drop AUCs (IWM/SPY: 0.612, 1.27× lift; XLU/XLK: 0.621, highest lift of all 12 at 1.45×) with scores 48.8 and 38.9.",
            "high_low": "High (70–100) means money is quietly narrowing into safer corners before the headline index falls. Low (0–40) means broad risk-on participation.",
            "blind_spot": "Notice XLU/XLK had a slightly negative OOS 63d return IC (-0.097) even though its ≥-7% drop AUC was strong (0.621) — meaning it catches sharp air-pockets better than slow drifts.",
        },
    },
    "P6 Cross": {
        "bottom": {
            "what": "Scans global macro outside US stocks: commodities (DBC) dropping sharply, emerging-market stocks (EEM) oversold, and investors piling into gold (GLD) relative to SPY.",
            "weight_why": "4% weight (#6 of 6). In pillars_summary.json, Cross-Asset ranked last across all six pillars: top 25 average score 34.1, OOS IC +0.0201, OOS AUC 0.5835, 2.10× V-lift (+0.92% avg 21d, 63.2% hit rate).",
            "high_low": "High (75–100) means global growth assets are washed out while safe-haven gold surges. Low (0–40) means global assets are steady.",
            "blind_spot": "Lightly weighted (4%) on purpose because commodity/EM swings can reflect oil supply shocks or China policy rather than US stock bottoms. DBC launched Feb 2006; GLD Nov 2004.",
        },
        "top": {
            "what": "Monitors global liquidity stress via emerging-market stocks lagging the S&P 500 (EEM/SPY) and a surging US dollar (UUP).",
            "weight_why": "21.7% weight (tied #1 of 6). In two_sided_summary.json, Cross-Asset produced the #2 and #3 highest-scoring TPC-Top indicators: EEM/SPY Global Lag (score 59.0, IC +0.197, AUC 0.573) and UUP Dollar Surge (score 58.4, IC +0.166, AUC 0.585, 1.17× lift).",
            "high_low": "High (70–100) means global markets and a strong dollar are flashing tightening liquidity ahead of US stocks. Low (0–40) means global risk appetite supports US equities.",
            "blind_spot": "UUP only began trading in early 2007. A rising dollar can also persist during strong US-led rallies if US growth simply outpaces Europe and Asia.",
        },
    },
}


# ------------------------------------------------------------------ 4-PART INDICATOR GUIDES (ALL 32)
INDICATOR_GUIDE = {
    # === TPC-BOTTOM (20) ===
    ("TPC-Bottom", "HYG / SPY 63d Z-score"): {
        "what": "Compares high-yield junk bonds (HYG) to stocks (SPY) over the past 3 months (63 trading days), standardized so extreme swings stand out.",
        "why": "P1 #1 rank (P1_29, score 84.9): OOS 21d IC +0.1905, OOS AUC 0.8866, avg 21d +2.10%, hit 65.5%, 4.60× V-lift. Chosen over raw HYG/SPY momentum because the 63d z-score (how extreme today is vs. its recent range) normalizes bond vs. stock volatility.",
        "high_low": "High (75–100) = junk bonds stopped falling faster than stocks (credit stabilizing). Low (0–30) = credit lagging stocks or normal bull trend.",
        "blind_spot": "HYG data begins May 2007 (pre-2007 falls back to other P1 indicators). Can stay elevated in choppy range-bound pullbacks.",
    },
    ("TPC-Bottom", "HYG / IEF 63d Drawdown"): {
        "what": "Measures how far junk bonds (HYG) have fallen below safe 7–10 year Treasuries (IEF) relative to their 3-month high.",
        "why": "P1 #2 rank (P1_06, score 77.5): OOS 21d IC +0.1281, OOS AUC 0.8001, avg 21d +2.94%, hit 70.5%, highest P1 V-lift at 6.26×. Captures credit-spread stress separately from stock price action.",
        "high_low": "High (75–100) = deep junk-bond drawdown vs. Treasuries (forced selling heavy selloff). Low (0–30) = tight, healthy credit spreads.",
        "blind_spot": "HYG history starts May 2007. In prolonged recessions (2008–09), junk spreads can widen repeatedly before a final bottom.",
    },
    ("TPC-Bottom", "HYG–SPY 21d Correlation"): {
        "what": "Checks how tightly daily moves of junk bonds (HYG) and stocks (SPY) have tracked each other over the past month (21 trading days).",
        "why": "P1 #3 rank (P1_33, score 73.4): OOS 21d IC +0.1240, OOS AUC 0.7251, avg 21d +2.29%, highest P1 21d hit rate at 76.4% (2.59× V-lift). Captures cross-market lockstep rather than price level.",
        "high_low": "High (75–100) = credit and equities moving almost identically (broad macro liquidation). Low (0–30) = independent trading.",
        "blind_spot": "HYG history starts Apr 2007. Correlation can also drift high briefly during gentle macro-driven rallies.",
    },
    ("TPC-Bottom", "LQD / IEF 63d Drawdown"): {
        "what": "Measures how far investment-grade corporate bonds (LQD) have dropped relative to safe Treasuries (IEF) off their 3-month peak.",
        "why": "P1 #8 rank (P1_25, score 68.4): OOS 21d IC +0.0783, OOS AUC 0.8864, avg 21d +1.99%, hit 68.2%, 5.77× V-lift. Chosen over HYG/LQD (#5) and BKLN (#6) because LQD has earlier history (Feb 2003 / backtest start Jan 2005) and tracks safer corporate credit.",
        "high_low": "High (75–100) = even high-quality corporate bonds are seeing forced selling. Low (0–30) = calm investment-grade credit.",
        "blind_spot": "Lower sensitivity to small equity pullbacks than HYG, and sensitive to sudden Treasury yield spikes (like 2022).",
    },
    ("TPC-Bottom", "SPY 63d Realized Vol"): {
        "what": "Measures how large the S&P 500's (SPY) actual daily percentage swings have been over the past 3 months (annualized).",
        "why": "P2 #1 rank (P2_31, score 83.7): OOS 21d IC +0.1869, OOS AUC 0.8372, avg 21d +2.03%, hit 67.4%, 4.62× V-lift. Smoother and less noisy than 5d/10d realized vol.",
        "high_low": "High (75–100) = extended turbulent market where fear is deeply priced in. Low (0–30) = quiet, steady tape.",
        "blind_spot": "Backward-looking 3-month window reacts slowly to sudden crashes and stays elevated after the rebound has already started.",
    },
    ("TPC-Bottom", "VIX Level"): {
        "what": "Reads the Cboe Volatility Index (^VIX) — the market's 30-day expected swing size priced into S&P 500 options.",
        "why": "P2 #2 rank (P2_01, score 81.5): OOS 21d IC +0.1672, standout OOS AUC 0.9114, avg 21d +2.03%, hit 67.6%, 5.43× V-lift. Chosen as the core forward-looking fear anchor.",
        "high_low": "High (75–100) = acute investor panic (options expensive). Low (0–30) = calm/complacent option pricing.",
        "blind_spot": "A high VIX alone cannot distinguish a quick 2-week scare from the start of a multi-month bear market (e.g., Sep 2008).",
    },
    ("TPC-Bottom", "VIX / VIX3M Ratio"): {
        "what": "Divides 30-day VIX by 3-month VIX (^VIX3M) to see if investors are panicking harder about 'right now' than 'next quarter'.",
        "why": "P2 #3 rank (P2_13, score 79.6): OOS 21d IC +0.1727, OOS AUC 0.8638, avg 21d +1.72%, hit 68.5%, 4.41× V-lift. Adds term-structure shape that raw VIX level misses.",
        "high_low": "High (75–100, short-term fear above 3-month fear, ratio > 1.0) = acute near-term panic typical of V-bottom troughs. Low (0–30) = normal calm curve.",
        "blind_spot": "^VIX3M launched July 2006 (not active in 2000–mid-2006). Can briefly invert during event-specific scares like elections.",
    },
    ("TPC-Bottom", "SPY 21d Realized Vol"): {
        "what": "Measures actual daily S&P 500 swing size over the past month (21 trading days, annualized).",
        "why": "P2 #4 rank (P2_30, score 78.0): OOS 21d IC +0.1617, OOS AUC 0.8803, avg 21d +1.65%, hit 66.2%, 4.98× V-lift. Faster than 63d RV to catch sharp V-shaped flushes.",
        "high_low": "High (75–100) = violent 1-month price swings consistent with heavy panic selling. Low (0–30) = calm tape.",
        "blind_spot": "Sensitive to a single outlier crash day dropping into or out of the 21-day window.",
    },
    ("TPC-Bottom", "Sector 21d Avg Correlation"): {
        "what": "Calculates the average pairwise correlation (how closely each sector pair moves together) across the 9 major SPDR US sector ETFs over the past month.",
        "why": "P3 #1 rank (P3_02, score 93.1 — #1 across ALL 240 indicators): OOS 21d IC +0.2639, OOS AUC 0.8163, avg 21d +3.23%, hit 78.4%, 3.77× V-lift. Duplicate PCA1 proxy (#2) was excluded as redundant.",
        "high_low": "High (75–100) = all 9 sectors moving in lockstep ('macro selling everything'). Low (0–30) = healthy dispersion (sectors trading independently).",
        "blind_spot": "Only covers 9 broad sectors; misses narrow meltdowns concentrated inside just 1–2 sectors like Tech.",
    },
    ("TPC-Bottom", "Sector 42d Avg Correlation"): {
        "what": "Same lockstep check across the 9 SPDR sectors, smoothed over a 2-month (42 trading day) window.",
        "why": "P3 #3 rank (P3_03, score 92.3): OOS 21d IC +0.2190, OOS AUC 0.7953, avg 21d +3.15%, hit 76.1%, 3.91× V-lift. Filters out brief 1-week correlation blips.",
        "high_low": "High (75–100) = sustained Broad Selloff over two months. Low (0–30) = calm stock-picking backdrop.",
        "blind_spot": "Slower to turn down after a sharp V-bottom reversal begins.",
    },
    ("TPC-Bottom", "Corr × Vol Panic Product"): {
        "what": "Multiplies positive 21d sector correlation by SPY's 21d realized volatility so it only spikes when markets are BOTH swinging wildly AND moving together.",
        "why": "P3 #10 rank (P3_40, score 85.7): OOS 21d IC +0.2284, standout OOS AUC 0.8659, avg 21d +1.66%, hit 64.2%, highest P3 V-lift at 4.78×. Separates true panic from calm high-correlation drifts.",
        "high_low": "High (75–100) = systemic panic liquidation. Low (0–30) = normal or quiet market.",
        "blind_spot": "Can stay very low during slow grinding selloffs with modest daily swings.",
    },
    ("TPC-Bottom", "TLT 21d Realized Vol"): {
        "what": "Measures how wildly long-term US Treasury bonds (TLT) have swung over the past month — a free proxy for the MOVE bond-volatility index.",
        "why": "P4 #1 rank (P4_20, score 72.7): OOS 21d IC +0.1425, OOS AUC 0.7765, avg 21d +1.94%, hit 65.0%, 4.05× V-lift.",
        "high_low": "High (75–100) = major bond-market shock forcing policy/growth repricing. Low (0–30) = orderly bond trading.",
        "blind_spot": "TLT tracks 20+ year bonds (launched Jul 2002), so it is heavily sensitive to inflation surprises as well as equity panics.",
    },
    ("TPC-Bottom", "10Y Yield 252d Z-score"): {
        "what": "Compares today's 10-year Treasury yield (^TNX) against its 1-year (252d) average and flips the sign so sharp yield DROPS score higher.",
        "why": "P4 #2 rank (P4_03, score 67.4): OOS 21d IC +0.1750, OOS AUC 0.5588, avg 21d +2.63%, hit 73.7%, 3.29× V-lift.",
        "high_low": "High (75–100) = yields plunged vs. the past year (classic flight-to-safety scare). Low (0–30) = yields rising or near 1-year highs.",
        "blind_spot": "Misreads inflation-driven equity selloffs (like 2022) where yields surged instead of plunging during stock bottoms.",
    },
    ("TPC-Bottom", "SPY–TLT 21d Return Gap"): {
        "what": "Takes SPY's 1-month return minus TLT's 1-month return (flipped so stocks lagging safe bonds sharply scores highest).",
        "why": "P4 #3 rank (P4_39, score 61.6): OOS 21d IC +0.0820, OOS AUC 0.6978, avg 21d +2.11%, hit 68.7%, highest P4 V-lift at 4.85×.",
        "high_low": "High (75–100) = stocks trailed long Treasuries dramatically over 1 month (risk-off extreme). Low (0–30) = stocks beating bonds.",
        "blind_spot": "Weakened during 2022–2023 when TLT fell alongside SPY (positive stock-bond correlation).",
    },
    ("TPC-Bottom", "S&P 500 63d Drawdown"): {
        "what": "Measures how far the S&P 500 (^GSPC) sits below its highest close of the past 3 months (63 trading days).",
        "why": "P5 #1 rank (P5_40, score 83.4): OOS 21d IC +0.1730, highest OOS AUC in the entire 240-indicator library at 0.9365, avg 21d +2.46%, hit 68.0%, 5.78× V-lift.",
        "high_low": "High (75–100) = deep quarterly selloff (stretched downside rubber band). Low (0–30) = trading right near 3-month highs.",
        "blind_spot": "Pure price drawdown — fires early during multi-quarter bear markets (2001–02, 2008) before the final bottom.",
    },
    ("TPC-Bottom", "% Sectors > 50d MA"): {
        "what": "Counts how many of the 9 SPDR sectors are trading above their 50-day moving average (flipped so FEWER sectors above trend scores higher).",
        "why": "P5 #2 rank (P5_03, score 82.2): OOS 21d IC +0.1473, OOS AUC 0.8762, avg 21d +2.90%, hit 73.7%, 5.48× V-lift. Chosen over 20d/100d/200d duplicates for best balance of speed and signal.",
        "high_low": "High (75–100) = almost all 9 sectors broken below 50d trend (washed-out breadth). Low (0–30) = broad uptrend.",
        "blind_spot": "Quantized in 11% steps (1/9 of sectors); can hug 0/9 for weeks during severe bear markets.",
    },
    ("TPC-Bottom", "S&P 500 14d RSI"): {
        "what": "Classic 14-day momentum oscillator on the S&P 500, flipped so lower (more oversold) RSI readings produce a higher rebound score.",
        "why": "P5 #3 rank (P5_38, score 76.4): OOS 21d IC +0.1400, OOS AUC 0.8394, avg 21d +2.39%, hit 69.9%, 4.07× V-lift.",
        "high_low": "High (75–100) = short-term oversold stretch. Low (0–30) = strong upward momentum or overbought.",
        "blind_spot": "RSI can stay oversold and bounce weakly ('dead-cat bounces') repeatedly in primary downtrends.",
    },
    ("TPC-Bottom", "Commodities 63d Z-score"): {
        "what": "Tracks the broad commodity basket (DBC) vs. its 3-month average (flipped so sharp commodity drops score higher).",
        "why": "P6 #1 rank (P6_22, score 59.6): OOS 21d IC +0.1372, OOS AUC 0.7025, avg 21d +0.75%, hit 60.0%, 2.50× V-lift. Best-performing Cross-Asset indicator in the 240-indicator sweep.",
        "high_low": "High (75–100) = sharp drop in commodities signaling a global growth scare. Low (0–30) = steady or rising commodity prices.",
        "blind_spot": "DBC launched Feb 2006. Heavily influenced by OPEC/energy supply headlines unrelated to US stock valuations.",
    },
    ("TPC-Bottom", "Emerging Mkts 14d RSI"): {
        "what": "Classic 14-day RSI on Emerging Market stocks (EEM), flipped so deeply oversold EM readings score higher.",
        "why": "P6 #2 rank (P6_27, score 56.8): OOS 21d IC +0.0800, OOS AUC 0.7293, avg 21d +0.99%, hit 63.8%, 2.32× V-lift.",
        "high_low": "High (75–100) = global risk-off selling has hit emerging markets hard. Low (0–30) = calm or rising EM equities.",
        "blind_spot": "EEM launched Apr 2003 (backtest start Jan 2005). Local China or currency policy news can trigger false signals.",
    },
    ("TPC-Bottom", "GLD / SPY 63d Z-score"): {
        "what": "Measures whether gold (GLD) is surging relative to US stocks (SPY) over the past 3 months.",
        "why": "P6 #3 rank (P6_07, score 56.5): OOS 21d IC +0.0426, OOS AUC 0.7735, avg 21d +1.40%, hit 62.9%, 2.85× V-lift.",
        "high_low": "High (75–100) = acute safe-haven rotation into gold vs. stocks. Low (0–30) = stocks outperforming gold comfortably.",
        "blind_spot": "GLD launched Nov 2004. Central-bank gold buying or inflation narratives can push GLD/SPY higher without an equity panic.",
    },

    # === TPC-TOP (12) ===
    ("TPC-Top", "HYG Negative Divergence"): {
        "what": "Compares how close the S&P 500 is to its 63d high vs. how close junk bonds (HYG) are to theirs — spiking when stocks stay high while HYG slips.",
        "why": "Selected P1 TPC-Top indicator (score 41.1, two_sided_summary.json): OOS 63d IC +0.241, OOS ≥-7% drop AUC 0.443, 1.14× lift. Captures credit divergence directly at market highs.",
        "high_low": "High (70–100) = stocks near highs while junk bonds weaken. Low (0–30) = credit moving in step with stocks.",
        "blind_spot": "HYG data begins May 2007. Equity rallies can ignore modest credit divergence for weeks or months.",
    },
    ("TPC-Top", "SPY vs LQD/IEF 42d Gap"): {
        "what": "Measures whether the S&P 500 has outrun investment-grade credit spreads (LQD/IEF) over the past 2 months (42 trading days).",
        "why": "Selected P1 TPC-Top indicator (score 27.4, two_sided_summary.json): OOS 63d IC +0.146, OOS ≥-7% drop AUC 0.421, 0.67× lift. Complements HYG using safer corporate bonds (earlier Feb 2003 start).",
        "high_low": "High (70–100) = stocks sprinting well ahead of investment-grade bonds. Low (0–30) = credit keeping pace with stocks.",
        "blind_spot": "Weak standalone ≥-7% drop AUC (0.421) — works best as a confirming piece alongside Rates and Breadth.",
    },
    ("TPC-Top", "VIX3M / VIX Contango"): {
        "what": "Divides 3-month VIX (^VIX3M) by 30-day VIX (^VIX) to spot a steep normal calm curve — times when short-term insurance is unusually cheap.",
        "why": "Selected P2 TPC-Top indicator (score 35.3, two_sided_summary.json): OOS 63d IC +0.236, OOS ≥-7% drop AUC 0.452, 0.74× lift. Direct mirror of TPC-Bottom's term-structure signal.",
        "high_low": "High (70–100) = heavy short-term complacency vulnerable to sudden vol spikes. Low (0–30) = elevated near-term caution.",
        "blind_spot": "^VIX3M launched Jul 2006. A steep normal calm curve is common during calm bull markets and rarely times the exact peak day.",
    },
    ("TPC-Top", "Low VIX 126d Z-score"): {
        "what": "Checks whether VIX is unusually low relative to its past 6 months (126 trading days), flipped so quieter VIX scores higher.",
        "why": "Selected P2 TPC-Top indicator (score 33.7, two_sided_summary.json): OOS 63d IC +0.187, OOS ≥-7% drop AUC 0.399, 0.82× lift.",
        "high_low": "High (70–100) = unusually quiet, unhedged market. Low (0–30) = VIX elevated vs. the past 6 months.",
        "blind_spot": "Lowest ≥-7% drop AUC (0.399) of the 12 TPC-Top indicators — quiet markets often stay quiet far longer than expected.",
    },
    ("TPC-Top", "Low 21d Sector Corr"): {
        "what": "Takes the negative of 21-day average pairwise correlation across the 9 SPDR sectors so very low correlation scores highest.",
        "why": "Selected P3 TPC-Top indicator (score 48.3, two_sided_summary.json): #1 highest OOS 63d IC of ALL 12 TPC-Top indicators at +0.291, OOS ≥-7% drop AUC 0.533, 0.65× lift.",
        "high_low": "High (70–100) = sectors drifting independently in calm stock-picking mode. Low (0–30) = sectors moving together under stress.",
        "blind_spot": "Low correlation is also healthy during steady bull phases; acts as a backdrop vulnerability score rather than a timing trigger.",
    },
    ("TPC-Top", "Low 63d Corr Z-score"): {
        "what": "Compares 3-month sector correlation (c63) against its 6-month baseline, flipped so sustained calm dispersion scores highest.",
        "why": "Selected P3 TPC-Top indicator (score 32.6, two_sided_summary.json): OOS 63d IC +0.145, OOS ≥-7% drop AUC 0.483, 0.76× lift. Smooths out noisy 1-month dispersion dips.",
        "high_low": "High (70–100) = prolonged complacent dispersion. Low (0–30) = rising macro correlation.",
        "blind_spot": "Slow-moving 63d/126d windows lag sudden shock selloffs.",
    },
    ("TPC-Top", "10Y Yield 63d Surge"): {
        "what": "Measures how much the 10-year Treasury yield (^TNX) has jumped over the past 3 months (63 trading days).",
        "why": "P4 #1 / #1 overall TPC-Top indicator (score 70.2, two_sided_summary.json & top_fragility_candidates.csv): OOS 63d IC +0.229, #1 OOS ≥-7% drop AUC at 0.651, ≥-10% AUC 0.622, 0.97× lift.",
        "high_low": "High (70–100) = rapid rise in borrowing costs squeezing equity multiples. Low (0–30) = stable or falling bond yields.",
        "blind_spot": "During early post-recession recoveries, rising yields often reflect healthy growth rather than equity danger.",
    },
    ("TPC-Top", "TLT 126d Bond Drawdown"): {
        "what": "Measures how far long-term Treasuries (TLT) sit below their 6-month (126d) high, flipped so deeper bond losses score higher.",
        "why": "Selected P4 TPC-Top indicator (score 46.9, two_sided_summary.json): OOS 63d IC +0.073, OOS ≥-7% drop AUC 0.610, 1.03× lift. Adds persistent duration stress beyond 63d yield jumps.",
        "high_low": "High (70–100) = sustained bond-market selloff creating valuation headwinds. Low (0–30) = bonds holding near 6-month highs.",
        "blind_spot": "TLT launched Jul 2002. Works best in rate-tightening regimes (2018, 2022–23); less informative in deflationary eras.",
    },
    ("TPC-Top", "IWM / SPY 42d Weakness"): {
        "what": "Measures how much small-cap stocks (IWM) have lagged the S&P 500 (SPY) over the past 2 months (42 trading days).",
        "why": "Selected P5 TPC-Top indicator (score 48.8, two_sided_summary.json): OOS 63d IC +0.053, #3 OOS ≥-7% drop AUC at 0.612, 1.27× lift. Spots narrowing market leadership early.",
        "high_low": "High (70–100) = rally carried mainly by mega-caps while smaller stocks fade. Low (0–30) = broad small-cap confirmation.",
        "blind_spot": "Mega-cap tech leadership can persist for quarters while IWM lags (e.g., 2023–2024).",
    },
    ("TPC-Top", "XLU / XLK 63d Z-score"): {
        "what": "Compares defensive Utilities (XLU) to Tech (XLK) over 3 months — spiking when safe dividend stocks quietly beat growth.",
        "why": "Selected P5 TPC-Top indicator (score 38.9, two_sided_summary.json): #2 OOS ≥-7% drop AUC at 0.621 and #1 highest lift of all 12 indicators at 1.45× (note: OOS 63d return IC was -0.097, so it warns on air-pockets better than slow drifts).",
        "high_low": "High (70–100) = stealth defensive rotation beneath the surface. Low (0–30) = Tech leading comfortably.",
        "blind_spot": "Utilities are also rate-sensitive; sudden yield drops can lift XLU even during calm markets.",
    },
    ("TPC-Top", "EEM / SPY 42d Weakness"): {
        "what": "Tracks emerging-market stocks (EEM) lagging US large caps (SPY) over the past 2 months (42 trading days).",
        "why": "P6 #1 / #2 overall TPC-Top indicator (score 59.0, two_sided_summary.json & top_fragility_candidates.csv): OOS 63d IC +0.197, OOS ≥-7% drop AUC 0.573, ≥-10% AUC 0.583, 1.06× lift.",
        "high_low": "High (70–100) = global risk appetite weakening ahead of US stocks. Low (0–30) = global markets keeping pace.",
        "blind_spot": "EEM launched Apr 2003. Single-country news (e.g., China stimulus/regulation) can temporarily distort EM vs. US.",
    },
    ("TPC-Top", "US Dollar 63d Z-score"): {
        "what": "Tracks whether the US Dollar ETF (UUP) is surging above its 3-month (63d) average.",
        "why": "P6 #2 / #3 overall TPC-Top indicator (score 58.4, two_sided_summary.json & top_fragility_candidates.csv): OOS 63d IC +0.166, OOS ≥-7% drop AUC 0.585, ≥-10% AUC 0.600, 1.17× lift.",
        "high_low": "High (70–100) = surging dollar tightening global liquidity and pressuring multinational earnings. Low (0–30) = stable or easing dollar.",
        "blind_spot": "UUP launched Mar 2007 (backtest start Mar 2007). A strong dollar driven by booming US growth does not always stall the S&P 500.",
    },
}


REVIEW_CADENCE_NOTE = (
    "Why NOT auto-swap indicators with an LLM? Automatically replacing indicators whenever one lags for a month "
    "destroys historical comparability and introduces severe overfitting ('chasing noise'). Instead, review pillars "
    "every 3–6 months with a disciplined out-of-sample check: compare the live indicator's rolling OOS IC and "
    "drop/rebound AUC against unused candidates in quant_lab/results/ (and test over a full multi-year holdout "
    "window before swapping). Example prompt every 3–6 months: \"Review TPC-Top P4 Rates — check whether its "
    "selected indicators still hold up out-of-sample vs. the other P4 candidates.\""
)


WHAT_TO_WATCH = [
    ("TPC-Bottom crossing 75+", "Marks broad fear and heavy selling across volatility, credit, and sectors (strongest at 90+ Extreme)."),
    ("TPC-Top crossing 70+", "Marks rising macro fragility, narrow leadership, or complacency (watch 75+ High and 85+ Extreme closely)."),
    ("TPC-Heat flipping to Confirmed Rotation", "When High-Heat turns negative across tactical + structural windows while Defensive stays flat or positive."),
    ("TPC-Heat flipping to Broad Selloff", "When both High-Heat and Defensive fall hard together — typically confirms broad market panic near a rebound."),
]

BOTTOM_BANDS = [
    (
        "0–49",
        "Calm",
        "Normal day-to-day market swings with no widespread panic. Treat this as regular weather — no rebound setup is active.",
        "56.5% of days · 21d +0.45% / 63d +1.83% · 69.2% win (63d)",
    ),
    (
        "50–69",
        "Elevated",
        "Some nervousness is building after a dip, like a yellow light. Stay patient instead of guessing the low too early.",
        "23.7% of days · 21d +0.46% / 63d +1.26% · 62.6% win (63d)",
    ),
    (
        "70–79",
        "Watch",
        "Broad selling is showing up across volatility, credit, and sectors. Start paying attention and look for stabilization before leaning in.",
        "8.5% of days · 21d +1.09% / 63d +2.33% · 65.6% win (63d)",
    ),
    (
        "80–89",
        "Strong",
        "Heavy selling across multiple pillars often marks late-stage shakeouts. Historically stronger odds, though 2008 showed slow banking slides can dip further first.",
        "7.8% of days · 21d +0.79% / 63d +2.54% · 70.4% win (63d)",
    ),
    (
        "90–100",
        "Extreme",
        "Rare peak panic (like Dec 2018, Mar 2020, Oct 2022, and Apr 2025). Best used with staggered buying — never forget Sep–Nov 2008 fired early before March 2009.",
        "3.5% of days · 21d +3.55% / 63d +6.94% · 81.8% win (63d)",
    ),
]

TOP_BANDS = [
    (
        "0–49",
        "Low",
        "Little measured fragility underneath the surface. Markets historically posted their strongest average 1–3 month gains here.",
        "47.0% of days · 21d +1.17% / 63d +3.21% · 22.6% had >=-7% drop",
    ),
    (
        "50–64",
        "Moderate",
        "Mixed late-cycle signals — neither clearly calm nor clearly warning. Normal investing pace fits best, with modest upside vs. calmer periods.",
        "42.9% of days · 21d +0.31% / 63d +1.07% · 26.3% had >=-7% drop",
    ),
    (
        "65–74",
        "Caution",
        "Warning zone: rising rates, weaker small caps, or quiet complacency are piling up. Consider tighter risk controls rather than chasing breakouts.",
        "8.7% of days · 21d -0.42% / 63d -0.36% · 32.7% had >=-7% drop",
    ),
    (
        "75–84",
        "High",
        "Very rare elevated reading (only 91 days since 2000). Small sample — average 21d returns stalled, though 63d gains were positive, reminding us tops are noisy.",
        "1.4% of days · 21d -0.02% / 63d +2.33% · 18.9% had >=-7% drop",
    ),
    (
        "85–100",
        "Extreme",
        "Theoretical peak fragility where almost every warning pillar fires at once. Has not triggered on the current 2000–2026 baseline (0 days).",
        "0.0% of days (0 days since Oct 2000)",
    ),
]

MATRIX_QUADRANTS = [
    ("Rebound Zone", "Bottom >= 75, Top < 70", "1,004 days (15.1%)", "+1.42% / +3.47%", "36.7%",
     "Fear heavy selloff dominates. Nailed exact bottoms in Dec 2018, Mar 2020, Oct 2022, and Apr 2025 (-18.9%)."),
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
    ("Broad Selloff", "Both down hard together", "Broad panic selling across the whole market, often aligning with TPC-Bottom spikes."),
]

REAL_EXAMPLES = [
    ("Sep–Nov 2008 (Early-Fire Lesson)", "TPC-Bottom hit Extreme 90+ several months BEFORE the final March 2009 bank-crisis bottom. Heavy-selling tools can fire early during deep banking crises."),
    ("Dec 2018 & Oct 2022", "Classic inflation/rate-hike selloffs where TPC-Bottom surged cleanly into the final lows before multi-month rebounds."),
    ("Mar 2020 (COVID-19 Shock)", "Surprise outside shocks (like pandemics) cannot be forecast by TPC-Top beforehand, but TPC-Bottom spiked rapidly during heavy panic selling right at the low."),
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
        "T70 amber arrows mark days TPC-Top crossed >=70. Toggle Log scale on 3Y–ALL views so equal percentage swings look the same height."
    ),
    "heat": (
        "TPC-Heat Indexed Curves: Rebased to 100 at the start of the selected range. Red = High-Heat 40; Blue = Defensive 40. "
        "Red dropping while Blue holds or rises marks Risk-Off Rotation (High-Heat down, Safe flat/up); both dropping hard together marks a Broad Selloff."
    ),
    "ratio": (
        "Daily Rotation Spread (HH - Def %): Green bars mean High-Heat outperformed Defensive that day; coral/red bars mean Defensive led."
    ),
}

PERCENTILE_EXPLAINER = (
    "A score of 85 does NOT mean an 85% probability of a crash or rebound. It means today's raw market reading is "
    "higher than 85% of all trading days over the past 2 years (504 trading days, uses only past closing prices — never peeks ahead at future market moves). "
    "Because scores normalize to a 0–100 scale, 50 is roughly average for recent conditions, 70–85 is unusually stretched, and 90+ is rare."
)

LIMITATIONS = [
    "Tops are much harder and noisier than bottoms: TPC-Bottom achieved an out-of-sample ROC-AUC of 0.886 (2017–2026), while TPC-Top achieved +0.347 63d IC and 0.586 AUC for >=-7% drops.",
    "Surprise outside shocks (like pandemics or wars) do not leave long chart footprints before hitting markets.",
    "Pre-2007 ticker history is phased in dynamically without backfilling: 4/6 pillars run from Oct 2000, LQD/IEF joins Feb 2003, EEM Oct 2003, GLD Nov 2004, DBC Feb 2006, ^VIX3M Jul 2006, and HYG Apr 2007.",
    "Legacy ticker SQ was renamed/delisted on Yahoo Finance and is skipped gracefully during auto-screening.",
    "TPC-Local vs. TPC-Web: clicking Refresh in TPC-Local reloads live Yahoo Finance data. In TPC-Web (GitHub Pages), reloading Chrome shows the latest scheduled GitHub Actions build (weekdays at 2:17 PM PCT and 3:37 PM PCT (4:17/5:37 PM EST in winter, 5:17/6:37 PM EDT in summer)), or run it immediately in GitHub → Actions → Run workflow.",
    "Educational quantitative research tool only — not personalized financial or investment advice.",
]


CHART_PATTERN_GUIDES = {
    "chart1": [
        ("Long bottom wicks (buyers stepping in)", "A tall lower shadow under a candle after a drop shows sellers pushed price down intraday, then buyers dragged it back up before the close — especially convincing when paired with a B75 marker."),
        ("Tight stall candles near highs", "Small-bodied candles stacking sideways after a big rally hint that momentum is pausing. Alone they aren't a sell signal, but watch if TPC-Top is quietly climbing above 65–70."),
        ("Repeated B75 clusters (the 2008 trap)", "During deep bear markets or banking crises (like Sep–Nov 2008), B75 arrows can cluster repeatedly before the final low. Treat clusters as 'scale slowly' rather than 'all-in day one'."),
    ],
    "chart2": [
        ("Panic spike & hook down", "When green TPC-Bottom spikes past 90 and hooks back down, forced selling is usually exhausting (e.g., Mar 2020 COVID V-bottom)."),
        ("Slow climb warning (TPC-Top)", "Unlike bottoms, tops build slowly. A steady grind of amber TPC-Top toward 70–85 warns of rising fragility before stocks crack."),
        ("Crossovers & traps", "Bottom crossing above Top flips the focus from caution to rebound watch; Top crossing above Bottom flips calm into fragility; both high together means choppy whipsaw; both quiet (<70/75) means normal trend."),
    ],
    "chart3": [
        ("True Rotation (Risk-Off)", "Red (High-Heat 40) falls clearly while Blue (Defensive 40) holds flat or climbs — investors are rotating out of high-beta AI/Tech into safety."),
        ("Broad Selloff", "Both Red and Blue plunge together. That signals systemic 'sell everything' stress, which often lines up with TPC-Bottom spikes near a V-bottom."),
        ("Relief Bounce in Drawdown", "Red bounces sharply for 1–2 weeks, but remains well below its 63d/126d peak while 42d/63d ratio ROC is still negative. Don't confuse a short bounce with a confirmed new uptrend."),
    ],
    "chart4": [
        ("4–5+ red bar streaks", "A multi-day streak of coral/red bars (Defensive beating High-Heat almost every day) carries far more signal than a single red bar."),
        ("Single-day noise", "Isolated green or red spikes often reflect one big earnings report or macro print. Always cross-check against the 5d, 21d, and 63d windows."),
        ("Alternating green/red chop", "Rapid back-and-forth bars with small height usually signal directionless rotation rather than institutional flight to safety."),
    ],
}


TICKER_IMPACT_MAP: dict[str, dict[str, str]] = {
    "^GSPC": {
        "pillars": "All 6 pillars (master calendar & S&P 500 price chart)",
        "indicators": "Benchmark index used to align dates, candlesticks, and forward returns across all 32 signals",
        "role": "S&P 500 benchmark",
    },
    "SPY": {
        "pillars": "P2 Vol (24% Bot / 13% Top) & P5 Breadth (17% Bot / 16% Top)",
        "indicators": "Realized market swings and small-cap leadership (IWM vs. SPY)",
        "role": "S&P 500 ETF",
    },
    "QQQ": {
        "pillars": "Equity context (cross-check for tech/growth leadership)",
        "indicators": "Reference benchmark alongside S&P 500",
        "role": "Nasdaq-100 ETF",
    },
    "HYG": {
        "pillars": "P1 Credit (19% Bot / 13% Top)",
        "indicators": "High-yield corporate bond stress vs. safe Treasuries (HYG/IEF) and credit spreads (HYG/LQD)",
        "role": "High-yield corporate bonds",
    },
    "LQD": {
        "pillars": "P1 Credit (19% Bot / 13% Top)",
        "indicators": "Investment-grade corporate bond stress vs. high-yield (HYG/LQD) and Treasuries (LQD/IEF)",
        "role": "Investment-grade corporate bonds",
    },
    "IEF": {
        "pillars": "P1 Credit (19% Bot / 13% Top)",
        "indicators": "Safe Treasury anchor used to measure corporate credit stress (HYG/IEF, LQD/IEF)",
        "role": "7–10 year US Treasuries",
    },
    "^VIX": {
        "pillars": "P2 Vol (24% Bot / 13% Top)",
        "indicators": "Short-term fear index level, spikes, and fear-curve inversion (^VIX/^VIX3M)",
        "role": "30-day volatility index",
    },
    "^VIX3M": {
        "pillars": "P2 Vol (24% Bot / 13% Top)",
        "indicators": "3-month fear curve comparison (^VIX/^VIX3M) showing whether panic is acute",
        "role": "3-month volatility index",
    },
    "^TNX": {
        "pillars": "P4 Rates (8% Bot / 22% Top)",
        "indicators": "10-year Treasury yield jumps, trend, and rate-shock signals",
        "role": "10-year Treasury yield",
    },
    "TLT": {
        "pillars": "P4 Rates (8% Bot / 22% Top)",
        "indicators": "Long-term Treasury bond drawdowns and bond-market turbulence",
        "role": "20+ year US Treasuries",
    },
    "IWM": {
        "pillars": "P5 Breadth (17% Bot / 16% Top)",
        "indicators": "Small-cap vs. large-cap leadership (IWM/SPY) showing whether rallies are broad",
        "role": "Russell 2000 small-caps",
    },
    "UUP": {
        "pillars": "P6 Cross (4% Bot / 22% Top)",
        "indicators": "US Dollar strength/tightening pressure across global markets",
        "role": "US Dollar Index ETF",
    },
    "DBC": {
        "pillars": "P6 Cross (4% Bot / 22% Top)",
        "indicators": "Broad commodities trend and inflation-shock pressure",
        "role": "Commodities basket ETF",
    },
    "EEM": {
        "pillars": "P6 Cross (4% Bot / 22% Top)",
        "indicators": "Emerging-market global risk appetite vs. US stocks",
        "role": "Emerging markets ETF",
    },
    "GLD": {
        "pillars": "P6 Cross (4% Bot / 22% Top)",
        "indicators": "Gold safe-haven demand and defensive macro hedging",
        "role": "Gold ETF",
    },
}
for _sec in ["XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"]:
    _extra = " and defensive rotation (XLU/XLK)" if _sec in ("XLU", "XLK") else ""
    TICKER_IMPACT_MAP[_sec] = {
        "pillars": "P3 Corr (28% Bot / 15% Top) & P5 Breadth (17% Bot / 16% Top)",
        "indicators": f"9-sector correlation/dispersion in P3 Corr, % of sectors above their 50-day average in P5 Breadth{_extra}",
        "role": f"US sector ETF ({_sec})",
    }


def build_data_health_report(core: dict, heat: dict) -> dict:
    """Deterministic plain-English Data Health & Warnings report (zero API key)."""
    dh = core.get("data_health") if isinstance(core.get("data_health"), dict) else {}
    core_req = int(dh.get("core_requested", 24) or 24)
    core_loaded_list = dh.get("core_loaded") or []
    core_loaded = len(core_loaded_list) if core_loaded_list else core_req
    core_failed = list(dh.get("core_failed") or [])
    core_stale = list(dh.get("core_stale") or [])
    fallback_date = dh.get("fallback_date")
    fallback_filled = list(dh.get("fallback_filled") or [])
    fallback_failed = list(dh.get("fallback_failed") or [])
    trimmed_dates = list(dh.get("trimmed_dates") or [])
    trimmed_missing = dh.get("trimmed_missing") if isinstance(dh.get("trimmed_missing"), dict) else {}
    aligned_date = str(dh.get("aligned_date") or core.get("latest_date") or "Unknown")

    active_pillars = int(core.get("latest_active", dh.get("active_pillars", 6)) or 0)
    total_pillars = int(dh.get("total_pillars", 6) or 6)
    pillar_status = dh.get("pillar_status") or []

    hh_loaded = int(heat.get("hh_count", 0) or 0)
    hh_req = int(heat.get("hh_requested", hh_loaded + len(heat.get("missing_hh") or [])) or hh_loaded)
    def_loaded = int(heat.get("def_count", 0) or 0)
    def_req = int(heat.get("def_requested", def_loaded + len(heat.get("missing_def") or [])) or def_loaded)
    missing_hh = list(heat.get("missing_hh") or [])
    missing_def = list(heat.get("missing_def") or [])

    issues: list[dict] = []
    has_degraded = False
    has_minor = False

    # 1. Completely missing / failed core tickers
    for t in core_failed:
        has_degraded = True
        info = TICKER_IMPACT_MAP.get(t, {"pillars": "Core engine", "indicators": "Multiple market signals", "role": t})
        issues.append({
            "severity": "bad",
            "badge": "Missing Core Ticker",
            "title": f"{t} ({info['role']}) could not be loaded",
            "what_happened": f"Yahoo Finance returned no usable price history for {t} (download failed or empty) during this refresh.",
            "affects": (
                f"Affects {info['pillars']} — specifically {info['indicators']}. "
                "The remaining signals inside that pillar are averaged equally, and if an entire pillar goes blank, "
                "the dashboard automatically rescales the remaining active pillars to 100%."
            ),
            "interpret": (
                f"Treat readings involving {info['pillars']} with extra caution today. "
                "Because a key market input is missing, the headline score may shift slightly when it returns."
            ),
            "action": "Wait for the next scheduled update, or click Run workflow (GitHub Actions) / Refresh Latest Data (TPC-Local) to retry.",
        })

    # 2. Stale cache core tickers
    for t in core_stale:
        has_degraded = True
        info = TICKER_IMPACT_MAP.get(t, {"pillars": "Core engine", "indicators": "Multiple market signals", "role": t})
        issues.append({
            "severity": "warn",
            "badge": "Stale Core Cache",
            "title": f"{t} ({info['role']}) fell back to older cached prices",
            "what_happened": f"The live download for {t} failed, so the dashboard kept the previously saved local copy instead of leaving it blank.",
            "affects": f"Affects {info['pillars']} ({info['indicators']}). Today's reading mixes fresh prices for other tickers with older cached data for {t}.",
            "interpret": "Read today's score as approximate until this ticker refreshes with the latest market close.",
            "action": "Re-run the refresh later once Yahoo Finance responds normally.",
        })

    # 3. Inactive / dropped pillars
    inactive_pillars = [
        ps for ps in pillar_status
        if (not ps.get("bot_active", True)) or (not ps.get("top_active", True))
    ]
    if active_pillars < total_pillars or inactive_pillars:
        has_degraded = True
        names = ", ".join(ps.get("pillar", "?") for ps in inactive_pillars) or f"{total_pillars - active_pillars} pillar(s)"
        issues.append({
            "severity": "bad",
            "badge": "Dropped Pillar",
            "title": f"Only {active_pillars} of {total_pillars} pillars are active today ({names})",
            "what_happened": f"One or more required tickers were unavailable or lacked enough history to calculate {names}.",
            "affects": (
                "Both TPC-Bottom and TPC-Top automatically rescale the remaining active pillars so their weights still add up to 100%, "
                "which slightly increases the influence of the remaining pillars."
            ),
            "interpret": "Treat today's score as degraded / less complete than a normal 6/6 reading until the missing pillar returns.",
            "action": "Check the missing ticker card(s) above and re-run the dashboard refresh once Yahoo Finance restores data.",
        })

    # 4. Trimmed trailing session date(s)
    if trimmed_dates:
        has_degraded = True
        for td in trimmed_dates:
            miss_list = trimmed_missing.get(td) or fallback_failed
            miss_str = ", ".join(miss_list[:10]) + ("…" if len(miss_list) > 10 else "")
            if not miss_str:
                miss_str = "multiple ETFs"
            issues.append({
                "severity": "warn",
                "badge": "Session Rolled Back",
                "title": f"Incomplete {td} session trimmed — showing {aligned_date} close",
                "what_happened": (
                    f"Yahoo Finance had posted index data for {td}, but ETF closes ({miss_str}) were still blank "
                    "even after the targeted 1-day fallback retry."
                ),
                "affects": (
                    f"All 6 pillars and TPC-Bottom / TPC-Top / TPC-Matrix rolled back cleanly to {aligned_date} "
                    "so you never see a broken 4/6 pillar score or fake zero/blank reading."
                ),
                "interpret": f"Today's dashboard is showing yesterday's complete close ({aligned_date}), not the newest session ({td}).",
                "action": "Check back after the next scheduled post-close update (or click Run workflow in GitHub Actions) once Yahoo finishes publishing ETF closes.",
            })

    # 5. 1-day yfinance fallback recovered exact closes
    if fallback_filled:
        has_minor = True
        ff_str = ", ".join(fallback_filled[:12]) + (f" (+{len(fallback_filled) - 12} more)" if len(fallback_filled) > 12 else "")
        fb_dt = fallback_date or aligned_date
        issues.append({
            "severity": "info",
            "badge": "Recovered Automatically",
            "title": f"1-day fallback recovered {len(fallback_filled)} ETF close(s) for {fb_dt}",
            "what_happened": (
                f"Yahoo Finance returned blank latest-day rows inside its multi-year download for {len(fallback_filled)} ETF(s) "
                f"({ff_str}), so the dashboard automatically ran a targeted 1-day query for {fb_dt}."
            ),
            "affects": (
                "No negative impact on accuracy. The 1-day query returned Yahoo's official finalized regular-market close "
                "(matching 4:00 PM ET prices) so all 6 pillars and 32 signals stayed fully up to date."
            ),
            "interpret": "Safe to read normally — TPC-Bottom, TPC-Top, TPC-Matrix, and charts reflect the complete session.",
            "action": "Nothing needed. This automatic fallback keeps the dashboard current whenever Yahoo lags on bulk history.",
        })

    # 6. Missing / skipped basket stocks (High-Heat or Defensive)
    for label, miss_list, loaded_n, req_n in [
        ("High-Heat", missing_hh, hh_loaded, hh_req),
        ("Defensive", missing_def, def_loaded, def_req),
    ]:
        if miss_list:
            has_minor = True
            ms = ", ".join(miss_list)
            issues.append({
                "severity": "info",
                "badge": "Basket Ticker Skipped",
                "title": f"{len(miss_list)} {label} basket stock(s) skipped: {ms}",
                "what_happened": f"Yahoo Finance could not load usable price data for {ms} (commonly caused by a delisting, merger, or ticker rename such as SQ → XYZ).",
                "affects": (
                    f"Only the TPC-Heat {label} basket is affected ({loaded_n} of {req_n} stocks loaded). "
                    "Returns and breadth are averaged equally across the remaining active stocks. "
                    "Core TPC-Bottom, TPC-Top, and TPC-Matrix scores are 100% unaffected."
                ),
                "interpret": f"Safe to read normally — the {label} basket is just slightly smaller (1/{req_n} less diversified per skipped ticker).",
                "action": f"Optional: open Settings (or edit baskets.json) and swap out {ms} for an active ticker.",
            })

    if has_degraded:
        overall_status = "Heads Up / Degraded"
        overall_level = "bad"
        summary = (
            "One or more core market feeds are missing, stale, or rolled back to a prior close. "
            "Review the cards below before acting on today's headline readings."
        )
    elif has_minor:
        overall_status = "Minor Note"
        overall_level = "warn"
        summary = (
            "Today's core TPC-Bottom, TPC-Top, TPC-Matrix, and TPC-Heat readings are safe to read normally. "
            "Only minor automatic recoveries or skipped basket tickers occurred (listed below)."
        )
    else:
        overall_status = "All Clear"
        overall_level = "ok"
        summary = (
            "All 24 core market tickers, all 6 pillars, and both TPC-Heat stock baskets loaded cleanly "
            f"for the {aligned_date} close with no fallbacks or skipped symbols."
        )

    checklist = [
        {
            "item": "Core Market Tickers",
            "coverage": f"{core_loaded} / {core_req}",
            "status": "All Clear" if not core_failed and not core_stale else "Heads Up",
            "level": "ok" if not core_failed and not core_stale else "bad",
            "note": "All benchmark, bond, volatility, sector, and macro ETFs loaded." if not core_failed and not core_stale else f"Missing/stale: {', '.join(core_failed + core_stale)}",
        },
        {
            "item": "Active Pillars (P1–P6)",
            "coverage": f"{active_pillars} / {total_pillars}",
            "status": "All Clear" if active_pillars >= total_pillars else "Degraded",
            "level": "ok" if active_pillars >= total_pillars else "bad",
            "note": "Full 6-pillar weighting active on both TPC-Bottom and TPC-Top." if active_pillars >= total_pillars else "Weights auto-rescaled across remaining active pillars.",
        },
        {
            "item": "High-Heat Basket (TPC-Heat)",
            "coverage": f"{hh_loaded} / {hh_req}",
            "status": "All Clear" if not missing_hh else "Minor Note",
            "level": "ok" if not missing_hh else "warn",
            "note": "Full basket loaded." if not missing_hh else f"Skipped: {', '.join(missing_hh)}",
        },
        {
            "item": "Defensive Basket (TPC-Heat)",
            "coverage": f"{def_loaded} / {def_req}",
            "status": "All Clear" if not missing_def else "Minor Note",
            "level": "ok" if not missing_def else "warn",
            "note": "Full basket loaded." if not missing_def else f"Skipped: {', '.join(missing_def)}",
        },
        {
            "item": "Latest Complete Session",
            "coverage": aligned_date,
            "status": "Rolled Back" if trimmed_dates else ("1-Day Fallback OK" if fallback_filled else "All Clear"),
            "level": "bad" if trimmed_dates else ("warn" if fallback_filled else "ok"),
            "note": (
                f"Trimmed incomplete date(s): {', '.join(trimmed_dates)}"
                if trimmed_dates
                else (
                    f"Exact closes recovered automatically for {len(fallback_filled)} ETF(s)."
                    if fallback_filled
                    else "Complete post-close session with no fallback needed."
                )
            ),
        },
    ]

    return {
        "overall_status": overall_status,
        "overall_level": overall_level,
        "summary": summary,
        "issue_count": len(issues),
        "issues": issues,
        "checklist": checklist,
    }
