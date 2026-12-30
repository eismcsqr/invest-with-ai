"""The stock page rethink (design canvas, page Stock page rethink, approved
Dec 30, 2026): the three tiles under the price (Your score, Business vs
peers, Wall Street analysts), the pinned stock bar shared with What if,
Your experts and Wall Street, Business and strategy (Business and
financials merged with Product strategy), and Moonshots.

Every visible word comes from site/copy.json (the "rethink" group). Charts
and bars are inline SVG with attributes only: the site's content security
policy allows no inline styles. Your score is worked out in the browser
(site/assets/experts.js) from the calls embedded in the page.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import re
import statistics
from pathlib import Path

from site_copy import C
import sections_view as secv

E = html.escape
R = C["rethink"]
S = C["sections"]
ROOT = Path(__file__).resolve().parent.parent
EXPERTS = ROOT / "data" / "experts"
MOONSHOTS = ROOT / "config" / "moonshots.json"
CEO_OVERRIDES = ROOT / "config" / "ceo_overrides.csv"

CALLS_COLLECTED = dt.date(2026, 12, 23)
OLD_DAYS = 365            # calls older than this don't count toward Your score
LEAN_MIN = 5              # calls an expert needs before a usual lean shows
LEAN_SHARE = 0.6          # share of calls one way to call it a lean
PEERS_MIN = 5             # similar companies for a typical (middle) value
PEERS_NAMED = 3           # 3 or 4: shown by name; fewer: no comparison
SAME_PTS = 2.0            # within this many points counts as about the same
PEER_DAYS = 400           # a peer's fiscal year must end within this of the company's
CEO_MIN = 8               # forecasts a chief executive needs before a record shows
GUIDE_SAME = 2.0          # guidance within 2% of the last quarter counts as about the same
BANKS = ["JPMorgan", "Goldman Sachs", "Morgan Stanley", "Bank of America", "Citi", "Bernstein", "UBS"]


def pct(x, signed=True, nd=1) -> str:
    if x is None:
        return "–"
    s = f"{x:+.{nd}f}%" if signed else f"{x:.{nd}f}%"
    return s.replace("-", "−")


def pts(x, nd=1) -> str:
    return f"{x:+.{nd}f} pts".replace("-", "−")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def nice(iso: str) -> str:
    return secv.nice(iso)


def singular(group: str) -> str:
    g = group.lower()
    return g[:-1] if g.endswith("s") and not g.endswith("ss") else g


# ------------------------------------------------------------------ peers --

def year_rows(sec: dict | None) -> list[dict]:
    ys = [y for y in ((sec or {}).get("financials") or {}).get("years", [])
          if y.get("revenue") and y.get("revenue") > 0]
    return sorted(ys, key=lambda y: y["end"])


def movement(sec: dict | None) -> list[dict]:
    """[{end, fy, growth, om, om_chg}] for each year that has the year before,
    newest last."""
    ys = year_rows(sec)
    out = []
    for a, b in zip(ys, ys[1:]):
        days = (dt.date.fromisoformat(b["end"]) - dt.date.fromisoformat(a["end"])).days
        if not 350 <= days <= 380:
            continue
        g = (b["revenue"] / a["revenue"] - 1) * 100
        om = b["opinc"] / b["revenue"] * 100 if b.get("opinc") is not None else None
        om0 = a["opinc"] / a["revenue"] * 100 if a.get("opinc") is not None else None
        out.append({"end": b["end"], "fy": b["fy"], "growth": round(g, 1),
                    "om": round(om, 1) if om is not None else None,
                    "om_chg": round(om - om0, 1) if om is not None and om0 is not None else None})
    return out


def peer_table(sections: dict, mvp: dict, names: dict) -> dict:
    """Each company's movement against the other companies in its group:
    growth and margin change against the middle company, how many it grew
    faster than, and how often over the last three years. One company per
    filer (Alphabet's two share classes count once)."""
    mv = {}
    seen_cik = {}
    for t, row in mvp.items():
        cik = row.get("cik") or t
        if cik in seen_cik:
            mv[t] = mv[seen_cik[cik]]
            continue
        seen_cik[cik] = t
        mv[t] = movement(sections.get(t))
    by_group: dict[str, list[str]] = {}
    firsts = set(seen_cik.values())
    for t, row in mvp.items():
        if t in firsts:
            by_group.setdefault(row.get("group") or "", []).append(t)
    out = {}
    for t, row in mvp.items():
        me = mv.get(t) or []
        group = row.get("group") or ""
        if not me or not group:
            continue
        mine_cik = row.get("cik") or t
        others = [p for p in by_group.get(group, []) if (mvp[p].get("cik") or p) != mine_cik]
        years = []
        for y in me[-3:]:
            end = dt.date.fromisoformat(y["end"])
            peers = []
            for p in others:
                cand = [z for z in mv.get(p) or []
                        if abs((dt.date.fromisoformat(z["end"]) - end).days) <= PEER_DAYS / 2]
                if cand:
                    z = min(cand, key=lambda z: abs((dt.date.fromisoformat(z["end"]) - end).days))
                    peers.append((p, z))
            years.append((y, peers))
        if not years:
            continue
        y, peers = years[-1]
        n = len(peers)
        res = {"group": group, "fy": y["fy"], "growth": y["growth"], "om": y["om"],
               "om_chg": y["om_chg"], "n": n}
        if n < PEERS_NAMED:
            res["state"] = "none"
            out[t] = res
            continue
        gs = [z["growth"] for _, z in peers]
        res["faster"] = sum(1 for g in gs if y["growth"] > g)
        chg = [z["om_chg"] for _, z in peers if z.get("om_chg") is not None]
        res["peer_om_chg"] = round(statistics.median(chg), 1) if chg else None
        if n >= PEERS_MIN:
            res["state"] = "median"
            res["median"] = round(statistics.median(gs), 1)
            gap = y["growth"] - res["median"]
        else:
            res["state"] = "named"
            res["named"] = sorted([(names.get(p, p), z["growth"]) for p, z in peers], key=lambda x: x[1])
            gap = y["growth"] - statistics.median(gs)
        res["gap"] = round(gap, 1)
        res["word"] = ("same" if abs(gap) <= SAME_PTS else "faster" if gap > 0 else "slower")
        res["much"] = gap > 20
        k = 0
        for yy, pp in years:
            if len(pp) >= PEERS_NAMED:
                med = statistics.median([z["growth"] for _, z in pp])
                k += 1 if yy["growth"] - med > SAME_PTS else 0
        res["years_faster"] = k
        res["years_n"] = sum(1 for _, pp in years if len(pp) >= PEERS_NAMED)
        out[t] = res
    return out


def peer_short(p: dict | None) -> str:
    if not p or p.get("state") == "none":
        return R["Peers tile none"]
    if p["word"] == "faster" and p.get("much"):
        return R["Peer short much faster"]
    return R["Peer short " + p["word"]]


def peer_head(p: dict) -> str:
    if p["word"] == "faster" and p.get("much"):
        return R["Peer much faster"]
    return R["Peer " + p["word"]]


def hbar(label: str, value: float, scale: float, me: bool, diverge: bool = False) -> str:
    """One bar. When any value in the box is below zero the bars start from
    the middle, so a shrinking company never looks like a growing one."""
    w = max(0.0, min(100.0, abs(value) / scale * 100)) if scale else 0
    if diverge:
        w /= 2
        x = 50.0 if value >= 0 else 50.0 - w
        zero = '<rect class="pm-zero" x="49.6" y="0" width="0.8" height="10"></rect>'
    else:
        x, zero = 0.0, ""
    return (f'<div class="pm-b{" me" if me else ""}"><span class="pm-bl">{E(label)}</span>'
            f'<svg class="pm-track" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">'
            f'<rect class="pm-bg" x="0" y="0" width="100" height="10"></rect>'
            f'<rect class="pm-fill{" neg" if value < 0 else ""}" x="{x:.1f}" y="0" width="{w:.1f}" height="10"></rect>{zero}</svg>'
            f'<b>{pct(value)}</b></div>')


def peer_box(p: dict | None, name: str) -> str:
    if not p or p.get("state") == "none":
        return (f'<div class="peerbox none"><p class="kicker">{E(R["Peer kicker"])}</p>'
                f'<p class="small">{E(R["Peer none"])}</p></div>')
    group = p["group"].lower()
    if p["state"] == "median":
        scale = max(abs(p["growth"]), abs(p["median"]), 1)
        dv = p["growth"] < 0 or p["median"] < 0
        bars = (hbar(name, p["growth"], scale, True, dv)
                + hbar(R["Peer typical"].format(group=singular(p["group"])), p["median"], scale, False, dv))
        count = R["Peer count"].format(k=p["faster"], n=p["n"], group=group)
    else:
        rows = [(name, p["growth"], True)] + [(n, g, False) for n, g in p["named"]]
        scale = max([abs(g) for _, g, _ in rows] + [1])
        dv = any(g < 0 for _, g, _ in rows)
        bars = "".join(hbar(n, g, scale, me, dv) for n, g, me in rows)
        count = R["Peer count named"].format(n=p["n"], group=group)
    years = R["Peer years"].format(k=p["years_faster"], n=p["years_n"]) if p.get("years_n", 0) >= 2 else ""
    margin = ""
    if p.get("om") is not None and p.get("om_chg") is not None:
        word = ""
        if p.get("peer_om_chg") is not None:
            d = p["om_chg"] - p["peer_om_chg"]
            key = "Peer margin same" if abs(d) <= SAME_PTS / 2 else "Peer margin wider" if d > 0 else "Peer margin narrower"
            word = R[key + (" named" if p["state"] == "named" else "")]
        label = (R["Peer margin typical named"].format(n=p["n"], chg=pts(p["peer_om_chg"])) if p["state"] == "named"
                 else R["Peer margin typical"].format(chg=pts(p["peer_om_chg"]))) if p.get("peer_om_chg") is not None else ""
        typical = f'<span class="muted">{E(label)}</span>' if label else ""
        margin = (f'<div class="pm-m"><span class="pm-ml">{E(R["Peer margin"])}</span>'
                  f'<span>{E(R["Peer margin now"].format(om=pct(p["om"], False), chg=pts(p["om_chg"])))}</span>{typical}</div>'
                  + (f'<p class="pm-d">{E(word)}</p>' if word else ""))
    return (f'<div class="peerbox" data-peers="{E(p["state"])}"><p class="kicker">{E(R["Peer kicker"])}</p>'
            f'<p class="pm-h">{E(peer_head(p))}</p><p class="pm-s">{E(R["Peer sub"].format(fy=p["fy"]))}</p>'
            f'<div class="pm-bars">{bars}</div><p class="pm-d">{E(count)} {E(years)}</p>{margin}'
            f'<p class="tiny">{E(R["Peer note"])}</p></div>')


# ---------------------------------------------------------------- tiles --

def glance(name: str, ticker: str, p: dict | None, analysts: dict | None, sample: bool,
           month_of, total_of, ratings_rows) -> str:
    score = (f'<div class="gl myscore none" data-myscore aria-live="polite">'
             f'<p class="ms-l">{E(R["Score label"])}</p>'
             f'<p class="ms-g" data-ms-g>{E(R["Score none"])}</p>'
             f'<svg class="scale" viewBox="0 0 200 12" preserveAspectRatio="none" role="img" aria-label="{E(R["Score none"])}" data-ms-scale>'
             f'<rect class="sc-bg" x="0" y="4" width="200" height="4"></rect>'
             f'<rect class="sc-mid" x="99.5" y="1" width="1" height="10"></rect>'
             f'<rect class="sc-mark" x="98" y="0" width="4" height="12" data-ms-mark hidden></rect></svg>'
             f'<p class="ms-d" data-ms-d>{E(R["Score none line"])} <a href="#experts">{E(R["Score pick link"])}</a></p>'
             f'<p class="ms-n">{E(R["Score note"])}</p></div>')
    if p and p.get("state") in ("median", "named"):
        line = (R["Peers tile line"].format(fy=p["fy"], g=pct(p["growth"]), m=pct(p["median"]), group=singular(p["group"]))
                if p["state"] == "median" else R["Peers tile line named"].format(fy=p["fy"], g=pct(p["growth"]), n=p["n"]))
        read = (f'<div class="gl read"><p class="ms-l">{E(R["Peers label"])}</p><p class="gl-g">{E(peer_short(p))}</p>'
                f'<p class="ms-d">{E(line)} <a href="#business">{E(R["Peers see"])}</a></p>'
                f'<p class="ms-n">{E(R["Peers note"])}</p></div>')
    else:
        read = (f'<div class="gl read"><p class="ms-l">{E(R["Peers label"])}</p><p class="gl-g">{E(R["Peers tile none"])}</p>'
                f'<p class="ms-d">{E(R["Peers tile none line"])}</p><p class="ms-n">{E(R["Peers note"])}</p></div>')
    rows = ratings_rows(analysts)
    if rows:
        now = rows[0]
        n = total_of(now)
        buy = int(now.get("strongBuy") or 0) + int(now.get("buy") or 0)
        hold = int(now.get("hold") or 0)
        sell = int(now.get("sell") or 0) + int(now.get("strongSell") or 0)
        x, rects = 0.0, []
        for k, cls in (("strongBuy", "r1"), ("buy", "r2"), ("hold", "r3"), ("sell", "r4"), ("strongSell", "r5")):
            w = 100 * int(now.get(k) or 0) / n if n else 0
            if w > 0:
                rects.append(f'<rect class="{cls}" x="{x:.1f}" y="0" width="{w:.1f}" height="10"></rect>')
                x += w
        note = R["Street sample note"] if sample else R["Street note"].format(month=month_of(now["period"]))
        street = (f'<div class="gl street"><p class="ms-l">{E(R["Street label"])}</p>'
                  f'<p class="gl-g">{E(R["Street count"].format(n=n))}</p>'
                  f'<svg class="rbar5" viewBox="0 0 100 10" preserveAspectRatio="none" role="img" '
                  f'aria-label="{E(R["Street counts"].format(buy=buy, hold=hold, sell=sell))}">{"".join(rects)}</svg>'
                  f'<p class="ms-d">{E(R["Street counts"].format(buy=buy, hold=hold, sell=sell))} · '
                  f'<a href="#market">{E(R["Street see"])}</a></p><p class="ms-n">{E(note)}</p></div>')
    else:
        street = (f'<div class="gl street"><p class="ms-l">{E(R["Street label"])}</p>'
                  f'<p class="gl-g">{E(R["Street none"])}</p>'
                  f'<p class="ms-d">{E(R["Street none line"].format(ticker=ticker))} <a href="#market">{E(R["Street see"])}</a></p></div>')
    return (f'<div class="wrap" id="overview"><div class="glance" aria-label="{E(R["Glance label"].format(name=name))}">'
            f'{score}{read}{street}</div></div>')


# ------------------------------------------------------------ stock bar --

SECS = [("overview", "Nav overview"), ("market", "Nav market"), ("business", "Nav business"),
        ("moonshots", "Nav moonshots"), ("economy", "Nav economy"), ("coming", "Nav coming")]


def stock_bar(name: str, ticker: str, where: str = "stock", what_if: bool = True,
              coming: bool = True, stock_href: str = "../", what_if_href: str = "what-if/") -> str:
    """The pinned bar a stock's pages share (design approved Dec 30): the
    stock's page and its What if as two tabs, one tap apart; on the stock
    page the section links sit beside them."""
    chip = f'<span class="chip">{E(ticker)}</span>'
    if where == "stock":
        tabs = f'<a href="./" aria-current="page">{chip}{E(name)}</a>'
        if what_if:
            tabs += f'<a href="{what_if_href}">{E(R["Tab what if"])}</a>'
        secs = "".join(f'<li><a href="#{k}"{" aria-current=\"true\"" if k == "overview" else ""}>{E(R[lab])}</a></li>'
                       for k, lab in SECS if k != "coming" or coming)
        rest = f'<ul class="sb-sec" aria-label="{E(C["stock"]["On this page"])}">{secs}</ul>'
    else:
        tabs = (f'<a href="{stock_href}" class="sb-back" data-back><span class="arr" aria-hidden="true">←</span>{chip}{E(name)}</a>'
                f'<a href="./" aria-current="page">{E(R["Tab what if"])}</a>')
        rest = f'<p class="sb-hint">{E(R["Bar hint"].format(name=name))}</p>'
    return (f'<nav class="sbar" aria-label="{E(R["Bar label"].format(name=name))}"><div class="wrap sbar-in">'
            f'<div class="stabs">{tabs}</div>{rest}</div></nav>')


# ------------------------------------------------------------- experts --

def load_calls() -> tuple[list[str], list[dict]]:
    voices = [x.strip() for x in (EXPERTS / "voices.txt").read_text(encoding="utf-8").splitlines() if x.strip()]
    with (EXPERTS / "calls.csv").open(newline="", encoding="utf-8") as f:
        calls = list(csv.DictReader(f))
    return voices, calls


def leans(calls: list[dict]) -> dict:
    by = {}
    for c in calls:
        by.setdefault(c["voice"], []).append(c["stance"])
    out = {}
    for v, ss in by.items():
        n = len(ss)
        if n < LEAN_MIN:
            out[v] = ("none", 0, n)
            continue
        pos, neg = ss.count("positive"), ss.count("negative")
        if pos / n >= LEAN_SHARE:
            out[v] = ("pos", pos, n)
        elif neg / n >= LEAN_SHARE:
            out[v] = ("neg", neg, n)
        else:
            out[v] = ("mixed", max(pos, neg), n)
    return out


def load_ceo() -> tuple[dict, dict, dict]:
    with (EXPERTS / "ceo_records.csv").open(newline="", encoding="utf-8") as f:
        recs = {r["ticker"]: r for r in csv.DictReader(f)}
    with (EXPERTS / "ceo_voices.csv").open(newline="", encoding="utf-8") as f:
        voices = {r["chief_executive"]: r for r in csv.DictReader(f)}
    over = {}
    if CEO_OVERRIDES.exists():
        with CEO_OVERRIDES.open(newline="", encoding="utf-8") as f:
            over = {r["ticker"]: r for r in csv.DictReader(f)}
    return recs, voices, over


def ceo_name(ticker: str, recs: dict, over: dict, check: dict | None) -> tuple[str, str]:
    """(name, how it was confirmed) or ("", why not). A name shows only when
    a second source agrees: a checked override with its source, or the
    company's latest certification (exhibit 31.1) signed by the same person
    with no officer change filed after it."""
    import guidance as gd
    if ticker in over:
        return over[ticker]["chief_executive"], "override"
    rec = (recs.get(ticker) or {}).get("chief_executive") or ""
    check = check or {}
    signer = check.get("name") or ""
    if not rec:
        return "", "no name in the records"
    if not signer:
        return "", "certification not read"
    if not gd.same_person(rec, signer):
        return "", f"records say {rec}, certification signed by {signer}"
    if check.get("officer_change_after"):
        return "", f"officer change filed {check['officer_change_after']} after the certification"
    return rec, "certification"


def ceo_call(sec: dict | None, today: dt.date) -> dict | None:
    """The latest revenue forecast as a call: +1 above the last quarter's
    revenue, 0 about the same, -1 below."""
    g = ((sec or {}).get("strategy") or {}).get("guidance")
    qs = [q for q in ((sec or {}).get("financials") or {}).get("quarters", []) if q.get("revenue")]
    if not g or not qs:
        return None
    filed = g.get("filed") or ""
    last = [q for q in qs if q["end"] <= filed] or qs
    base = last[-1]["revenue"]
    mid = (g["low"] + g["high"]) / 2
    diff = (mid / base - 1) * 100
    s = 0 if abs(diff) <= GUIDE_SAME else (1 if diff > 0 else -1)
    return {"s": s, "d": filed, "diff": round(diff, 1), "low": g["low"], "high": g["high"],
            "url": g.get("url") or "", "sentence": g.get("sentence") or ""}


def seg_buttons(key: str, label: str) -> str:
    out = []
    for w, lab in ((1, "Weight low"), (2, "Weight med"), (3, "Weight high")):
        out.append(f'<button type="button" data-w="{w}" aria-pressed="false">{E(R[lab])}</button>')
    return f'<div class="xseg" role="group" aria-label="{E(label)}" data-weight="{E(key)}">{"".join(out)}</div>'


STANCE = {"positive": 1, "neutral": 0, "negative": -1}
STANCE_WORD = {1: "Stance positive", 0: "Stance neutral", -1: "Stance negative"}


def call_line(c: dict, today: dt.date) -> str:
    s = STANCE[c["stance"]]
    old = (today - dt.date.fromisoformat(c["date"])).days > OLD_DAYS
    tag = f'<span class="stance s{"p" if s > 0 else "n" if s < 0 else "z"}">{E(R[STANCE_WORD[s]])}</span>'
    oldw = f' <span class="old">{E(R["Old call"])}</span>' if old else ""
    return (f'<p class="cl">{tag} <span class="cd">{E(nice(c["date"]))}</span>{oldw}</p>'
            f'<p class="ct">{E(c["call"])}</p>'
            f'<p class="cs"><a class="ext" href="{E(c["source_url"])}" rel="noopener nofollow" target="_blank">{E(c["source_name"])}</a>'
            f' · {E(c["kind"].capitalize())}</p>')


def experts_part(ticker: str, name: str, sec: dict | None, today: dt.date, ceo_check: dict | None,
                 market_inner: str, market_src: str) -> str:
    voices, calls = load_calls()
    lean = leans(calls)
    recs, ceo_voices, over = load_ceo()
    mine = [c for c in calls if c["ticker"] == ticker]
    rows, data_voices = [], []
    counts = {1: 0, 0: 0, -1: 0}
    with_view = 0
    for v in voices:
        kind = "bank" if v in BANKS else "outside"
        vc = sorted([c for c in mine if c["voice"] == v], key=lambda c: c["date"], reverse=True)
        key = slug(v)
        lw, lk, ln = lean.get(v, ("none", 0, 0))
        lean_txt = R["Lean " + lw] if lw != "none" else R["Lean none"]
        lean_d = (R["Lean detail"].format(k=lk, n=ln, word={"pos": "positive", "neg": "negative", "mixed": "one way"}[lw])
                  if lw != "none" else "")
        who = (f'<td class="who"><span class="vn">{E(v)}</span><span class="vk">{E(R["Kind " + kind])}</span>'
               f'<span class="vl">{E(lean_txt)}</span>' + (f'<span class="vd">{E(lean_d)}</span>' if lean_d else "") + '</td>')
        pick = (f'<td class="pk"><input type="checkbox" data-pick="{E(key)}" '
                f'aria-label="{E(R["Pick label"].format(name=v))}"></td>')
        if vc:
            with_view += 1
            latest = vc[0]
            counts[STANCE[latest["stance"]]] += 1
            earlier = ""
            if len(vc) > 1:
                more = "".join(f'<li>{call_line(c, today)}</li>' for c in vc[1:])
                lab = R["Earlier one"] if len(vc) == 2 else R["Earlier"].format(n=len(vc) - 1)
                earlier = f'<details class="ec"><summary>{E(lab)}</summary><ul class="ecl">{more}</ul></details>'
            view = f'<td class="lv">{call_line(latest, today)}{earlier}</td>'
            data_voices.append({"k": key, "n": v, "s": STANCE[latest["stance"]], "d": latest["date"]})
        else:
            view = f'<td class="lv none"><p class="ct muted">{E(R["No info"].format(name=name))}</p></td>'
            data_voices.append({"k": key, "n": v, "s": None, "d": None})
        rows.append(f'<tr data-kind="{kind}" data-row="{E(key)}"{" data-noview" if not vc else ""}>{pick}{who}{view}'
                    f'<td class="wt">{seg_buttons(key, R["Column weight"] + ": " + v)}</td></tr>')

    # The company's own forecast: the chief executive, when the name checks out.
    cname, how = ceo_name(ticker, recs, over, ceo_check)
    rec = recs.get(ticker) or {}
    status = rec.get("status") or ""
    call = ceo_call(sec, today)
    own = ceo_voices.get(cname) if cname else None
    if own and int(own.get("claims") or 0) >= CEO_MIN:
        n_ = int(own["claims"])
        p_ = round(float(own["met_or_beaten"]) * 100)
        since = own.get("from_2019") or ""
        record = (f'<span class="vl">{E(R["CEO record"].format(n=n_, pct=p_))}</span>'
                  + (f'<span class="vd">{E(R["CEO record since"].format(pct=round(float(since) * 100)))}</span>'
                     if since and int(own.get("from_2019_claims") or 0) >= 3 else ""))
    elif status == "record" and not own and rec.get("forecasts") and int(rec["forecasts"]) >= CEO_MIN and not cname:
        record = f'<span class="vl">{E(R["CEO no record"])}</span>'
    elif status == "no revenue guidance in releases":
        record = f'<span class="vl">{E(R["CEO none"])}</span><span class="vd">{E(R["CEO none why"].format(name=name))}</span>'
    else:
        record = f'<span class="vl">{E(R["CEO no record"])}</span><span class="vd">{E(R["CEO no record why"])}</span>'
    if call:
        rng = secv.money(call["low"]) if call["low"] == call["high"] else f'{secv.money(call["low"])} to {secv.money(call["high"])}'
        diff = ("about the same as" if call["s"] == 0 else f'{abs(call["diff"]):.0f}% above' if call["s"] > 0
                else f'{abs(call["diff"]):.0f}% below')
        s = call["s"]
        latest = (f'<p class="cl"><span class="stance s{"p" if s > 0 else "n" if s < 0 else "z"}">{E(R[STANCE_WORD[s]])}</span> '
                  f'<span class="cd">{E(nice(call["d"]))}</span></p>'
                  f'<p class="ct">{E(R["CEO latest"].format(range=rng, diff=diff))}</p>'
                  f'<p class="cs"><a class="ext" href="{E(call["url"])}" rel="noopener nofollow" target="_blank">{E(R["CEO latest src"])}</a></p>')
    else:
        latest = f'<p class="ct muted">{E(R["CEO latest none"])}</p>'
    who_line = R["CEO who"].format(name=name) if cname else R["CEO who unnamed"]
    ceo_html = (f'<div class="ceo"><p class="kicker">{E(R["CEO kicker"])}</p><div class="tblwrap"><table class="vt ceo-t"><tbody>'
                f'<tr data-kind="ceo" data-row="ceo"><td class="pk"><input type="checkbox" data-pick="ceo" '
                f'aria-label="{E(R["Pick label"].format(name=cname or R["CEO who unnamed"]))}"></td>'
                f'<td class="who"><span class="vn">{E(cname or R["CEO who unnamed"])}</span>'
                f'<span class="vk">{E(who_line if cname else name)}</span>{record}</td>'
                f'<td class="lv">{latest}</td><td class="wt">{seg_buttons("ceo", R["Column weight"])}</td></tr>'
                f'</tbody></table></div><p class="tiny">{E(R["CEO note"])}'
                + (f' {E(R["CEO name note override" if how == "override" else "CEO name note"])}' if cname
                   else f' {E(R["CEO name left out"])}') + '</p></div>')
    ceo_data = {"k": "ceo", "n": cname or R["CEO who unnamed"],
                "s": call["s"] if call else None, "d": call["d"] if call else None}

    total = len(voices)
    head = (R["Experts count"].format(n=with_view, total=total, name=name, pos=counts[1], neu=counts[0], neg=counts[-1])
            if with_view else R["Experts count none"].format(total=total, name=name))
    nb = len(BANKS)
    chips = (f'<div class="exf" role="group" aria-label="{E(R["Column expert"])}">'
             f'<button type="button" data-filter="all" aria-pressed="true">{E(R["Filter all"].format(n=total))}</button>'
             f'<button type="button" data-filter="mine" aria-pressed="false">{E(R["Filter mine"].format(n=0))}</button>'
             f'<button type="button" data-filter="outside" aria-pressed="false">{E(R["Filter outside"].format(n=total - nb))}</button>'
             f'<button type="button" data-filter="bank" aria-pressed="false">{E(R["Filter banks"].format(n=nb))}</button></div>')
    table = (f'<div class="tblwrap"><table class="vt"><thead><tr><th scope="col"><span class="vh">{E(R["Pick label"].format(name=""))}</span></th>'
             f'<th scope="col">{E(R["Column expert"])}</th><th scope="col">{E(R["Column latest"].format(name=name))}</th>'
             f'<th scope="col">{E(R["Column weight"])}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    data = {"t": ticker, "asof": today.isoformat(), "old": OLD_DAYS, "voices": data_voices + [ceo_data]}
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    experts = (f'<div class="ex" id="experts" data-experts><div class="ph3"><p class="kicker">{E(R["Experts kicker"])}</p>'
               f'<span class="src">{E(R["Experts source"].format(date=nice(CALLS_COLLECTED.isoformat())))}</span></div>'
               f'<div class="msbox" data-msbox aria-live="polite"><p>{E(R["Score box none"])}</p></div>'
               f'<p class="small how">{E(R["How score"])}</p>{ceo_html}'
               f'<p class="small exn">{E(head)}</p>{chips}{table}'
               f'<p class="tiny">{E(R["Experts rule"])}</p>'
               f'<script type="application/json" id="ex-data">{js}</script></div>')
    return (f'<section class="sec part" id="market" aria-labelledby="h-market">'
            f'<div class="ph"><h2 id="h-market">{E(R["Market heading"])}</h2><span class="src">{E(R["Market source"])}</span></div>'
            f'<p class="small">{E(R["Market caption"].format(name=name.rstrip(".")))}</p>{experts}'
            f'<div class="wall"><div class="ph3"><h3 class="kicker" id="h-wall">{E(R["Wall kicker"])}</h3>{market_src}</div>'
            f'{market_inner}</div></section>')


def split_market(market_html: str) -> tuple[str, str]:
    """The Analysts and investors section's inside (without its own section
    and heading) and its source label, to sit under Your experts."""
    m = re.match(r'<section[^>]*>\s*<div class="ph"><h2[^>]*>.*?</h2>(.*?)</div>(.*)</section>\s*$', market_html, re.S)
    if not m:
        return market_html, ""
    return m.group(2), m.group(1)


# --------------------------------------------------- business and strategy --

def quote_for(st: dict, line: str) -> dict | None:
    """The line's quote from the latest 10-K or a newer filing (the sections
    step never takes one from last year's 10-K), shown with its date."""
    return next((x for x in st.get("lines", []) if x["name"] == line and x.get("quote")), None)


def seg_margin(seg: dict, line: str) -> float | None:
    """A reporting segment's margin for a line of the same name (Amazon's AWS
    is both), when the line itself has none."""
    for x in ((seg.get("segment_margins") or {}).get("rows") or []):
        if x.get("name", "").strip().lower() == line.strip().lower() and x.get("margin") is not None:
            return x["margin"]
    return None


def fit_lines(sec: dict, name: str, push: dict | None) -> list[str]:
    """How the numbers and the plan fit: a few lines worked out from the
    filed numbers only (no claims of our own)."""
    out = []
    lines = (((sec.get("segments") or {}).get("lines")) or {}).get("rows") or []
    grow = [r for r in lines if r.get("growth") is not None and r.get("value") and r.get("member") != "_other"]
    if grow:
        # The line that added the most sales.
        def added(r):
            return r["value"] - r["value"] / (1 + r["growth"] / 100) if r["growth"] > -100 else 0
        top = max(grow, key=added)
        if added(top) > 0 and top.get("share"):
            out.append(R["Fit growth"].format(line=top["name"], grew="rose" if top["growth"] >= 0 else "fell",
                                              g=f'{abs(top["growth"]):.0f}%', share=f'{top["share"]:.0f}%'))
        if push and push.get("name") and push["name"] != top["name"]:
            pr = next((r for r in grow if r["name"] == push["name"]), None)
            if pr and pr.get("share"):
                out.append(R["Fit push"].format(line=pr["name"], name=name, share=f'{pr["share"]:.0f}%', g=pct(pr["growth"], nd=0)))
    mv = movement(sec)
    if mv and mv[-1].get("om") is not None and mv[-1].get("om_chg") is not None:
        y = mv[-1]
        moved = "rose" if y["om_chg"] > 0.05 else "fell" if y["om_chg"] < -0.05 else "held at"
        if moved == "held at":
            out.append(f"Operating margin held at {pct(y['om'], False)} in fiscal {y['fy']}.")
        else:
            out.append(R["Fit margin"].format(moved=moved, pts=f'{abs(y["om_chg"]):.1f}', om=pct(y["om"], False), fy=y["fy"]))
    return out


def business_part(sec: dict | None, name: str, peer: dict | None, compared: str, updated_tip: str) -> str:
    sec = sec or {}
    st = sec.get("strategy") or {}
    seg = sec.get("segments") or {}
    lines = (seg.get("lines") or {})
    rows = lines.get("rows") or []
    push = st.get("push")
    co = st.get("company")
    k10 = next((x for x in st.get("docs", []) if x.get("kind") == "10-K"), None)
    src = R["Business source dated"].format(date=nice(k10["filed"])) if k10 else R["Business source"]
    lead = ""
    if co:
        lead = (f'<p class="bs-lead"><span class="kicker">{E(R["Company words"].format(name=name))}</span>'
                f'&ldquo;{E(co["quote"])}&rdquo; <span class="muted">'
                f'{secv.link("· " + S["Company words source"], co["url"])}</span></p>')
    fits = fit_lines(sec, name, push)
    fit = ""
    if fits:
        fit = (f'<div class="fit"><p class="kicker">{E(R["Fit kicker"])}</p><ul class="fitl">'
               + "".join(f'<li>{E(x)}<span class="fr">{E(R["Fit source"])}</span></li>' for x in fits) + '</ul></div>')
    top = f'<div class="bs-top">{peer_box(peer, name)}{fit}</div>'

    table = ""
    if rows:
        span_days = (dt.date.fromisoformat(lines["end"]) - dt.date.fromisoformat(lines["start"])).days
        growth_h = R["Lines growth year"] if span_days >= 300 else R["Lines growth quarter"]
        trs, from_seg = [], []
        for r in rows:
            q = quote_for(st, r["name"])
            main = push and push.get("name") == r["name"]
            tag = f'<span class="tag main">{E(R["Main push"])}</span>' if main else ""
            if q:
                fr = secv.link(secv._from(q), q["url"])
                words = f'&ldquo;{E(q["quote"])}&rdquo;<span class="fr">{fr}</span>'
            else:
                words = f'<span class="muted">{E(R["Lines no quote"])}</span>'
            m = r.get("margin")
            if m is None:
                m = seg_margin(seg, r["name"])
                if m is not None:
                    from_seg.append(r["name"])
            margin = pct(m, False) if m is not None else R["No margin"]
            trs.append(f'<tr{" class=\"main\"" if main else ""}><td class="pn">{E(r["name"])}{tag}</td>'
                       f'<td class="r" data-l="{E(R["Lines share"])}">{pct(r.get("share"), False)}</td>'
                       f'<td class="r" data-l="{E(growth_h)}">{pct(r.get("growth"), nd=0)}</td>'
                       f'<td class="r" data-l="{E(R["Lines margin"])}">{E(margin)}</td>'
                       f'<td class="q">{words}</td></tr>')
        note = R["Lines note"].format(name=name, form=seg.get("form", ""), date=nice(seg.get("filed", "")))
        sm = seg.get("segment_margins")
        shown = [r for r in rows if r.get("margin") is not None or r["name"] in from_seg]
        for ln in from_seg:
            note += " " + R["Seg margin from segment"].format(line=ln)
        if not shown:
            if sm:
                lst = ", ".join(f'{x["name"]} {pct(x["margin"], False)}' for x in sm["rows"][:4])
                note += " " + R["Seg margins note"].format(name=name, list=lst)
            else:
                note += " " + R["No margins note"].format(name=name)
        elif len(shown) < len(rows):
            note += " " + R["Some margins note"].format(name=name)
        table = (f'<p class="kicker bs-k">{E(R["Lines kicker"])}</p><div class="tblwrap"><table class="bs"><thead><tr>'
                 f'<th scope="col">{E(R["Lines business"])}</th><th scope="col" class="r">{E(R["Lines share"])}</th>'
                 f'<th scope="col" class="r">{E(growth_h)}</th><th scope="col" class="r">{E(R["Lines margin"])}</th>'
                 f'<th scope="col">{E(R["Lines words"].format(name=name))}</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
                 f'<p class="tiny">{E(note)}</p>')
    else:
        table = f'<p class="kicker bs-k">{E(R["Lines kicker"])}</p><p class="small">{E(S["No lines"])}</p>'
    # Quotes for lines without a segment row still show (the checks want every fresh quote on the page).
    seg_names = {r["name"] for r in rows}
    extra = [x for x in st.get("lines", []) if x.get("fresh") and x["name"] not in seg_names]
    if extra:
        table += '<ul class="rows">' + "".join(
            f'<li><div class="top"><span class="name">{E(x["name"])}</span></div><p>&ldquo;{E(x["quote"])}&rdquo; '
            f'<span class="muted">{secv.link("· " + secv._from(x), x["url"])}</span></p></li>' for x in extra) + '</ul>'
    regions = ((seg.get("regions") or {}).get("rows")) or []
    where = ""
    if regions:
        chips = "".join(f"<span>{E(r['name'])} {secv.pct(r['share'], False)}</span>" for r in regions[:6])
        where = f'<p class="where"><b>{E(S["Where"])}</b>{chips}</p>'

    # Numbers over time: the period switch, three charts and trend boxes, as before.
    f = sec.get("financials") or {}
    sets = secv.period_sets(f) if f else {}
    nums = [f'<p class="kicker bs-k">{E(R["Numbers kicker"])}</p>', secv.facts_block(sec)]
    body = []
    if sets:
        btns = "".join(
            f'<button type="button" data-period="{p}" aria-pressed="{"true" if p == secv.DEFAULT else "false"}"'
            f'{" disabled" if p not in sets else ""}>{E(S["Period " + p])}</button>' for p in secv.PERIODS)
        nums.append(f'<div class="fin-top"><span class="seg" role="group" aria-label="{E(S["Period"])}">{btns}</span>'
                    f'<span class="tiny">{E(S["Period note"])}</span></div>')
        shown = secv.DEFAULT if secv.DEFAULT in sets else next(iter(sets))
        for p in secv.PERIODS:
            if p in sets:
                nums.append(f'<div class="charts" data-period="{p}"{"" if p == shown else " hidden"}>{sets[p]}</div>')
        nums.append(secv.trend_boxes(f))
        nt = secv.numbers_table(f)
        if nt:
            body.append(f'<p class="kicker">{E(S["See numbers"])}</p>{nt}')
        tables = "".join(secv.full_table(f, p) for p in secv.PERIODS if p in sets)
        if tables:
            body.append(tables + f'<p class="tiny">{E(S["Table note"])}</p>')
    else:
        nums.append(f'<p class="small">{E(S["No financials"])}</p>')
    # Last year's words next to this year's, where they shifted.
    changed = [x for x in st.get("lines", []) if x.get("fresh") and x.get("before")]
    if changed:
        body.append('<ul class="rows">' + "".join(
            f'<li><div class="top"><span class="name">{E(S["What changed"].format(line=x["name"]))}</span></div>'
            f'<p>{E(S["A year ago"])} &ldquo;{E(x["before"])}&rdquo; '
            f'<span class="muted">{secv.link("· " + S["From 10-K"].format(date=nice(x.get("before_filed", ""))), x.get("before_url", ""))}</span> '
            f'{E(S["Now"])} &ldquo;{E(x["quote"])}&rdquo;</p></li>' for x in changed) + '</ul>')
    body.append(f'<p class="kicker">{E(S["Compared"])}</p>{compared}')
    body.append(f'<p class="tiny">{E(S["Product rule"])}</p>')
    return (f'<section class="sec part" id="business" aria-labelledby="h-business">'
            f'<div class="ph"><h2 id="h-business">{E(R["Business heading"])}</h2>'
            f'<span class="src" title="{E(updated_tip)}">{E(src)}</span></div>'
            f'{lead}{top}{table}{where}{"".join(nums)}{secv.details(S["Read more financials"], "".join(body))}</section>')


# ------------------------------------------------------------- moonshots --

def load_moonshots() -> dict:
    d = json.loads(MOONSHOTS.read_text(encoding="utf-8"))
    out = {}
    for t, v in d["companies"].items():
        out[t] = d["companies"][v] if isinstance(v, str) else v
    return out


def moon_url(src: dict) -> str:
    acc = src["accession"]
    return (f'https://www.sec.gov/Archives/edgar/data/{int(src["cik"])}/{acc.replace("-", "")}/{acc}-index.htm')


def moon_count(bets: list) -> str:
    n = len(bets)
    return R["Moon summary none"] if not n else R["Moon summary one"] if n == 1 else R["Moon summary"].format(n=n)


def moonshots_part(ticker: str, name: str, bets: list | None) -> str:
    bets = bets or []
    if bets:
        cards = []
        for b in bets:
            s = b["source"]
            src = R["Moon from"].format(form=s["form"], date=nice(s["filed"]), where=s["where"])
            cards.append(
                f'<article class="moon"><div class="mn-top"><h3>{E(b["title"])}</h3><span class="tag">{E(b["stage"])}</span></div>'
                f'<p class="mn-what">{E(b["what"])}</p><blockquote>&ldquo;{E(b["quote"])}&rdquo;</blockquote>'
                f'<dl class="mn-f"><div><dt>{E(R["Moon money"])}</dt><dd>{E(b["money"])}</dd></div>'
                f'<div><dt>{E(R["Moon timing"])}</dt><dd>{E(b["timing"])}</dd></div>'
                f'<div><dt>{E(R["Moon source label"])}</dt><dd>{secv.link(src, moon_url(s))}</dd></div></dl></article>')
        body = f'<div class="moons">{"".join(cards)}</div>'
    else:
        body = (f'<div class="moon-empty"><p><strong>{E(R["Moon empty"].format(name=name))}</strong> {E(R["Moon empty why"])}</p>'
                f'<p class="tiny">{E(R["Moon empty note"])}</p></div>')
    return (f'<section class="sec part" id="moonshots" aria-labelledby="h-moon">'
            f'<div class="ph"><h2 id="h-moon">{E(R["Moon heading"])}</h2><span class="src">{E(R["Moon source"].format(name=name))}</span></div>'
            f'<p class="small mn-intro">{E(R["Moon intro"].format(name=name))}</p>{body}</section>')


# ------------------------------------------------------------- phone menu --

def menu(up: str) -> tuple[str, str]:
    """The phone header's Menu button and its panel: How it works and Data
    sources were footer-only on phones."""
    btn = (f'<button class="menu-b" type="button" aria-expanded="false" aria-controls="site-menu" data-menu>'
           f'{E(R["Menu"])}</button>')
    panel = (f'<nav class="menu-p" id="site-menu" aria-label="{E(R["Menu"])}" hidden>'
             f'<a href="{up}all/">{E(R["Menu all"])}</a><a href="{up}my-list/">{E(R["Menu list"])}</a>'
             f'<a href="{up}how-it-works/">{E(R["Menu how"])}</a><a href="{up}sources/">{E(R["Menu sources"])}</a></nav>')
    return btn, panel
