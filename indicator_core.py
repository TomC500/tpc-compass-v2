"""TPC-Core v2: Unified Turning-Point Compass Engine.

Computes:
- TPC-Bottom (20 indicators, 6 pillars, 0-100 causal rolling percentile, OOS 0.886 AUC)
- TPC-Top (12 indicators, 6 pillars, 0-100 causal rolling percentile, OOS +0.347 IC)
- TPC-Matrix (2x2 regime quadrant: cutoffs Bottom >= 75, Top >= 70)
- Historical TPC-Heat Proxy: XLK / (0.5*XLP + 0.5*XLU) (point-in-time, zero hindsight)
"""
from datetime import datetime, timedelta, timezone
import json
import os
import time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import yfinance as yf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, "data_cache")
CACHE_TTL_SECONDS = 900  # 15 minutes
ET_TZ = ZoneInfo("America/New_York")

SECTORS_9 = ["XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"]
TICKERS = [
    "^GSPC", "SPY", "QQQ",
    *SECTORS_9,
    "HYG", "LQD", "IEF", "TLT",
    "^VIX", "^VIX3M",
    "^TNX",
    "IWM", "UUP", "DBC", "EEM", "GLD",
]

VBOT_WEIGHTS = {
    "P3_Corr": 0.28, "P2_Vol": 0.24, "P1_Credit": 0.19,
    "P5_Breadth": 0.17, "P4_Rates": 0.08, "P6_Cross": 0.04,
}
FRAG_WEIGHTS = {
    "P4_Rates": 0.217, "P6_Cross": 0.217, "P5_Breadth": 0.162,
    "P3_Corr": 0.150, "P2_Vol": 0.128, "P1_Credit": 0.127,
}

PILLAR_TAGS = {
    "P1_Credit": "P1 Credit",
    "P2_Vol": "P2 Vol",
    "P3_Corr": "P3 Corr",
    "P4_Rates": "P4 Rates",
    "P5_Breadth": "P5 Breadth",
    "P6_Cross": "P6 Cross",
}

PILLAR_DESCRIPTIONS = {
    "P1_Credit": "Tracks bond-market stress and divergence between corporate credit (HYG, LQD) and safe Treasuries (IEF).",
    "P2_Vol": "Tracks fear, implied volatility (^VIX), term-structure inversions (^VIX/^VIX3M), and realized swings.",
    "P3_Corr": "Tracks whether the 9 US market sectors are crashing together in panic or moving separately in calm trading.",
    "P4_Rates": "Tracks 10-year Treasury yields (^TNX) and long-bond (TLT) volatility/drawdowns.",
    "P5_Breadth": "Tracks market participation (% sectors > 50d MA), small-cap leadership (IWM/SPY), and defensive rotation (XLU/XLK).",
    "P6_Cross": "Tracks global macro proxies: commodities (DBC), emerging markets (EEM), gold (GLD), and the US dollar (UUP).",
}


def _safe_name(t: str) -> str:
    return t.replace("^", "IDX_").replace("-", "_")


def _now_stamps() -> tuple[str, str]:
    now_utc = datetime.now(timezone.utc)
    now_et = now_utc.astimezone(ET_TZ)
    return now_utc.strftime("%Y-%m-%d %H:%M UTC"), now_et.strftime("%Y-%m-%d %I:%M %p %Z")


def bottom_status(sc: float) -> str:
    if sc is None or not np.isfinite(sc):
        return "No Data"
    if sc >= 90:
        return "Extreme"
    if sc >= 80:
        return "Strong"
    if sc >= 70:
        return "Watch"
    if sc >= 50:
        return "Elevated"
    return "Calm"


def top_status(sc: float) -> str:
    if sc is None or not np.isfinite(sc):
        return "No Data"
    if sc >= 85:
        return "Extreme"
    if sc >= 75:
        return "High"
    if sc >= 65:
        return "Caution"
    if sc >= 50:
        return "Moderate"
    return "Low"


def tpc_matrix(bot: float, top: float) -> tuple[str, str]:
    hi_b = bot >= 75
    hi_t = top >= 70
    if hi_b and not hi_t:
        return "Rebound Zone", "Heavy panic selling active (>=75) — scale in gradually instead of going all-in day one (avg +3.47% 63d)."
    if hi_t and not hi_b:
        return "Fragile / Caution", "Warning zone active (>=70) — trim risk or tighten stops instead of chasing rallies (avg -0.37% 21d)."
    if hi_b and hi_t:
        return "Conflicted", "Rare clash between heavy panic selling and market fragility — keep position sizes smaller until one clears."
    return "Neutral / Trend", "Normal weather — stick to your regular plan; neither extreme trigger is active (~79.5% of days, avg +1.67% 63d)."


def _is_cache_fresh(meta: dict, ttl_seconds: int = CACHE_TTL_SECONDS) -> bool:
    iso = meta.get("fetched_epoch")
    if iso is None:
        return False
    age = datetime.now(timezone.utc).timestamp() - float(iso)
    return age < ttl_seconds


def _extract_ohlc_close(raw, ticker: str):
    """Safely extract Close series and optional OHLC DataFrame across yfinance MultiIndex layouts."""
    if raw is None or raw.empty:
        return None, None
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        lvl0 = set(map(str, df.columns.get_level_values(0)))
        lvl1 = set(map(str, df.columns.get_level_values(1)))
        if "Close" in lvl0:
            df.columns = df.columns.get_level_values(0)
        elif "Close" in lvl1:
            df.columns = df.columns.get_level_values(1)
        else:
            df.columns = df.columns.get_level_values(0)
    if "Close" not in df.columns:
        return None, None
    s = pd.to_numeric(df["Close"], errors="coerce").dropna().copy()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if len(s) == 0:
        return None, None
    ohlc = None
    if ticker == "^GSPC" and all(c in df.columns for c in ["Open", "High", "Low", "Close"]):
        o = df[["Open", "High", "Low", "Close"]].apply(pd.to_numeric, errors="coerce").dropna().copy()
        o.index = pd.to_datetime(o.index).tz_localize(None)
        o = o[~o.index.duplicated(keep="last")].sort_index()
        if len(o) > 0:
            ohlc = o
    return s, ohlc


def _download_ticker_with_retry(t: str, start: str, end_str: str, retries: int = 2):
    for attempt in range(retries + 1):
        try:
            raw = yf.download(
                t,
                start=start,
                end=end_str,
                auto_adjust=True,
                prepost=False,
                progress=False,
                threads=False,
            )
            s, ohlc = _extract_ohlc_close(raw, t)
            if s is not None and len(s) > 0:
                return s, ohlc
        except Exception:
            pass
        if attempt < retries:
            time.sleep(1.0 * (attempt + 1))
    return None, None


def fetch_prices(start="2000-01-01", force_refresh=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    meta_path = os.path.join(CACHE_DIR, "meta.json")
    cached_meta = {}
    if os.path.exists(meta_path):
        try:
            cached_meta = json.load(open(meta_path, encoding="utf-8"))
        except Exception:
            cached_meta = {}

    need_dl = force_refresh or not _is_cache_fresh(cached_meta)
    end_str = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d")

    smap = {}
    spx_ohlc_path = os.path.join(CACHE_DIR, "IDX_GSPC_ohlc.csv")
    spx_ohlc = None
    diag_lines = []
    ticker_statuses = {}
    core_failed = []
    core_stale = []

    for t in TICKERS:
        cp = os.path.join(CACHE_DIR, f"{_safe_name(t)}.csv")
        if os.path.exists(cp) and not need_dl and (t != "^GSPC" or os.path.exists(spx_ohlc_path)):
            smap[t] = pd.read_csv(cp, index_col=0, parse_dates=True)["Close"]
            if t == "^GSPC" and os.path.exists(spx_ohlc_path):
                spx_ohlc = pd.read_csv(spx_ohlc_path, index_col=0, parse_dates=True)
            ticker_statuses[t] = "CACHE"
            diag_lines.append(f"  {t:8s} CACHE   rows={len(smap[t]):5d}  last={smap[t].index[-1].date()}")
            continue

        s, ohlc = _download_ticker_with_retry(t, start, end_str, retries=2)
        if s is not None:
            s.to_frame("Close").to_csv(cp)
            smap[t] = s
            if t == "^GSPC" and ohlc is not None:
                ohlc.to_csv(spx_ohlc_path)
                spx_ohlc = ohlc
            ticker_statuses[t] = "OK"
            diag_lines.append(f"  {t:8s} OK      rows={len(s):5d}  last={s.index[-1].date()}")
            continue

        if os.path.exists(cp):
            smap[t] = pd.read_csv(cp, index_col=0, parse_dates=True)["Close"]
            if t == "^GSPC" and os.path.exists(spx_ohlc_path):
                spx_ohlc = pd.read_csv(spx_ohlc_path, index_col=0, parse_dates=True)
            ticker_statuses[t] = "STALE"
            core_stale.append(t)
            diag_lines.append(f"  {t:8s} STALE   rows={len(smap[t]):5d}  last={smap[t].index[-1].date()}")
        else:
            ticker_statuses[t] = "MISSING"
            core_failed.append(t)
            diag_lines.append(f"  {t:8s} MISSING")

    if "^GSPC" not in smap:
        raise RuntimeError("Could not load ^GSPC from Yahoo Finance or local cache.")

    idx = smap["^GSPC"].index
    C = pd.DataFrame({t: s.reindex(idx) for t, s in smap.items()}, index=idx)

    # Targeted single-day fallback: Yahoo Finance often returns Close=NaN for ETFs on the
    # latest trading day inside multi-year downloads while publishing the finalized official
    # regular-market Close inside a 1-day [d, d+1) query (matching regularMarketPrice).
    backfilled_notes = []
    fallback_date = None
    fallback_filled = []
    fallback_failed = []
    if len(C) > 5:
        baseline_non_na = int(C.iloc[-20:-1].notna().sum(axis=1).median())
        min_required = max(1, baseline_non_na - 1)
        last_dt = C.index[-1]
        missing_last = [t for t in C.columns if pd.isna(C.loc[last_dt, t])]
        if missing_last and int(C.loc[last_dt].notna().sum()) < min_required:
            d_str = last_dt.strftime("%Y-%m-%d")
            d_next_str = (last_dt + timedelta(days=1)).strftime("%Y-%m-%d")
            try:
                raw_1d = yf.download(
                    missing_last,
                    start=d_str,
                    end=d_next_str,
                    auto_adjust=True,
                    prepost=False,
                    progress=False,
                    threads=True,
                )
                filled_count = 0
                if raw_1d is not None and not raw_1d.empty:
                    for t in missing_last:
                        s1d = None
                        if isinstance(raw_1d.columns, pd.MultiIndex):
                            if "Close" in raw_1d.columns.get_level_values(0) and t in raw_1d.columns.get_level_values(1):
                                s1d = raw_1d.xs("Close", axis=1, level=0)[t]
                            elif t in raw_1d.columns.get_level_values(0) and "Close" in raw_1d.columns.get_level_values(1):
                                s1d = raw_1d.xs(t, axis=1, level=0)["Close"]
                        elif "Close" in raw_1d.columns and len(missing_last) == 1:
                            s1d = raw_1d["Close"]
                        if s1d is None or len(s1d) == 0:
                            continue
                        s1d = pd.to_numeric(s1d, errors="coerce").dropna()
                        s1d.index = pd.to_datetime(s1d.index).tz_localize(None)
                        if last_dt in s1d.index:
                            val = float(s1d.loc[last_dt])
                            if np.isfinite(val) and val > 0:
                                C.loc[last_dt, t] = val
                                smap[t] = pd.concat([smap[t], pd.Series([val], index=[last_dt])]).sort_index()
                                smap[t] = smap[t][~smap[t].index.duplicated(keep="last")]
                                cp = os.path.join(CACHE_DIR, f"{_safe_name(t)}.csv")
                                smap[t].to_frame("Close").to_csv(cp)
                                ticker_statuses[t] = "FALLBACK_1D"
                                fallback_filled.append(t)
                                filled_count += 1
                fallback_date = d_str
                fallback_failed = [t for t in missing_last if t not in fallback_filled]
                if filled_count > 0:
                    backfilled_notes.append(f"{d_str}: filled {filled_count}/{len(missing_last)} ETF closes via 1-day yfinance query")
            except Exception as exc:
                backfilled_notes.append(f"{d_str}: 1-day fallback skipped ({exc})")

    # Trim any trailing partial date where Yahoo Finance has published index closes
    # (^GSPC/^VIX/^TNX) before ETF closes (SPY/HYG/SPDRs/DBC/etc. return Close=NaN).
    trimmed_dates = []
    trimmed_missing = {}
    if len(C) > 5:
        baseline_non_na = int(C.iloc[-20:-1].notna().sum(axis=1).median())
        min_required = max(1, baseline_non_na - 1)
        while len(C) > 1 and int(C.iloc[-1].notna().sum()) < min_required:
            t_dt = str(C.index[-1].date())
            trimmed_dates.append(t_dt)
            trimmed_missing[t_dt] = [t for t in C.columns if pd.isna(C.iloc[-1][t])]
            C = C.iloc[:-1]

    print(f"[TPC-Core] Ticker fetch summary ({len(smap)}/{len(TICKERS)} loaded, pandas={pd.__version__}, yfinance={yf.__version__}):")
    for line in diag_lines:
        print(line)
    for note in backfilled_notes:
        print(f"[TPC-Core] NOTE: Single-day fallback {note}.")
    if trimmed_dates:
        print(
            f"[TPC-Core] NOTE: Trimmed incomplete trailing date(s) {trimmed_dates} "
            f"(ETF Close=NaN on Yahoo Finance); aligned to latest complete close {C.index[-1].date()} "
            f"with {int(C.iloc[-1].notna().sum())}/{len(C.columns)} tickers populated."
        )

    prev_dh = cached_meta.get("data_health", {}) if isinstance(cached_meta.get("data_health"), dict) else {}
    if need_dl or not cached_meta.get("fetched_at_utc"):
        data_health = {
            "core_requested": len(TICKERS),
            "core_loaded": [t for t in TICKERS if t in smap],
            "core_failed": core_failed,
            "core_stale": core_stale,
            "fallback_date": fallback_date,
            "fallback_filled": fallback_filled,
            "fallback_failed": fallback_failed,
            "trimmed_dates": trimmed_dates,
            "trimmed_missing": trimmed_missing,
            "aligned_date": str(C.index[-1].date()),
            "ticker_statuses": ticker_statuses,
        }
        fetched_utc, fetched_et = _now_stamps()
        meta = {
            "fetched_epoch": datetime.now(timezone.utc).timestamp(),
            "fetched_at_utc": fetched_utc,
            "fetched_at_et": fetched_et,
            "last_market_date": str(C.index[-1].date()),
            "rows": int(len(C)),
            "data_health": data_health,
        }
        json.dump(meta, open(meta_path, "w", encoding="utf-8"), indent=2)
    else:
        meta = dict(cached_meta)
        meta["last_market_date"] = str(C.index[-1].date())
        meta["rows"] = int(len(C))
        meta["data_health"] = {
            "core_requested": len(TICKERS),
            "core_loaded": [t for t in TICKERS if t in smap],
            "core_failed": core_failed,
            "core_stale": core_stale,
            "fallback_date": prev_dh.get("fallback_date") if prev_dh.get("aligned_date") == str(C.index[-1].date()) else fallback_date,
            "fallback_filled": prev_dh.get("fallback_filled", []) if prev_dh.get("aligned_date") == str(C.index[-1].date()) else fallback_filled,
            "fallback_failed": prev_dh.get("fallback_failed", []) if prev_dh.get("aligned_date") == str(C.index[-1].date()) else fallback_failed,
            "trimmed_dates": trimmed_dates or prev_dh.get("trimmed_dates", []),
            "trimmed_missing": trimmed_missing or prev_dh.get("trimmed_missing", {}),
            "aligned_date": str(C.index[-1].date()),
            "ticker_statuses": ticker_statuses,
        }

    if spx_ohlc is not None:
        spx_ohlc = spx_ohlc.reindex(C.index).ffill()
    return C, meta, spx_ohlc

def _z(s, w=63):
    mu = s.rolling(w, min_periods=max(10, w // 3)).mean()
    sd = s.rolling(w, min_periods=max(10, w // 3)).std().replace(0, np.nan)
    return (s - mu) / sd


def _dd(s, w=63):
    return s / s.rolling(w, min_periods=max(5, w // 4)).max().replace(0, np.nan) - 1.0


def _rsi(s, p=14):
    d = s.diff()
    g = d.clip(lower=0.0).ewm(alpha=1.0 / p, min_periods=p, adjust=False).mean()
    l = (-d.clip(upper=0.0)).ewm(alpha=1.0 / p, min_periods=p, adjust=False).mean()
    return 100.0 - 100.0 / (1.0 + g / l.replace(0, np.nan))


def _rv(s, w=21):
    return s.pct_change(fill_method=None).rolling(w, min_periods=max(5, w // 2)).std() * np.sqrt(252.0)


def _ratio(a, b):
    return a / b.replace(0, np.nan)


def _pct(s, direction=1.0, w=504):
    clean = (s * direction).astype(float).replace([np.inf, -np.inf], np.nan)
    return clean.rolling(w, min_periods=126).rank(pct=True) * 100.0


def _avg_pw_corr(df_r, w):
    ew = df_r.mean(axis=1)
    var_ew = ew.rolling(w, min_periods=max(5, w // 2)).var()
    avg_v = df_r.rolling(w, min_periods=max(5, w // 2)).var().mean(axis=1)
    n_c = df_r.notna().sum(axis=1).replace(0, np.nan)
    return ((n_c * (var_ew / avg_v.replace(0, np.nan)) - 1.0) / (n_c - 1.0)).clip(-1.0, 1.0)


def compute_tpc_core(force_refresh=False) -> dict:
    C, meta, spx_ohlc = fetch_prices(force_refresh=force_refresh)
    spx, spy = C["^GSPC"], C["SPY"]
    sec_c = C[SECTORS_9]
    sec_r = sec_c.pct_change(fill_method=None)
    c21 = _avg_pw_corr(sec_r, 21)
    c42 = _avg_pw_corr(sec_r, 42)
    c63 = _avg_pw_corr(sec_r, 63)
    b50 = (sec_c > sec_c.rolling(50).mean()).where(sec_c.rolling(50).mean().notna()).mean(axis=1)
    spx_near_hi = (spx / spx.rolling(63).max()).clip(0.8, 1.0)

    heat_proxy = _ratio(C["XLK"], 0.5 * C["XLP"] + 0.5 * C["XLU"])
    heat_proxy_norm = heat_proxy / heat_proxy.iloc[0] * 100.0

    # --- TPC-Bottom (20 indicators across 6 pillars) ---
    vb_ind = {
        "P1_Credit": [
            ("HYG / SPY 63d Z-score", "HYG, SPY", _z(_ratio(C["HYG"], spy), 63), +1,
             "Junk bonds holding up vs. stocks (how extreme vs. normal) hints selling pressure is easing."),
            ("HYG / IEF 63d Drawdown", "HYG, IEF", _dd(_ratio(C["HYG"], C["IEF"]), 63), -1,
             "Big drop in junk bonds vs. safe Treasuries highlights heavy forced selling."),
            ("HYG–SPY 21d Correlation", "HYG, SPY", C["HYG"].pct_change(fill_method=None).rolling(21).corr(spy.pct_change(fill_method=None)), +1,
             "Junk bonds and stocks moving in lockstep signals broad panic selling."),
            ("LQD / IEF 63d Drawdown", "LQD, IEF", _dd(_ratio(C["LQD"], C["IEF"]), 63), -1,
             "Investment-grade spread stress (available since Feb 2003)."),
        ],
        "P2_Vol": [
            ("SPY 63d Realized Vol", "SPY", _rv(spy, 63), +1,
             "Elevated quarter-long volatility marks deep fear regimes near troughs."),
            ("VIX Level", "^VIX", C["^VIX"], +1,
             "High implied S&P 500 volatility reflects peak investor panic."),
            ("VIX / VIX3M Ratio", "^VIX, ^VIX3M", _ratio(C["^VIX"], C["^VIX3M"]), +1,
             "Ratio > 1.0 means short-term fear > 3-month fear — classic sharp panic."),
            ("SPY 21d Realized Vol", "SPY", _rv(spy, 21), +1,
             "Short-term realized shock spikes accompany sharp V-shaped bottoms."),
        ],
        "P3_Corr": [
            ("Sector 21d Avg Correlation", "9 SPDRs", c21, +1,
             "When all 9 sectors sell off in lockstep, macro liquidation is near peak."),
            ("Sector 42d Avg Correlation", "9 SPDRs", c42, +1,
             "Two-month correlation surge confirms broad, non-discriminating fear."),
            ("Corr × Vol Panic Product", "9 SPDRs, SPY", c21.clip(0) * _rv(spy, 21), +1,
             "Combines stocks moving together with big daily swings to confirm heavy panic selling."),
        ],
        "P4_Rates": [
            ("TLT 21d Realized Vol", "TLT", _rv(C["TLT"], 21), +1,
             "Violent Treasury swings signal policy/growth shocks driving equity lows."),
            ("10Y Yield 252d Z-score", "^TNX", _z(C["^TNX"], 252), -1,
             "Sharp drop in 10Y yields reflects flight-to-safety panic."),
            ("SPY–TLT 21d Return Gap", "SPY, TLT", spy.pct_change(21, fill_method=None) - C["TLT"].pct_change(21, fill_method=None), -1,
             "Stocks lagging safe bonds sharply over 1 month signals a heavy risk-off selloff."),
        ],
        "P5_Breadth": [
            ("S&P 500 63d Drawdown", "^GSPC", _dd(spx, 63), -1,
             "Deeper quarterly pullback increases V-bottom rebound odds."),
            ("% Sectors > 50d MA", "9 SPDRs", b50, -1,
             "Most sectors trading below their 50-day average signals widespread selling."),
            ("S&P 500 14d RSI", "^GSPC", _rsi(spx, 14), -1,
             "Short-term stretched downside (lower RSI means more oversold, higher rebound score)."),
        ],
        "P6_Cross": [
            ("Commodities 63d Z-score", "DBC", _z(C["DBC"], 63), -1,
             "Sharp commodity drops reflect global deflationary growth scares."),
            ("Emerging Mkts 14d RSI", "EEM", _rsi(C["EEM"], 14), -1,
             "Global risk-off oversold reading in EM equities."),
            ("GLD / SPY 63d Z-score", "GLD, SPY", _z(_ratio(C["GLD"], spy), 63), +1,
             "Surge in gold relative to stocks flags acute safe-haven fear."),
        ],
    }

    # --- TPC-Top (12 orthogonal indicators across 6 pillars) ---
    fr_ind = {
        "P1_Credit": [
            ("HYG Negative Divergence", "^GSPC, HYG", spx_near_hi - _ratio(C["HYG"], C["HYG"].rolling(63).max()), +1,
             "S&P 500 near 63d highs while junk bonds weaken beneath the surface."),
            ("SPY vs LQD/IEF 42d Gap", "^GSPC, LQD, IEF", spx.pct_change(42, fill_method=None) - _ratio(C["LQD"], C["IEF"]).pct_change(42, fill_method=None), +1,
             "Equities sprinting ahead of investment-grade credit spreads."),
        ],
        "P2_Vol": [
            ("VIX3M / VIX Contango", "^VIX3M, ^VIX", _ratio(C["^VIX3M"], C["^VIX"]), +1,
             "Calm market / cheap hedges — investors paying little for near-term protection."),
            ("Low VIX 126d Z-score", "^VIX", -_z(C["^VIX"], 126), +1,
             "Unusually quiet VIX vs. past 6 months (how extreme vs. normal) leaves markets lightly hedged."),
        ],
        "P3_Corr": [
            ("Low 21d Sector Corr", "9 SPDRs", -c21, +1,
             "Stocks moving separately in very calm trading can mean investors are overly relaxed."),
            ("Low 63d Corr Z-score", "9 SPDRs", -_z(c63, 126), +1,
             "Months of unusually separate sector moves (how extreme vs. normal) can precede sudden drops."),
        ],
        "P4_Rates": [
            ("10Y Yield 63d Surge", "^TNX", C["^TNX"].diff(63), +1,
             "Fast-rising bond yields tighten financial conditions for equity multiples."),
            ("TLT 126d Bond Drawdown", "TLT", -_dd(C["TLT"], 126), +1,
             "Persistent bond losses signal rate-driven macro headwinds."),
        ],
        "P5_Breadth": [
            ("IWM / SPY 42d Weakness", "IWM, SPY", -_ratio(C["IWM"], spy).pct_change(42, fill_method=None), +1,
             "Small caps lagging large caps signals narrowing rally leadership."),
            ("XLU / XLK 63d Z-score", "XLU, XLK", _z(_ratio(C["XLU"], C["XLK"]), 63), +1,
             "Utilities quietly beating Tech hints at stealth defensive rotation."),
        ],
        "P6_Cross": [
            ("EEM / SPY 42d Weakness", "EEM, SPY", -_ratio(C["EEM"], spy).pct_change(42, fill_method=None), +1,
             "Global/EM risk lagging US equities points to tightening global liquidity."),
            ("US Dollar 63d Z-score", "UUP", _z(C["UUP"], 63), +1,
             "Rising dollar squeezes global liquidity and multinational earnings."),
        ],
    }

    vb_p_dict = {}
    fr_p_dict = {}
    indicator_rows = []

    for pk in ["P1_Credit", "P2_Vol", "P3_Corr", "P4_Rates", "P5_Breadth", "P6_Cross"]:
        vb_cols = {}
        for name, ticks, raw_s, direc, desc in vb_ind[pk]:
            p_s = _pct(raw_s, direc)
            vb_cols[name] = p_s
            latest_raw = raw_s.iloc[-1] if len(raw_s) else np.nan
            latest_pct = p_s.iloc[-1] if len(p_s) else np.nan
            indicator_rows.append({
                "side": "TPC-Bottom",
                "pillar": PILLAR_TAGS[pk],
                "indicator": name,
                "tickers": ticks,
                "direction": "Higher raw -> higher score" if direc > 0 else "Lower raw -> higher score",
                "raw": round(float(latest_raw), 3) if pd.notna(latest_raw) else None,
                "score": round(float(latest_pct), 1) if pd.notna(latest_pct) else None,
                "status": bottom_status(latest_pct),
                "meaning": desc,
            })
        vb_p_dict[pk] = pd.DataFrame(vb_cols, index=C.index).mean(axis=1)

        fr_cols = {}
        for name, ticks, raw_s, direc, desc in fr_ind[pk]:
            p_s = _pct(raw_s, direc)
            fr_cols[name] = p_s
            latest_raw = raw_s.iloc[-1] if len(raw_s) else np.nan
            latest_pct = p_s.iloc[-1] if len(p_s) else np.nan
            indicator_rows.append({
                "side": "TPC-Top",
                "pillar": PILLAR_TAGS[pk],
                "indicator": name,
                "tickers": ticks,
                "direction": "Higher raw -> higher score" if direc > 0 else "Lower raw -> higher score",
                "raw": round(float(latest_raw), 3) if pd.notna(latest_raw) else None,
                "score": round(float(latest_pct), 1) if pd.notna(latest_pct) else None,
                "status": top_status(latest_pct),
                "meaning": desc,
            })
        fr_p_dict[pk] = pd.DataFrame(fr_cols, index=C.index).mean(axis=1)

    vb_p = pd.DataFrame(vb_p_dict, index=C.index)
    fr_p = pd.DataFrame(fr_p_dict, index=C.index)

    def _agg(P, wdict):
        ws = pd.Series(wdict)
        den = P.notna().mul(ws, axis=1).sum(axis=1).replace(0, np.nan)
        return P.mul(ws, axis=1).sum(axis=1, min_count=1) / den

    tpc_bot = _agg(vb_p, VBOT_WEIGHTS)
    tpc_top = _agg(fr_p, FRAG_WEIGHTS)
    active = vb_p.notna().sum(axis=1)
    vstart = active[active >= 4].index[0]

    df = pd.DataFrame({
        "SPX": spx,
        "TPC_Bottom": tpc_bot,
        "TPC_Top": tpc_top,
        "Heat_Proxy": heat_proxy_norm,
        "Active_Pillars": active,
    }).loc[vstart:].dropna(subset=["TPC_Bottom", "TPC_Top"])

    dt = df.index[-1]
    dt_prev = df.index[-2] if len(df) >= 2 else dt
    mat_name, mat_desc = tpc_matrix(df["TPC_Bottom"].iloc[-1], df["TPC_Top"].iloc[-1])

    pillar_rows = []
    for k in ["P1_Credit", "P2_Vol", "P3_Corr", "P4_Rates", "P5_Breadth", "P6_Cross"]:
        bv = vb_p.loc[dt, k]
        bv_p = vb_p.loc[dt_prev, k]
        tv = fr_p.loc[dt, k]
        tv_p = fr_p.loc[dt_prev, k]
        b_delta = (float(bv) - float(bv_p)) if (pd.notna(bv) and pd.notna(bv_p)) else None
        t_delta = (float(tv) - float(tv_p)) if (pd.notna(tv) and pd.notna(tv_p)) else None
        pillar_rows.append({
            "key": k,
            "pillar": PILLAR_TAGS[k],
            "description": PILLAR_DESCRIPTIONS[k],
            "bot_wt": f"{int(round(VBOT_WEIGHTS[k]*100))}%",
            "bot_wt_num": round(VBOT_WEIGHTS[k] * 100, 1),
            "bot_score": round(float(bv), 1) if pd.notna(bv) else None,
            "bot_prev": round(float(bv_p), 1) if pd.notna(bv_p) else None,
            "bot_delta": round(b_delta, 1) if b_delta is not None else None,
            "bot_status": bottom_status(bv),
            "top_wt": f"{int(round(FRAG_WEIGHTS[k]*100))}%",
            "top_wt_num": round(FRAG_WEIGHTS[k] * 100, 1),
            "top_score": round(float(tv), 1) if pd.notna(tv) else None,
            "top_prev": round(float(tv_p), 1) if pd.notna(tv_p) else None,
            "top_delta": round(t_delta, 1) if t_delta is not None else None,
            "top_status": top_status(tv),
        })

    # Recent discrete regime trigger alerts (15-trading-day cooldown per side)
    n_rows = len(df)
    spx_vals = df["SPX"].values
    bot_vals = df["TPC_Bottom"].values
    top_vals = df["TPC_Top"].values
    idx_dates = df.index
    alerts = []
    last_bot_i = -999
    last_top_i = -999
    for i in range(1, n_rows):
        if bot_vals[i] >= 75.0 and bot_vals[i - 1] < 75.0 and (i - last_bot_i) >= 15:
            last_bot_i = i
            f21 = f"{(spx_vals[i + 21] / spx_vals[i] - 1.0) * 100.0:+.2f}%" if (i + 21) < n_rows else "Pending"
            f63 = f"{(spx_vals[i + 63] / spx_vals[i] - 1.0) * 100.0:+.2f}%" if (i + 63) < n_rows else "Pending"
            alerts.append({
                "date": str(idx_dates[i].date()),
                "signal": "TPC-Bottom ≥75 (Rebound)",
                "score": round(float(bot_vals[i]), 1),
                "spx": round(float(spx_vals[i]), 2),
                "fwd_21d": f21,
                "fwd_63d": f63,
            })
        if top_vals[i] >= 70.0 and top_vals[i - 1] < 70.0 and (i - last_top_i) >= 15:
            last_top_i = i
            f21 = f"{(spx_vals[i + 21] / spx_vals[i] - 1.0) * 100.0:+.2f}%" if (i + 21) < n_rows else "Pending"
            f63 = f"{(spx_vals[i + 63] / spx_vals[i] - 1.0) * 100.0:+.2f}%" if (i + 63) < n_rows else "Pending"
            alerts.append({
                "date": str(idx_dates[i].date()),
                "signal": "TPC-Top ≥70 (Caution)",
                "score": round(float(top_vals[i]), 1),
                "spx": round(float(spx_vals[i]), 2),
                "fwd_21d": f21,
                "fwd_63d": f63,
            })
    recent_alerts = list(reversed(alerts[-15:]))

    return {
        "df": df,
        "spx_ohlc": spx_ohlc.reindex(df.index) if spx_ohlc is not None else None,
        "latest_date": str(dt.date()),
        "fetched_at_utc": meta.get("fetched_at_utc", "Unknown"),
        "fetched_at_et": meta.get("fetched_at_et", "Unknown"),
        "latest_spx": float(df["SPX"].iloc[-1]),
        "latest_spx_chg": float((df["SPX"].iloc[-1] / df["SPX"].iloc[-2] - 1.0) * 100),
        "latest_bottom": float(df["TPC_Bottom"].iloc[-1]),
        "latest_bottom_prev": float(df["TPC_Bottom"].iloc[-2]),
        "latest_bottom_status": bottom_status(df["TPC_Bottom"].iloc[-1]),
        "latest_top": float(df["TPC_Top"].iloc[-1]),
        "latest_top_prev": float(df["TPC_Top"].iloc[-2]),
        "latest_top_status": top_status(df["TPC_Top"].iloc[-1]),
        "latest_active": int(df["Active_Pillars"].iloc[-1]),
        "matrix_name": mat_name,
        "matrix_desc": mat_desc,
        "pillar_rows": pillar_rows,
        "indicator_rows": indicator_rows,
        "recent_alerts": recent_alerts,
        "data_health": {
            **(meta.get("data_health", {}) if isinstance(meta.get("data_health"), dict) else {}),
            "aligned_date": str(dt.date()),
            "active_pillars": int(df["Active_Pillars"].iloc[-1]),
            "total_pillars": 6,
            "pillar_status": [
                {
                    "key": pr["key"],
                    "pillar": pr["pillar"],
                    "bot_active": pr["bot_score"] is not None,
                    "top_active": pr["top_score"] is not None,
                    "bot_wt": pr["bot_wt"],
                    "top_wt": pr["top_wt"],
                }
                for pr in pillar_rows
            ],
        },
    }


if __name__ == "__main__":
    r = compute_tpc_core(force_refresh=True)
    print(
        f"TPC-Core v2 OK | Close {r['latest_date']} | Fetched {r['fetched_at_utc']} ({r['fetched_at_et']}) | "
        f"SPX {r['latest_spx']:,.2f} ({r['latest_spx_chg']:+.2f}%) | "
        f"TPC-Bottom {r['latest_bottom']:.1f} ({r['latest_bottom_status']}) | "
        f"TPC-Top {r['latest_top']:.1f} ({r['latest_top_status']}) | "
        f"TPC-Matrix: {r['matrix_name']} | Indicators: {len(r['indicator_rows'])}"
    )
