"""TPC-Web v2: Generates standalone 5-tab index.html powered by TradingView Lightweight Charts v4.2.1.

Includes:
- Plain-English Daily Briefing (zero API key, 100% live data)
- Distance-to-Trigger Checklist
- 1-Day Delta Badges on TPC-Bottom, TPC-Top & every P1-P6 pillar
- TPC-Heat Top Movers Table (Top 5 / Bottom 5 for 1d & 21d + DD63)
- Recent Regime Alerts Log (last 15 discrete triggers with fwd 21d/63d)
- TradingView LWC v4.2.1 charts (dynamic Y auto-scale, independent panels, fullscreen modal)
"""
import argparse
from datetime import datetime, timezone
import html as htmllib
import json
import math
import os

from charts_ui import LWC_CDN, charts_css, charts_html_markup, charts_js, prepare_chart_payload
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
from tpc_heat import compute_tpc_heat

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _badge_cls(status: str) -> str:
    s = (status or "").lower()
    if s in ("extreme", "strong", "confirmed rotation (risk-off)", "broad liquidation", "triggered"):
        return "b-red"
    if s in ("watch", "caution", "high", "elevated", "relief bounce in drawdown", "early rollover", "in drawdown"):
        return "b-amber"
    if s in ("calm", "low", "true risk-on rally", "near highs", "aligned"):
        return "b-green"
    if s in ("moderate", "mixed / chop", "mixed"):
        return "b-blue"
    return "b-slate"


def _is_num(v) -> bool:
    if v is None:
        return False
    try:
        fv = float(v)
        return math.isfinite(fv)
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


def _bar_color(side: str, val) -> str:
    if not _is_num(val):
        return "#94a3b8"
    fv = float(val)
    if side == "bottom":
        return "#16a34a" if fv < 50 else ("#d97706" if fv < 75 else "#059669")
    return "#16a34a" if fv < 50 else ("#d97706" if fv < 75 else "#dc2626")


def _delta_pill(d) -> str:
    if not _is_num(d):
        return "<span class='dlt dlt-flat'>—</span>"
    fv = float(d)
    if fv > 0:
        return f"<span class='dlt dlt-up'>+{fv:.1f} pts</span>"
    if fv < 0:
        return f"<span class='dlt dlt-dn'>{fv:.1f} pts</span>"
    return "<span class='dlt dlt-flat'>0.0 pts</span>"


def _movers_rows(top_list: list, bot_list: list) -> str:
    parts = []
    for tag, items in [("Top", top_list), ("Bot", bot_list)]:
        for r in items:
            r1 = r.get("ret1d")
            r21 = r.get("ret21d")
            c1 = "pos" if (_is_num(r1) and float(r1) >= 0) else ("neg" if _is_num(r1) else "")
            c21 = "pos" if (_is_num(r21) and float(r21) >= 0) else ("neg" if _is_num(r21) else "")
            t_badge = "b-green" if tag == "Top" else "b-red"
            parts.append(
                f"<tr>"
                f"<td><span class='badge {t_badge}'>{tag}</span></td>"
                f"<td><b>{htmllib.escape(str(r.get('ticker', '—')))}</b></td>"
                f"<td class='num {c1}'>{_fmt(r1, '+.2f', '%')}</td>"
                f"<td class='num {c21}'>{_fmt(r21, '+.2f', '%')}</td>"
                f"<td class='num'>{_fmt(r.get('dd63'), '.2f', '%')}</td>"
                f"</tr>"
            )
    return "".join(parts)


def build_index_html(out_path=None, force_refresh=False):
    if out_path is None:
        out_path = os.path.join(BASE_DIR, "index.html")
    core = compute_tpc_core(force_refresh=force_refresh)
    heat = compute_tpc_heat(force_refresh=force_refresh)
    brief = build_daily_briefing(core, heat)
    health = build_data_health_report(core, heat)
    dh_cls = {"ok": "dh-ok", "warn": "dh-warn", "bad": "dh-bad"}.get(health["overall_level"], "dh-warn")
    dh_pill_txt = (
        f"Data Health: {health['overall_status']}"
        if health["issue_count"] == 0
        else f"Data Health: {health['overall_status']} ({health['issue_count']} {'item' if health['issue_count'] == 1 else 'items'})"
    )
    dh_chk_rows = "".join(
        f"<tr><td><b>{htmllib.escape(r['item'])}</b></td>"
        f"<td class='num'><b>{htmllib.escape(r['coverage'])}</b></td>"
        f"<td><span class='badge {'b-green' if r['level']=='ok' else ('b-amber' if r['level']=='warn' else 'b-red')}'>{htmllib.escape(r['status'])}</span></td>"
        f"<td>{htmllib.escape(r['note'])}</td></tr>"
        for r in health["checklist"]
    )
    if health["issues"]:
        dh_issue_cards = "".join(
            f"<div class='dh-card dh-sev-{htmllib.escape(iss['severity'])}'>"
            f"<div class='dh-head'><span class='badge {'b-green' if iss['severity']=='ok' else ('b-blue' if iss['severity']=='info' else ('b-amber' if iss['severity']=='warn' else 'b-red'))}'>{htmllib.escape(iss['badge'])}</span>"
            f"<h3>{htmllib.escape(iss['title'])}</h3></div>"
            f"<div class='dh-grid'>"
            f"<div><div class='dh-lbl'>What Happened</div><div class='dh-txt'>{htmllib.escape(iss['what_happened'])}</div></div>"
            f"<div><div class='dh-lbl'>How It Affects the Indicator</div><div class='dh-txt'>{htmllib.escape(iss['affects'])}</div></div>"
            f"<div><div class='dh-lbl'>How to Interpret It</div><div class='dh-txt'>{htmllib.escape(iss['interpret'])}</div></div>"
            f"<div><div class='dh-lbl'>What to Do</div><div class='dh-txt'>{htmllib.escape(iss['action'])}</div></div>"
            f"</div></div>"
            for iss in health["issues"]
        )
    else:
        dh_issue_cards = (
            "<div class='dh-card dh-sev-ok'>"
            "<div class='dh-head'><span class='badge b-green'>All Clear</span>"
            "<h3>No missing, delayed, skipped, or fallback datapoints today</h3></div>"
            "<p class='muted' style='margin:0'>Every core market ticker, all 6 pillars, and both TPC-Heat stock baskets loaded cleanly for the latest close.</p>"
            "</div>"
        )
    checklist = build_trigger_checklist(core, heat)
    chart_payload = prepare_chart_payload(core, heat)
    pattern_examples = generate_pattern_examples(core["df"])

    def _pguide_ul(key):
        items = CHART_PATTERN_GUIDES.get(key, [])
        return "<ul>" + "".join(f"<li><b>{htmllib.escape(t)}:</b> {htmllib.escape(d)}</li>" for t, d in items) + "</ul>"

    pat_cards_html = "".join(
        f"<button type='button' class='pat-card' data-pat='{htmllib.escape(ex['id'])}'>"
        f"<div class='pat-thumb-wrap'><img class='pat-thumb' src='data:image/png;base64,{ex['b64']}' alt='{htmllib.escape(ex['title'])}' loading='lazy'></div>"
        f"<div class='pat-meta'>"
        f"<span class='badge {ex['badge_cls']}'>{htmllib.escape(ex['badge'])}</span>"
        f"<div class='pat-title'>{htmllib.escape(ex['title'])}</div>"
        f"<div class='muted'>{htmllib.escape(ex['short_desc'])}</div>"
        f"<div class='pat-cta'>Click to view real example ↗</div>"
        f"</div></button>"
        for ex in pattern_examples
    )

    pat_json_payload = json.dumps([
        {
            "id": ex["id"],
            "title": ex["title"],
            "badge": ex["badge"],
            "badge_cls": ex["badge_cls"],
            "dates": ex["dates"],
            "takeaway": ex["takeaway"],
            "src": "data:image/png;base64," + ex["b64"],
        }
        for ex in pattern_examples
    ])

    pbar_parts = []
    for p in core["pillar_rows"]:
        bs = p.get("bot_score")
        ts = p.get("top_score")
        pbar_parts.append(
            f"<div class='pbar-row'>"
            f"<div><b>{htmllib.escape(str(p.get('pillar') or '—'))}</b></div>"
            f"<div>"
            f"<div class='pbar-line'><span class='pbar-lbl' style='color:#059669'>Bot {_fmt(bs, '.1f')}</span>"
            f"<div class='pbar-track'><div class='pbar-fill' style='width:{_clamp_pct(bs):.1f}%;background:#059669'></div></div>"
            f"{_delta_pill(p.get('bot_delta'))}</div>"
            f"<div class='pbar-line'><span class='pbar-lbl' style='color:#d97706'>Top {_fmt(ts, '.1f')}</span>"
            f"<div class='pbar-track'><div class='pbar-fill' style='width:{_clamp_pct(ts):.1f}%;background:#d97706'></div></div>"
            f"{_delta_pill(p.get('top_delta'))}</div>"
            f"</div></div>"
        )
    pbar_html = "".join(pbar_parts)

    p_rows = "".join(
        f"<tr><td><b>{htmllib.escape(str(p.get('pillar') or '—'))}</b><br><span class='muted'>{htmllib.escape(str(p.get('description') or ''))}</span></td>"
        f"<td class='num'>{htmllib.escape(str(p.get('bot_wt') or '—'))}</td><td class='num'><b>{_fmt(p.get('bot_score'), '.1f')}</b> {_delta_pill(p.get('bot_delta'))} <span class='badge {_badge_cls(p.get('bot_status'))}'>{htmllib.escape(str(p.get('bot_status') or 'No Data'))}</span></td>"
        f"<td class='num'>{htmllib.escape(str(p.get('top_wt') or '—'))}</td><td class='num'><b>{_fmt(p.get('top_score'), '.1f')}</b> {_delta_pill(p.get('top_delta'))} <span class='badge {_badge_cls(p.get('top_status'))}'>{htmllib.escape(str(p.get('top_status') or 'No Data'))}</span></td></tr>"
        for p in core["pillar_rows"]
    )

    chk_rows = "".join(
        f"<tr><td><b>{htmllib.escape(r['metric'])}</b></td>"
        f"<td class='num'>{htmllib.escape(r['current'])}</td>"
        f"<td class='num'>{htmllib.escape(r['threshold'])}</td>"
        f"<td><span class='badge {_badge_cls(r['status'])}'>{htmllib.escape(r['status'])}</span></td>"
        f"<td class='muted'>{htmllib.escape(r['distance'])}</td></tr>"
        for r in checklist
    )

    alert_rows = "".join(
        f"<tr><td class='mono'>{htmllib.escape(str(a.get('date') or '—'))}</td>"
        f"<td><b>{htmllib.escape(str(a.get('signal') or '—'))}</b></td>"
        f"<td class='num'>{_fmt(a.get('score'), '.1f')}</td>"
        f"<td class='num'>{_fmt(a.get('spx'), ',.2f')}</td>"
        f"<td class='num'>{htmllib.escape(str(a.get('fwd_21d') or '—'))}</td>"
        f"<td class='num'>{htmllib.escape(str(a.get('fwd_63d') or '—'))}</td></tr>"
        for a in core["recent_alerts"]
    )

    mv = heat["movers"]
    mv_hh_1d = _movers_rows(mv["high_heat"]["top_1d"], mv["high_heat"]["bot_1d"])
    mv_hh_21d = _movers_rows(mv["high_heat"]["top_21d"], mv["high_heat"]["bot_21d"])
    mv_df_1d = _movers_rows(mv["defensive"]["top_1d"], mv["defensive"]["bot_1d"])
    mv_df_21d = _movers_rows(mv["defensive"]["top_21d"], mv["defensive"]["bot_21d"])

    ind_row_parts = []
    for r in core["indicator_rows"]:
        raw_s = _fmt(r.get("raw"), ".3f", fallback="—")
        scr_s = _fmt(r.get("score"), ".1f", fallback="—")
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

    def _pillar_card_html(p):
        pname = str(p.get("pillar") or "—")
        pg = PILLAR_GUIDE.get(pname, {})
        bg = pg.get("bottom", {})
        tg = pg.get("top", {})
        return (
            f"<details class='guide-det'>"
            f"<summary><b>{htmllib.escape(pname)}</b> "
            f"<span class='muted'>· Bot {_fmt(p.get('bot_score'), '.1f')} ({htmllib.escape(str(p.get('bot_wt') or '—'))}) · "
            f"Top {_fmt(p.get('top_score'), '.1f')} ({htmllib.escape(str(p.get('top_wt') or '—'))})</span></summary>"
            f"<div class='guide-body grid2'>"
            f"<div class='gside gside-bot'>"
            f"<div class='gside-hdr'>TPC-Bottom Side ({htmllib.escape(str(p.get('bot_wt') or '—'))} wt)</div>"
            f"<p><b>What it measures:</b> {htmllib.escape(bg.get('what', '—'))}</p>"
            f"<p><b>Why this weight:</b> {htmllib.escape(bg.get('weight_why', '—'))}</p>"
            f"<p><b>High vs. Low:</b> {htmllib.escape(bg.get('high_low', '—'))}</p>"
            f"<p><b>Blind spot:</b> {htmllib.escape(bg.get('blind_spot', '—'))}</p>"
            f"</div>"
            f"<div class='gside gside-top'>"
            f"<div class='gside-hdr'>TPC-Top Side ({htmllib.escape(str(p.get('top_wt') or '—'))} wt)</div>"
            f"<p><b>What it measures:</b> {htmllib.escape(tg.get('what', '—'))}</p>"
            f"<p><b>Why this weight:</b> {htmllib.escape(tg.get('weight_why', '—'))}</p>"
            f"<p><b>High vs. Low:</b> {htmllib.escape(tg.get('high_low', '—'))}</p>"
            f"<p><b>Blind spot:</b> {htmllib.escape(tg.get('blind_spot', '—'))}</p>"
            f"</div>"
            f"</div></details>"
        )

    pillar_deep_html = "".join(_pillar_card_html(p) for p in core["pillar_rows"])

    ind_deep_parts = []
    for r in core["indicator_rows"]:
        side = str(r.get("side") or "")
        name = str(r.get("indicator") or "")
        ig = INDICATOR_GUIDE.get((side, name), {})
        scr_s = _fmt(r.get("score"), ".1f", fallback="—")
        ind_deep_parts.append(
            f"<details class='guide-det ind-det' data-side='{htmllib.escape(side)}'>"
            f"<summary><span class='badge {_badge_cls(r.get('status'))}'>{htmllib.escape(str(r.get('status') or 'No Data'))}</span> "
            f"<b>{htmllib.escape(name)}</b> "
            f"<span class='muted'>· {htmllib.escape(side)} · {htmllib.escape(str(r.get('pillar') or ''))} · "
            f"{htmllib.escape(str(r.get('tickers') or ''))} · Score {scr_s}</span></summary>"
            f"<div class='guide-body'>"
            f"<p><b>What it measures:</b> {htmllib.escape(ig.get('what', str(r.get('meaning') or '—')))}</p>"
            f"<p><b>Why it was chosen:</b> {htmllib.escape(ig.get('why', '—'))}</p>"
            f"<p><b>How to read High vs. Low:</b> {htmllib.escape(ig.get('high_low', '—'))}</p>"
            f"<p><b>Blind spot / limitation:</b> {htmllib.escape(ig.get('blind_spot', '—'))}</p>"
            f"</div></details>"
        )
    ind_deep_html = "".join(ind_deep_parts)

    def _band_rows(tuples):
        return "".join(
            f"<tr><td class='mono'><b>{htmllib.escape(str(sc))}</b></td>"
            f"<td><span class='badge {_badge_cls(st)}'>{htmllib.escape(str(st))}</span></td>"
            f"<td>{htmllib.escape(str(desc))}</td>"
            f"<td class='muted'>{htmllib.escape(str(hist))}</td></tr>"
            for sc, st, desc, hist in tuples
        )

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

    bval = core.get("latest_bottom")
    tval = core.get("latest_top")
    bprev = core.get("latest_bottom_prev")
    tprev = core.get("latest_top_prev")
    bdlt = (float(bval) - float(bprev)) if (_is_num(bval) and _is_num(bprev)) else None
    tdlt = (float(tval) - float(tprev)) if (_is_num(tval) and _is_num(tprev)) else None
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
<script src="{LWC_CDN}"></script>
<style>
*,*::before,*::after{{box-sizing:border-box}}
html,body{{margin:0;padding:0;max-width:100%;overflow-x:hidden;background:#f8fafc;color:#0f172a;font:14.5px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
.wrap{{width:100%;max-width:1260px;margin:0 auto;padding:22px 16px 56px;overflow-x:hidden}}
h1{{margin:0 0 4px;font-size:26px;letter-spacing:-0.02em}}
h2{{margin:0 0 10px;font-size:17.5px;letter-spacing:-0.01em}}
h3{{margin:0 0 8px;font-size:15px}}
.sub{{margin:0 0 12px;color:#475569;font-size:13.5px}}
.fresh{{background:#f1f5f9;border:1px solid #cbd5e1;border-radius:12px;padding:10px 14px;font-size:12.8px;color:#334155;margin-bottom:14px;line-height:1.5}}
.tabs{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px;border-bottom:1px solid #cbd5e1;padding-bottom:8px}}
.tab-btn{{border:1px solid transparent;background:transparent;color:#475569;padding:8px 14px;border-radius:10px;font:600 13.5px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer}}
.tab-btn:hover{{background:#e2e8f0;color:#0f172a}}
.tab-btn.active{{background:#0f172a;color:#fff}}
.panel{{display:none;width:100%;max-width:100%}}.panel.active{{display:block}}
.brief{{background:linear-gradient(135deg,#ffffff 0%,#eef2ff 100%);border:1px solid #c7d2fe;border-radius:16px;padding:18px 20px;margin-bottom:16px}}
.brief h3{{margin:0 0 6px;font-size:18.5px}}.brief p{{margin:0 0 8px;color:#334155;font-size:14px}}.brief p:last-child{{margin-bottom:0}}
.brief-headline{{font-size:16px;font-weight:700;color:#0f172a;margin:0 0 12px;line-height:1.4}}
.brief-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}}
@media(max-width:860px){{.brief-grid{{grid-template-columns:1fr}}}}
.brief-beat{{background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px}}
.brief-beat .bb-lbl{{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#475569;margin-bottom:4px}}
.brief-beat .bb-txt{{font-size:13.2px;color:#1e293b;line-height:1.48}}
.brief-beat.bb-caution{{background:#fffbeb;border-color:#fde68a}}
.brief-beat.bb-caution .bb-lbl{{color:#92400e}}
.dh-pill{{display:inline-flex;align-items:center;gap:6px;border:1px solid transparent;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;cursor:pointer;vertical-align:middle;margin-left:6px;transition:filter .15s}}
.dh-pill:hover{{filter:brightness(0.95)}}
.dh-pill.dh-ok{{background:#dcfce7;color:#166534;border-color:#bbf7d0}}
.dh-pill.dh-warn{{background:#fef3c7;color:#92400e;border-color:#fde68a}}
.dh-pill.dh-bad{{background:#fee2e2;color:#991b1b;border-color:#fecaca}}
.dh-summary{{border-radius:14px;padding:16px 18px;margin-bottom:14px;border:1px solid #cbd5e1}}
.dh-summary.dh-ok{{background:#f0fdf4;border-color:#86efac}}
.dh-summary.dh-warn{{background:#fffbeb;border-color:#fcd34d}}
.dh-summary.dh-bad{{background:#fef2f2;border-color:#fca5a5}}
.dh-card{{background:#fff;border:1px solid #e2e8f0;border-left:4px solid #64748b;border-radius:12px;padding:14px 16px;margin-bottom:12px}}
.dh-card.dh-sev-ok{{border-left-color:#16a34a;background:#f0fdf4}}
.dh-card.dh-sev-info{{border-left-color:#2563eb}}
.dh-card.dh-sev-warn{{border-left-color:#d97706;background:#fffbeb}}
.dh-card.dh-sev-bad{{border-left-color:#dc2626;background:#fef2f2}}
.dh-head{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px}}
.dh-head h3{{margin:0;font-size:15.5px;color:#0f172a}}
.dh-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}
@media(max-width:760px){{.dh-grid{{grid-template-columns:1fr}}}}
.dh-lbl{{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#475569;margin-bottom:3px}}
.dh-txt{{font-size:13.2px;color:#1e293b;line-height:1.48}}
.kpis{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:14px}}
.speeds{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:16px}}
@media(max-width:920px){{.kpis{{grid-template-columns:repeat(2,1fr)}}.speeds{{grid-template-columns:1fr}}}}
@media(max-width:520px){{.kpis{{grid-template-columns:1fr}}}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:15px 16px}}
.lbl{{font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:0.04em}}
.val{{font-size:27px;font-weight:800;margin:4px 0;line-height:1.1;font-variant-numeric:tabular-nums;display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
.val-sm{{font-size:18px;font-weight:800;margin:6px 0 4px;line-height:1.18}}
.bar{{height:8px;background:#e2e8f0;border-radius:999px;overflow:hidden;margin:10px 0 6px}}.bar>div{{height:100%;border-radius:999px}}
.badge{{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11.5px;font-weight:700;white-space:nowrap}}
.b-green{{background:#dcfce7;color:#166534}}.b-amber{{background:#fef3c7;color:#92400e}}.b-red{{background:#fee2e2;color:#991b1b}}.b-blue{{background:#dbeafe;color:#1e40af}}.b-slate{{background:#e2e8f0;color:#334155}}
.dlt{{font-size:11px;font-weight:700;padding:1px 6px;border-radius:6px;white-space:nowrap}}
.dlt-up{{background:#dcfce7;color:#166534}}.dlt-dn{{background:#fee2e2;color:#991b1b}}.dlt-flat{{background:#e2e8f0;color:#475569}}
.pos{{color:#059669;font-weight:600}}.neg{{color:#dc2626;font-weight:600}}
.card{{width:100%;max-width:100%;background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:18px;margin-bottom:16px;overflow-x:hidden}}
.grid2{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}
@media(max-width:860px){{.grid2{{grid-template-columns:1fr}}}}
.mat-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}
.mat-cell{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px;font-size:13px}}
.mat-cell.active{{background:#eff6ff;border:2px solid #2563eb}}
.pbar-row{{display:grid;grid-template-columns:100px 1fr;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid #eef2f6}}
.pbar-line{{display:flex;align-items:center;gap:8px;font-size:12px;margin:3px 0}}
.pbar-lbl{{width:56px;font-weight:700;font-variant-numeric:tabular-nums}}
.pbar-track{{flex:1;height:11px;background:#eef2f6;border-radius:999px;overflow:hidden}}
.pbar-fill{{height:100%;border-radius:999px}}
.muted{{color:#64748b;font-size:12.2px;line-height:1.45}}.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}}
.tbl-scroll{{width:100%;overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:12.8px}}th,td{{text-align:left;padding:8px 9px;border-bottom:1px solid #eef2f6;vertical-align:top}}
th{{font-size:11px;color:#64748b;text-transform:uppercase;white-space:nowrap}}.num{{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}}
textarea,input[type=text],select{{width:100%;border:1px solid #cbd5e1;border-radius:10px;padding:9px 10px;font:13.5px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#fbfcfd;color:#0f172a}}
textarea{{min-height:150px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;resize:vertical}}
.btn-row{{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px;align-items:center}}
button.action{{border:1px solid #cbd5e1;background:#fff;color:#0f172a;border-radius:10px;padding:8px 13px;font:600 13px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer}}
button.primary{{background:#0f172a;color:#fff;border-color:#0f172a}}
.steps{{margin-top:12px;padding:12px 14px;background:#f1f5f9;border-radius:12px;font-size:13px;color:#334155;line-height:1.55}}
.info-box{{background:#ecfdf5;border:1px solid #a7f3d0;border-radius:12px;padding:12px 14px;font-size:13.5px;color:#065f46;margin-bottom:14px}}
.filter-row{{display:grid;grid-template-columns:180px 1fr;gap:10px;margin-bottom:12px}}
@media(max-width:600px){{.filter-row{{grid-template-columns:1fr}}}}
ul{{margin:6px 0 0;padding-left:18px}}li{{margin-bottom:6px}}
.guide-det{{border:1px solid #e2e8f0;border-radius:12px;background:#fbfcfd;margin-bottom:8px;overflow:hidden}}
.guide-det>summary{{cursor:pointer;padding:10px 13px;font-size:13.2px;list-style:none;display:flex;flex-wrap:wrap;gap:6px;align-items:center}}
.guide-det>summary::-webkit-details-marker{{display:none}}
.guide-det>summary::before{{content:'▸';color:#64748b;font-size:12px;margin-right:2px;transition:transform 0.15s ease}}
.guide-det[open]>summary::before{{content:'▾'}}
.guide-det[open]>summary{{border-bottom:1px solid #e2e8f0;background:#f8fafc}}
.guide-body{{padding:12px 14px;font-size:13px;color:#334155;line-height:1.5}}
.guide-body p{{margin:0 0 6px}}.guide-body p:last-child{{margin-bottom:0}}
.gside{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:10px 12px}}
.gside-bot{{border-top:3px solid #059669}}.gside-top{{border-top:3px solid #d97706}}
.gside-hdr{{font-size:11.5px;font-weight:800;text-transform:uppercase;letter-spacing:0.03em;margin-bottom:6px;color:#0f172a}}
.review-box{{background:#fffbeb;border:1px solid #fde68a;border-radius:12px;padding:14px 16px;font-size:13.3px;color:#78350f;line-height:1.55;margin-top:16px}}
.pat-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:12px}}
@media(max-width:960px){{.pat-grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media(max-width:600px){{.pat-grid{{grid-template-columns:1fr}}}}
.pat-card{{text-align:left;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:10px;cursor:pointer;display:flex;flex-direction:column;gap:8px;transition:transform 0.12s ease,border-color 0.12s ease,box-shadow 0.12s ease;font-family:inherit}}
.pat-card:hover{{transform:translateY(-2px);border-color:#2563eb;box-shadow:0 6px 18px rgba(15,23,42,0.08)}}
.pat-thumb-wrap{{width:100%;border-radius:8px;overflow:hidden;border:1px solid #eef2f6;background:#fff}}
.pat-thumb{{display:block;width:100%;height:auto}}
.pat-meta{{display:flex;flex-direction:column;gap:4px}}
.pat-title{{font-size:13.8px;font-weight:800;color:#0f172a}}
.pat-cta{{font-size:11.8px;font-weight:700;color:#2563eb;margin-top:2px}}
.pat-modal{{position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,0.68);display:none;align-items:center;justify-content:center;padding:16px}}
.pat-modal.open{{display:flex}}
.pat-dialog{{background:#fff;border-radius:16px;max-width:880px;width:100%;max-height:92vh;overflow-y:auto;padding:18px 20px;box-shadow:0 24px 60px rgba(0,0,0,0.35);position:relative}}
.pat-dialog-head{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}}
.pat-close{{border:1px solid #cbd5e1;background:#f8fafc;color:#0f172a;border-radius:8px;width:34px;height:34px;font-size:18px;font-weight:700;cursor:pointer;flex-shrink:0}}
.pat-close:hover{{background:#e2e8f0}}
.pat-dialog img{{width:100%;height:auto;border:1px solid #e2e8f0;border-radius:10px;display:block}}
.pat-takeaway{{margin-top:12px;background:#f1f5f9;border-radius:10px;padding:12px 14px;font-size:13.6px;color:#1e293b;line-height:1.5}}
{charts_css()}
</style>
</head>
<body>
<div class="wrap">
  <h1>Turning-Point Compass (TPC) v2</h1>
  <p class="sub">TradingView-style charts · daily briefing · 3-speed rotation · plain-English guide.</p>

  <div class="fresh">
    <b>Data Freshness:</b> Latest Market Close: <b>{core['latest_date']}</b> (S&amp;P 500 <b>{_fmt(core.get('latest_spx'), ',.2f')}</b>, {_fmt(core.get('latest_spx_chg'), '+.2f', '%')}) &nbsp;·&nbsp;
    Fetched: <b>{core['fetched_at_et']}</b> ({built_utc}) &nbsp;·&nbsp;
    Active Pillars: <b>{core['latest_active']} / 6</b> &nbsp;·&nbsp;
    Basket Mode: <b>{htmllib.escape(cur_mode.upper())}</b> ({heat['hh_count']} vs {heat['def_count']})
    <button type="button" class="dh-pill {dh_cls}" id="dhBannerPill" title="Open the Data Health tab for details">{htmllib.escape(dh_pill_txt)}</button><br>
    <span class="muted">TPC-Web (GitHub Pages) shows the latest scheduled build (weekdays at 2:17 PM PCT and 3:37 PM PCT; 4:17/5:37 PM EST in winter, 5:17/6:37 PM EDT in summer). Reloading Chrome pulls the newest deployed build; to update immediately, click <b>Run workflow</b> under GitHub Actions. (In TPC-Local, click <b>Refresh Latest Data</b> to fetch live from Yahoo Finance.)</span>
  </div>

  <div class="tabs" role="tablist">
    <button type="button" class="tab-btn active" data-tab="ov">Overview</button>
    <button type="button" class="tab-btn" data-tab="ch">Charts</button>
    <button type="button" class="tab-btn" data-tab="pi">Pillars &amp; Indicators</button>
    <button type="button" class="tab-btn" data-tab="gu">Full Guide &amp; How to Interpret</button>
    <button type="button" class="tab-btn" data-tab="st">Settings (Edit 40/40 Lists)</button>
    <button type="button" class="tab-btn" data-tab="dh">Data Health{' (' + str(health['issue_count']) + ')' if health['issue_count'] > 0 else ''}</button>
  </div>

  <!-- TAB 1: OVERVIEW -->
  <section class="panel active" id="tab-ov">
    <div class="brief">
      <h3>Plain-English Daily Briefing</h3>
      <div class="brief-headline">{htmllib.escape(brief['headline'])}</div>
      <div class="brief-grid">
        <div class="brief-beat">
          <div class="bb-lbl">What&#x27;s Actually Happening</div>
          <div class="bb-txt">{htmllib.escape(brief['happening'])}</div>
        </div>
        <div class="brief-beat">
          <div class="bb-lbl">Sensible Posture</div>
          <div class="bb-txt">{htmllib.escape(brief['posture'])}</div>
        </div>
        <div class="brief-beat bb-caution">
          <div class="bb-lbl">Key Caution</div>
          <div class="bb-txt">{htmllib.escape(brief['caution'])}</div>
        </div>
      </div>
    </div>

    <div class="kpis">
      <div class="kpi">
        <div class="lbl">TPC-Bottom (Rebound)</div>
        <div class="val">{_fmt(bval, '.1f')} {_delta_pill(bdlt)}</div>
        <span class="badge {_badge_cls(core['latest_bottom_status'])}">{core['latest_bottom_status']}</span>
        <div class="bar"><div style="width:{_clamp_pct(bval):.1f}%;background:{_bar_color('bottom',bval)}"></div></div>
        <div class="muted">Prior: <b>{_fmt(bprev, '.1f')}</b> · Trigger ≥ 75<br>Higher = stronger rebound setup</div>
      </div>
      <div class="kpi">
        <div class="lbl">TPC-Top (Fragility)</div>
        <div class="val">{_fmt(tval, '.1f')} {_delta_pill(tdlt)}</div>
        <span class="badge {_badge_cls(core['latest_top_status'])}">{core['latest_top_status']}</span>
        <div class="bar"><div style="width:{_clamp_pct(tval):.1f}%;background:{_bar_color('top',tval)}"></div></div>
        <div class="muted">Prior: <b>{_fmt(tprev, '.1f')}</b> · Trigger ≥ 70<br>Higher = more fragility / caution</div>
      </div>
      <div class="kpi">
        <div class="lbl">2×2 Market Mood Matrix</div>
        <div class="val-sm">{htmllib.escape(core['matrix_name'])}</div>
        <span class="badge b-blue">2×2 Regime</span>
        <div class="muted" style="margin-top:10px">{htmllib.escape(core['matrix_desc'])}</div>
      </div>
      <div class="kpi">
        <div class="lbl">TPC-Heat ({heat['hh_count']} vs {heat['def_count']})</div>
        <div class="val-sm">{htmllib.escape(hs)}</div>
        <span class="badge {_badge_cls(hs)}" title="Where today's HH/Def ratio level sits vs. the past 2 years — not the 3-month pullback">2Y Ratio Rank: {_fmt(heat.get('risk_off_pct'), '.1f')}/100</span>
        <div class="bar"><div style="width:{_clamp_pct(heat.get('risk_off_pct')):.1f}%;background:#0284c7"></div></div>
        <div class="muted">3M Drop: HH <b>{_fmt(heat.get('hh_dd63'), '.1f', '%')}</b> · HH/Def <b>{_fmt(heat.get('ratio_dd63'), '.1f', '%')}</b><br>Rank compares today's ratio level vs. past 2 yrs</div>
      </div>
    </div>

    <div class="card">
      <h2>Distance-to-Trigger Checklist</h2>
      <p class="muted" style="margin:-4px 0 10px">“Below” means the alarm has not fired yet — use these distances to plan gradual, staged adjustments rather than all-or-nothing bets.</p>
      <div class="tbl-scroll">
        <table>
          <thead><tr><th>Threshold</th><th class="num">Current</th><th class="num">Target</th><th>Status</th><th>Distance / Alignment</th></tr></thead>
          <tbody>{chk_rows}</tbody>
        </table>
      </div>
    </div>

    <div class="speeds">
      <div class="kpi">
        <div class="lbl">Daily Pulse (1d / 5d)</div>
        <div class="val-sm">1d Gap (HH − Def): {_fmt(heat.get('spread_1d'), '+.2f', '%')}</div>
        <div class="muted">
          <b>1d Move:</b> HH {_fmt(heat.get('hh_1d'), '+.2f', '%')} vs Def {_fmt(heat.get('def_1d'), '+.2f', '%')}<br>
          <b>5d Move:</b> HH {_fmt(heat.get('hh_5d'), '+.2f', '%')} vs Def {_fmt(heat.get('def_5d'), '+.2f', '%')} · HH vs. Def Trend <b>{_fmt(heat.get('roc5'), '+.2f', '%')}</b><br>
          <b>% of Safe Stocks Beating High-Heat Today:</b> <b>{_fmt(heat.get('breadth_def_1d'), '.1f', '%')}</b> · Safe &gt; 0% <b>{_fmt(heat.get('breadth_def_pos_1d'), '.1f', '%')}</b>
        </div>
      </div>
      <div class="kpi">
        <div class="lbl">Tactical (10d / 21d)</div>
        <div class="val-sm">HH vs. Def Trend (1M): {_fmt(heat.get('roc21'), '+.2f', '%')}</div>
        <div class="muted">
          <b>10d Move:</b> HH {_fmt(heat.get('hh_10d'), '+.2f', '%')} vs Def {_fmt(heat.get('def_10d'), '+.2f', '%')} · Trend <b>{_fmt(heat.get('roc10'), '+.2f', '%')}</b><br>
          <b>21d Avg:</b> HH {_fmt(heat.get('hh_21d_avg'), '+.2f', '%')} vs Def {_fmt(heat.get('def_21d_avg'), '+.2f', '%')}<br>
          <b>Safe Beating HH:</b> 10d <b>{_fmt(heat.get('breadth_def_10d'), '.1f', '%')}</b> · 21d <b>{_fmt(heat.get('breadth_def_21'), '.1f', '%')}</b>
        </div>
      </div>
      <div class="kpi">
        <div class="lbl">Structural (42d / 63d + Pullback)</div>
        <div class="val-sm">HH vs. Def Trend (3M): {_fmt(heat.get('roc63'), '+.2f', '%')}</div>
        <div class="muted">
          <b>42d Trend:</b> <b>{_fmt(heat.get('roc42'), '+.2f', '%')}</b> · Safe Beating HH <b>{_fmt(heat.get('breadth_def_42'), '.1f', '%')}</b><br>
          <b>Drop From 3-Month High:</b> HH <b>{_fmt(heat.get('hh_dd63'), '.2f', '%')}</b> · HH/Def <b>{_fmt(heat.get('ratio_dd63'), '.2f', '%')}</b><br>
          <b>Drop From 6-Month High:</b> HH <b>{_fmt(heat.get('hh_dd126'), '.2f', '%')}</b> · HH/Def <b>{_fmt(heat.get('ratio_dd126'), '.2f', '%')}</b>
        </div>
      </div>
    </div>
    <p class="muted" style="margin:-6px 0 14px"><b>What to take away:</b> Compare the 1d/5d pulse on the left with the 3-month trend on the right. A green day inside a negative 3-month trend is usually a short bounce, not a full trend change.</p>

    <div class="grid2">
      <div class="card">
        <h2>2×2 Market Mood Matrix</h2>
        <div class="mat-grid">{mat_cells}</div>
        <p class="muted" style="margin:8px 0 0"><b>Note:</b> The Matrix only flips at the official trigger lines (Bottom ≥ 75, Top ≥ 70). Scores in <b>Watch</b> (70–74.9) or <b>Caution</b> (65–69.9) stay inside Neutral / Trend as an early heads-up.</p>
        <h3 style="margin-top:16px">What to Watch Next</h3>
        <ul>{watch_li}</ul>
      </div>
      <div class="card">
        <h2>Recent Signal Triggers (Last 15)</h2>
        <p class="muted" style="margin:-4px 0 8px"><b>Fwd 21d / 63d:</b> How the S&amp;P 500 actually moved 1 and 3 months later.</p>
        <div class="tbl-scroll">
          <table>
            <thead><tr><th>Date</th><th>Signal</th><th class="num">Score</th><th class="num">SPX</th><th class="num">Fwd 21d</th><th class="num">Fwd 63d</th></tr></thead>
            <tbody>{alert_rows}</tbody>
          </table>
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 2: CHARTS (TradingView Lightweight Charts v4) -->
  <section class="panel" id="tab-ch">
    {charts_html_markup(chart_payload['hh_count'], chart_payload['def_count'])}

    <div class="card" style="margin-top:16px">
      <h2>Chart 2 Visual Pattern Library — 6 Real Historical Examples (Click Any Card to Enlarge)</h2>
      <p class="muted" style="margin:0 0 6px">Generated directly from our real 2000–2026 dataset (no fabricated curves). Click any card to inspect the exact historical dates, annotated chart, and takeaway.</p>
      <div class="pat-grid">{pat_cards_html}</div>
    </div>

    <div class="card">
      <h2>How to Read All 4 Charts — Patterns, Crossovers &amp; Traps</h2>
      <div class="grid2">
        <div class="gside gside-bot">
          <div class="gside-hdr">Chart 1: S&amp;P 500 OHLC Candlesticks</div>
          {_pguide_ul("chart1")}
        </div>
        <div class="gside gside-top">
          <div class="gside-hdr">Chart 2: TPC-Bottom &amp; TPC-Top Signal Scores</div>
          {_pguide_ul("chart2")}
        </div>
        <div class="gside" style="border-top:3px solid #2563eb">
          <div class="gside-hdr">Chart 3: TPC-Heat 40-vs-40 Indexed Curves</div>
          {_pguide_ul("chart3")}
        </div>
        <div class="gside" style="border-top:3px solid #dc2626">
          <div class="gside-hdr">Chart 4: Daily Rotation Spread (HH − Def %)</div>
          {_pguide_ul("chart4")}
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 3: PILLARS & INDICATORS -->
  <section class="panel" id="tab-pi">
    <div class="card">
      <h2>Live 6-Pillar Dual Reading (with 1-Day Delta Badges)</h2>
      <div style="margin-bottom:14px">{pbar_html}</div>
      <div class="tbl-scroll">
        <table>
          <thead><tr><th>Pillar</th><th class="num">Bot Wt</th><th class="num">TPC-Bottom</th><th class="num">Top Wt</th><th class="num">TPC-Top</th></tr></thead>
          <tbody>{p_rows}</tbody>
        </table>
      </div>
      <p class="muted" style="margin:6px 0 0">Displayed % weights are rounded to the nearest whole number (TPC-Top exact weights total 1.001 and auto-normalize to 100%).</p>
      <h3 style="margin-top:16px">Pillar Deep-Dives (Click to Expand: What / Why Weighted / High vs. Low / Blind Spot)</h3>
      {pillar_deep_html}
    </div>

    <div class="card">
      <h2>TPC-Heat Top Movers (Top 5 Gainers &amp; Bottom 5 Losers)</h2>
      <p class="muted" style="margin:-4px 0 10px">Check whether drops are concentrated in 1–2 headline stocks or spread across the whole basket.</p>
      <div class="grid2">
        <div>
          <h3>High-Heat 40 — 1d Movers</h3>
          <div class="tbl-scroll"><table><thead><tr><th>Rank</th><th>Ticker</th><th class="num">1d %</th><th class="num">21d %</th><th class="num">Drop 3M</th></tr></thead><tbody>{mv_hh_1d}</tbody></table></div>
          <h3 style="margin-top:14px">High-Heat 40 — 21d Movers</h3>
          <div class="tbl-scroll"><table><thead><tr><th>Rank</th><th>Ticker</th><th class="num">1d %</th><th class="num">21d %</th><th class="num">Drop 3M</th></tr></thead><tbody>{mv_hh_21d}</tbody></table></div>
        </div>
        <div>
          <h3>Defensive 40 — 1d Movers</h3>
          <div class="tbl-scroll"><table><thead><tr><th>Rank</th><th>Ticker</th><th class="num">1d %</th><th class="num">21d %</th><th class="num">Drop 3M</th></tr></thead><tbody>{mv_df_1d}</tbody></table></div>
          <h3 style="margin-top:14px">Defensive 40 — 21d Movers</h3>
          <div class="tbl-scroll"><table><thead><tr><th>Rank</th><th>Ticker</th><th class="num">1d %</th><th class="num">21d %</th><th class="num">Drop 3M</th></tr></thead><tbody>{mv_df_21d}</tbody></table></div>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>All 32 Market Signals (20 Bottom + 12 Top)</h2>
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
      <h3 style="margin-top:16px">All 32 Indicator Deep-Dive Cards (Synced With Filter &amp; Search Above)</h3>
      <div id="indDeepList">{ind_deep_html}</div>
    </div>
  </section>

  <!-- TAB 4: FULL GUIDE -->
  <section class="panel" id="tab-gu">
    <div class="info-box"><b>How to Use the Interactive Charts:</b> {htmllib.escape(CHART_CAPTIONS["controls"])}</div>
    <div class="card">
      <h2>What Does a 0–100 Percentile Score Actually Mean?</h2>
      <p style="margin:0">{htmllib.escape(PERCENTILE_EXPLAINER)}</p>
    </div>
    <div class="grid2">
      <div class="card">
        <h2>TPC-Bottom Bands (Selling Panic &amp; Rebound Setup)</h2>
        <div class="tbl-scroll"><table><thead><tr><th>Score</th><th>Status</th><th>What It Feels Like &amp; How to Use It</th><th>History Since 2000</th></tr></thead><tbody>{_band_rows(BOTTOM_BANDS)}</tbody></table></div>
      </div>
      <div class="card">
        <h2>TPC-Top Bands (Pre-Drop Fragility &amp; Caution)</h2>
        <div class="tbl-scroll"><table><thead><tr><th>Score</th><th>Status</th><th>What It Feels Like &amp; How to Use It</th><th>History Since 2000</th></tr></thead><tbody>{_band_rows(TOP_BANDS)}</tbody></table></div>
      </div>
    </div>
    <div class="card">
      <h2>2×2 Market Mood Matrix (2000–2026)</h2>
      <div class="tbl-scroll"><table><thead><tr><th>Quadrant</th><th>Cutoffs</th><th>Frequency</th><th>Avg 21d / 63d</th><th>P(dd ≤ −7%)</th><th>Notes</th></tr></thead><tbody>{_tbl_rows(MATRIX_QUADRANTS)}</tbody></table></div>
    </div>
    <div class="card">
      <h2>TPC-Heat Regimes (3-Speed Multi-Horizon)</h2>
      <div class="tbl-scroll"><table><thead><tr><th>Regime</th><th>Rule</th><th>What It Means</th></tr></thead><tbody>{_tbl_rows(HEAT_REGIMES)}</tbody></table></div>
    </div>
    <div class="grid2">
      <div class="card">
        <h2>Real-World Historical Examples</h2>
        <ul>{examples_li}</ul>
      </div>
      <div class="card">
        <h2>The 6 Pillars (P1–P6) — 4-Part Guide</h2>
        {pillar_deep_html}
      </div>
    </div>
    <div class="card">
      <h2>How to Review &amp; Upgrade Indicators Safely</h2>
      <div class="review-box" style="margin-top:0">{htmllib.escape(REVIEW_CADENCE_NOTE)}</div>
    </div>
    <div class="card">
      <h2>Honest Limitations &amp; Refresh Behavior</h2>
      <ul>{lims_li}</ul>
    </div>
  </section>

  <!-- TAB 5: SETTINGS -->
  <section class="panel" id="tab-st">
    <div class="card">
      <h2>Edit High-Heat &amp; Defensive Stock Lists</h2>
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

  <!-- TAB 6: DATA HEALTH -->
  <section class="panel" id="tab-dh">
    <div class="dh-summary {dh_cls}">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px">
        <span class="badge {'b-green' if health['overall_level']=='ok' else ('b-amber' if health['overall_level']=='warn' else 'b-red')}">{htmllib.escape(health['overall_status'])}</span>
        <b style="font-size:16px;color:#0f172a">Today&#x27;s Data Health Summary</b>
      </div>
      <p style="margin:0;font-size:14px;color:#1e293b;line-height:1.5">{htmllib.escape(health['summary'])}</p>
    </div>

    <div class="card">
      <h2>Plain-English Issue &amp; Recovery Notes ({health['issue_count']})</h2>
      <p class="muted" style="margin:-4px 0 12px">100% deterministic checks — zero API keys or AI guessing. Every note explains what happened, which indicators are affected, how to interpret it, and what to do.</p>
      {dh_issue_cards}
    </div>

    <div class="card">
      <h2>Quick Data Coverage Checklist</h2>
      <div class="tbl-scroll">
        <table>
          <thead><tr><th>Check</th><th class="num">Coverage</th><th>Status</th><th>Notes</th></tr></thead>
          <tbody>{dh_chk_rows}</tbody>
        </table>
      </div>
    </div>
  </section>
</div>

<div class="pat-modal" id="patModal" role="dialog" aria-modal="true" aria-labelledby="patModalTitle">
  <div class="pat-dialog">
    <div class="pat-dialog-head">
      <div>
        <span class="badge" id="patModalBadge"></span>
        <h3 id="patModalTitle" style="margin:6px 0 2px;font-size:18px"></h3>
        <div class="muted" id="patModalDates"></div>
      </div>
      <button type="button" class="pat-close" id="patModalClose" aria-label="Close">×</button>
    </div>
    <img id="patModalImg" src="" alt="Historical Pattern Example">
    <div class="pat-takeaway" id="patModalTakeaway"></div>
  </div>
</div>

<script>{charts_js(chart_payload)}</script>
<script>
(function() {{
  const btns = document.querySelectorAll(".tab-btn");
  const dhBannerPill = document.getElementById("dhBannerPill");
  if (dhBannerPill) {{
    dhBannerPill.addEventListener("click", () => {{
      const targetBtn = document.querySelector('.tab-btn[data-tab="dh"]');
      if (targetBtn) targetBtn.click();
    }});
  }}
  const panels = document.querySelectorAll(".panel");
  btns.forEach(btn => {{
    btn.addEventListener("click", () => {{
      btns.forEach(b => b.classList.remove("active"));
      panels.forEach(p => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "ch" && window.tpcResizeAllCharts) {{
        setTimeout(() => window.tpcResizeAllCharts(), 60);
      }}
    }});
  }});

  const sideSel = document.getElementById("sideFilter");
  const indSearch = document.getElementById("indSearch");
  const rows = Array.from(document.querySelectorAll("#indTable tbody tr"));
  const deepCards = Array.from(document.querySelectorAll("#indDeepList .ind-det"));
  function filterInds() {{
    const s = sideSel.value;
    const q = (indSearch.value || "").trim().toLowerCase();
    rows.forEach(tr => {{
      const matchSide = (s === "ALL" || tr.dataset.side === s);
      const matchQ = (!q || tr.textContent.toLowerCase().includes(q));
      tr.style.display = (matchSide && matchQ) ? "" : "none";
    }});
    deepCards.forEach(det => {{
      const matchSide = (s === "ALL" || det.dataset.side === s);
      const matchQ = (!q || det.textContent.toLowerCase().includes(q));
      det.style.display = (matchSide && matchQ) ? "" : "none";
    }});
  }}
  sideSel.addEventListener("change", filterInds);
  indSearch.addEventListener("input", filterInds);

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

  const PATTERNS = {pat_json_payload};
  const patMap = {{}};
  PATTERNS.forEach(p => {{ patMap[p.id] = p; }});
  const patModal = document.getElementById("patModal");
  const patClose = document.getElementById("patModalClose");
  const patTitle = document.getElementById("patModalTitle");
  const patBadge = document.getElementById("patModalBadge");
  const patDates = document.getElementById("patModalDates");
  const patImg = document.getElementById("patModalImg");
  const patTake = document.getElementById("patModalTakeaway");

  function openPat(id) {{
    const ex = patMap[id];
    if (!ex || !patModal) return;
    patTitle.textContent = ex.title;
    patBadge.textContent = ex.badge;
    patBadge.className = "badge " + ex.badge_cls;
    patDates.textContent = "Real historical window: " + ex.dates;
    patImg.src = ex.src;
    patImg.alt = ex.title;
    patTake.textContent = ex.takeaway;
    patModal.classList.add("open");
  }}
  function closePat() {{
    if (patModal) patModal.classList.remove("open");
  }}
  document.querySelectorAll(".pat-card").forEach(btn => {{
    btn.addEventListener("click", () => openPat(btn.dataset.pat));
  }});
  if (patClose) patClose.addEventListener("click", closePat);
  if (patModal) patModal.addEventListener("click", (e) => {{
    if (e.target === patModal) closePat();
  }});
  document.addEventListener("keydown", (e) => {{
    if (e.key === "Escape") closePat();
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
