"""Real historical visual pattern examples for Chart 2 (TPC-Bottom & TPC-Top).

Generates 6 publication-grade 2-panel matplotlib PNGs directly from the live
2000-2026 indicator_core.py DataFrame (zero fabricated curves) and encodes
them as base64 data URIs for standalone HTML embedding + raw PNG bytes for Streamlit.
"""
import base64
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PATTERNS = [
    {
        "id": "spike_hook",
        "title": "Panic Spike & Hook Down",
        "badge": "Rebound Classic",
        "badge_cls": "b-green",
        "start": "2020-02-01",
        "end": "2020-06-30",
        "short_desc": "Mar 2020 COVID V-bottom · Bottom spikes to 99.5, then hooks down",
        "takeaway": (
            "When TPC-Bottom rockets past 90 and hooks back downward while TPC-Top collapses, "
            "forced selling is usually exhausting. Waiting for the hook down helps avoid catching a falling knife too early."
        ),
        "mode": "bot_peak",
        "callout": "Bot peaks at {bmax:.1f}\nthen hooks down",
    },
    {
        "id": "slow_climb_top",
        "title": "Slow Climb Warning (TPC-Top)",
        "badge": "Caution Build",
        "badge_cls": "b-amber",
        "start": "2021-09-01",
        "end": "2022-04-30",
        "short_desc": "Late 2021–Mar 2022 · Top grinds up to 83.4 before drawdown",
        "takeaway": (
            "Tops rarely spike overnight. A steady climb in TPC-Top toward 70–85 warns that rates, "
            "credit, or narrow breadth are quietly weakening beneath the index—favor caution over chasing rallies."
        ),
        "mode": "top_peak",
        "callout": "Top climbs to {tmax:.1f}\n(pre-drop warning)",
    },
    {
        "id": "bot_cross_top",
        "title": "Bottom Crosses Above Top",
        "badge": "Regime Flip",
        "badge_cls": "b-green",
        "start": "2018-09-01",
        "end": "2019-02-28",
        "short_desc": "Q4 2018 selloff · Flips from Top 72.8 to Bottom 96.4 at low",
        "takeaway": (
            "A sharp flip where TPC-Bottom crosses decisively above TPC-Top signals a handoff "
            "from calm fragility into real panic—turning the focus from defensive trimming toward rebound watch."
        ),
        "mode": "cross_b_over_t",
        "callout": "Bottom crosses\nabove Top → {bmax:.1f}",
    },
    {
        "id": "top_cross_bot",
        "title": "Top Crosses Above Bottom",
        "badge": "Complacency Shift",
        "badge_cls": "b-amber",
        "start": "2017-10-01",
        "end": "2018-03-31",
        "short_desc": "Late 2017–Feb 2018 · Top crosses up to 72.6 before air-pocket",
        "takeaway": (
            "When TPC-Top climbs above TPC-Bottom and stays elevated for weeks while stocks drift up, "
            "markets are becoming unhedged and fragile—vulnerable to sudden air-pockets like Feb 2018."
        ),
        "mode": "top_peak",
        "callout": "Top leads calmly\n({tmax:.1f}) pre-drop",
    },
    {
        "id": "both_high",
        "title": "Both High (Conflicted / Whipsaw)",
        "badge": "Early-Fire Lesson",
        "badge_cls": "b-red",
        "start": "2008-08-01",
        "end": "2009-04-15",
        "short_desc": "2008 Financial Crisis · Both elevated (36d >=55) before final low",
        "takeaway": (
            "During deep bank-crisis slides like 2008, both lines stay elevated together and B75 triggers "
            "can fire months before the final trough. Keep sizing conservative until volatility actually subsides."
        ),
        "mode": "both_high",
        "callout": "Repeated panic\n(Bot {bmax:.1f}) early!",
    },
    {
        "id": "both_quiet",
        "title": "Both Quiet (Normal Trend)",
        "badge": "Healthy Drift",
        "badge_cls": "b-blue",
        "start": "2024-01-01",
        "end": "2024-06-30",
        "short_desc": "H1 2024 rally · Calm scores, S&P +15.1% smooth climb",
        "takeaway": (
            "Most trading days look like this: both signals stay below the 70/75 warning lines. "
            "When neither alarm is ringing, the compass simply confirms normal trending conditions."
        ),
        "mode": "quiet",
        "callout": "Both lines quiet\n(<70/75 triggers)",
    },
]


def _render_pattern_png(df: pd.DataFrame, spec: dict) -> tuple[bytes, dict]:
    sub = df.loc[spec["start"]:spec["end"]].dropna(subset=["SPX", "TPC_Bottom", "TPC_Top"])
    if len(sub) < 10:
        return b"", {}

    dates = sub.index
    spx = sub["SPX"]
    bot = sub["TPC_Bottom"]
    top = sub["TPC_Top"]

    bmax_dt = bot.idxmax()
    bmax = float(bot.loc[bmax_dt])
    tmax_dt = top.idxmax()
    tmax = float(top.loc[tmax_dt])
    spx_chg = (float(spx.iloc[-1]) / float(spx.iloc[0]) - 1.0) * 100.0

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#cbd5e1", "axes.linewidth": 0.8})
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(7.6, 4.7), dpi=135, sharex=True,
        gridspec_kw={"height_ratios": [1.0, 1.15], "hspace": 0.16},
    )
    fig.patch.set_facecolor("#ffffff")

    # Top panel: S&P 500
    ax1.set_facecolor("#fbfcfd")
    ax1.plot(dates, spx, color="#0f172a", linewidth=1.9, label="S&P 500")
    ax1.fill_between(dates, spx, spx.min() * 0.992, color="#94a3b8", alpha=0.12)
    ax1.set_title(
        f"{spec['title']}  ·  Real Data ({dates[0].date()} to {dates[-1].date()}, S&P {spx_chg:+.1f}%)",
        fontsize=10.5, fontweight="bold", color="#0f172a", pad=8, loc="left",
    )
    ax1.set_ylabel("S&P 500", fontsize=8.5, color="#475569", fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.35, color="#cbd5e1")
    ax1.tick_params(axis="both", labelsize=8, colors="#475569")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Bottom panel: TPC-Bottom & TPC-Top
    ax2.set_facecolor("#fbfcfd")
    ax2.axhline(75, color="#059669", linestyle="--", linewidth=0.9, alpha=0.65, label="Bottom 75")
    ax2.axhline(70, color="#d97706", linestyle=":", linewidth=0.95, alpha=0.75, label="Top 70")
    ax2.plot(dates, bot, color="#059669", linewidth=1.85, label="TPC-Bottom")
    ax2.plot(dates, top, color="#d97706", linewidth=1.85, label="TPC-Top")
    ax2.set_ylim(-2, 108)
    ax2.set_ylabel("Score (0–100)", fontsize=8.5, color="#475569", fontweight="bold")
    ax2.grid(True, linestyle="--", alpha=0.35, color="#cbd5e1")
    ax2.tick_params(axis="both", labelsize=8, colors="#475569")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper left", ncol=4, fontsize=7.5, frameon=True, facecolor="#ffffff", edgecolor="#e2e8f0")

    # Non-overlapping callout annotation grounded on actual data point
    mode = spec["mode"]
    text = spec["callout"].format(bmax=bmax, tmax=tmax)
    if mode in ("bot_peak", "both_high"):
        xy = (bmax_dt, bmax)
        offset = (-62, -30) if bmax_dt > dates[len(dates) // 2] else (18, -32)
        if bmax > 90:
            offset = (16, -28) if bmax_dt < dates[int(len(dates) * 0.65)] else (-96, -28)
        ax2.scatter([bmax_dt], [bmax], color="#059669", s=40, zorder=5)
        ax2.annotate(
            text, xy=xy, xytext=offset, textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#065f46",
            bbox=dict(boxstyle="round,pad=0.32", fc="#ecfdf5", ec="#6ee7b7", lw=0.9),
            arrowprops=dict(arrowstyle="->", color="#059669", lw=1.1),
        )
    elif mode == "cross_b_over_t":
        diff = bot - top
        cross_idx = diff[(diff > 0) & (diff.shift(1) <= 0)].index
        c_dt = cross_idx[0] if len(cross_idx) else bmax_dt
        c_val = float(bot.loc[c_dt])
        ax2.scatter([c_dt], [c_val], color="#059669", s=44, zorder=5)
        ax2.scatter([bmax_dt], [bmax], color="#059669", s=34, zorder=5)
        ax2.annotate(
            text, xy=(bmax_dt, bmax), xytext=(-108, -28), textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#065f46",
            bbox=dict(boxstyle="round,pad=0.32", fc="#ecfdf5", ec="#6ee7b7", lw=0.9),
            arrowprops=dict(arrowstyle="->", color="#059669", lw=1.1),
        )
    elif mode == "top_peak":
        xy = (tmax_dt, tmax)
        offset = (-104, -34) if tmax_dt > dates[len(dates) // 2] else (16, -30)
        ax2.scatter([tmax_dt], [tmax], color="#d97706", s=40, zorder=5)
        ax2.annotate(
            text, xy=xy, xytext=offset, textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#92400e",
            bbox=dict(boxstyle="round,pad=0.32", fc="#fffbeb", ec="#fcd34d", lw=0.9),
            arrowprops=dict(arrowstyle="->", color="#d97706", lw=1.1),
        )
    else:  # quiet
        mid_dt = dates[len(dates) // 2]
        ax2.annotate(
            text, xy=(mid_dt, float(top.loc[mid_dt])), xytext=(-45, 22), textcoords="offset points",
            fontsize=7.6, fontweight="bold", color="#1e40af",
            bbox=dict(boxstyle="round,pad=0.32", fc="#eff6ff", ec="#93c5fd", lw=0.9),
            arrowprops=dict(arrowstyle="->", color="#2563eb", lw=1.1),
        )

    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    ax2.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
    fig.subplots_adjust(left=0.09, right=0.97, top=0.91, bottom=0.10)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="#ffffff")
    plt.close(fig)
    return buf.getvalue(), {
        "dates": f"{dates[0].date()} to {dates[-1].date()}",
        "bmax": bmax,
        "tmax": tmax,
        "spx_chg": spx_chg,
    }


def generate_pattern_examples(df: pd.DataFrame) -> list[dict]:
    """Return list of 6 real historical pattern example dicts with base64 PNGs."""
    out = []
    for spec in PATTERNS:
        png_bytes, stats = _render_pattern_png(df, spec)
        if not png_bytes:
            continue
        out.append({
            "id": spec["id"],
            "title": spec["title"],
            "badge": spec["badge"],
            "badge_cls": spec["badge_cls"],
            "dates": stats["dates"],
            "short_desc": spec["short_desc"],
            "takeaway": spec["takeaway"],
            "b64": base64.b64encode(png_bytes).decode("ascii"),
            "png_bytes": png_bytes,
        })
    return out
