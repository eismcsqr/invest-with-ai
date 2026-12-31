#!/usr/bin/env python3
"""What if models: two more ways to work out a run (approved Dec 30, 2026).

The What if page replays a stock's own moves on past news days (the
standard). This script adds two ways tested on Dec 30 (branch
claude/what-if-research, research/what_if_models/):

- Similar stocks: every large US stock's move on those days (worth $1 billion
  or more at the time), each measured in that stock's own usual daily swing
  going into the day (its standard deviation over the 60 trading days
  before), pooled, then scaled back by this stock's swing today.
- Learning model: boosted trees (LightGBM, quantile loss) trained on the same
  moves, learning the 10th, 50th and 90th percentile of the move in swing
  units from each stock's traits as they were on each day (market
  sensitivity, recent and yearly swing, momentum, the market's recent swing,
  size, earnings yield, book to price, debt to equity, sales growth, sector,
  industry) and the change, direction, step and size of the news.

Both are calibrated the same way as in the test (split conformal): the
range is widened or narrowed so it would have held 80% of the last 3 years
of moves, judged by a copy built without those years.

For the page, each way gives every change, direction and step a set of 200
moves (evenly spaced percentiles) for the replay to draw from: Similar
stocks' pooled moves in swing units, stretched below and above the middle
by the calibration and scaled by the stock's swing today; Learning model's
the same pooled shape mapped so its 10th, 50th and 90th percentiles fall on
the model's (calibrated) prediction for this stock's traits today.

Checks, the same as the test's: each way built only from days before 2010
and judged on each stock's own moves from 2010 on, per change and direction
(ranges must hold 75 to 90%; the lean must keep its sign); plus the total
over the MVP list.

Sharadar data (personal licence) stays on the runner: the output goes to
raw/what_if/models_<date>.json, never to the repository.

    python scripts/what_if_models.py [--raw raw/sharadar] [--out raw/what_if]
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

MVP_LIST = ROOT / "config" / "mvp_list.csv"
FF = ROOT / "data" / "french" / "ff_factors_daily.csv"
DGS2 = ROOT / "data" / "fred" / "DGS2.csv"
FOMC = ROOT / "data" / "events" / "fomc_decisions.csv"
PRINTS = ROOT / "data" / "events" / "release_first_prints.csv"
MARKET_EVENTS = ROOT / "data" / "events" / "pull" / "market_events.csv"
RAW = ROOT / "raw" / "sharadar"
OUT = ROOT / "raw" / "what_if"

START = "1994-01-01"
SPLIT = 2010              # checks: build before, judge from
CAL_YEARS = 3             # calibration: the last 3 years before the build's end
UNIVERSE_MIN = 1e9        # stocks worth $1 billion or more at the time
QS = (0.1, 0.5, 0.9)
GRID = 200                # moves per step on the page
RANGE_OK = (0.75, 0.90)
MIN_TEST = 20
STEPS = ["little", "lot", "extreme"]
DAYS = {"rates": 1, "inflation": 1, "tariffs": 2, "oil": 2, "war": 2}
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def read_csv(p: Path) -> list[dict]:
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- events --

def events() -> list[dict]:
    """Past news days with the site's steps (as scripts/what_if_data.py
    event_days) and each day's own size, for the model."""
    ev = []
    y2 = {r["date"]: float(r["value"]) for r in read_csv(DGS2) if r["value"] not in ("", ".")}
    yd = sorted(y2)
    for r in read_csv(FOMC):
        d = r["date"]
        if d < START or d not in y2:
            continue
        i = bisect.bisect_left(yd, d)
        if i == 0:
            continue
        bp = (y2[d] - y2[yd[i - 1]]) * 100
        a = abs(bp)
        if a < 5:
            continue
        ev.append(dict(day0=d, change="rates", dir="up" if bp > 0 else "down", size=a,
                       step=0 if a < 10 else 1 if a < 20 else 2))
    for r in read_csv(PRINTS):
        if r["series_id"] != "CPILFESL" or not r["data_surprise_pp"] or r["release_date"] < START:
            continue
        s = float(r["data_surprise_pp"])
        a = abs(s)
        if a < 0.05:
            continue
        ev.append(dict(day0=r["release_date"], change="inflation", dir="hot" if s > 0 else "cool", size=a,
                       step=0 if a < 0.1 else 1 if a < 0.2 else 2))
    for r in read_csv(MARKET_EVENTS):
        if r.get("role") != "main" or r["date"] < START:
            continue
        typ, sub, d = r["type"], r["subtype"], r["day0"]
        if typ.startswith("Trade"):
            if "uncertainty" in sub:
                continue
            if sub == "trade agreement":
                ev.append(dict(day0=d, change="tariffs", dir="deal", size=0.0, step=0))
            else:
                big = bool(re.search(r"232|301|executive", sub))
                ev.append(dict(day0=d, change="tariffs", dir="new", size=1.0 if big else 0.0, step=1 if big else 0))
        elif typ.startswith("Energy"):
            m = re.search(r"([+-]?\d+(?:\.\d+)?)% in a day", r["detail"])
            if not m:
                continue
            a = abs(float(m.group(1)))
            ev.append(dict(day0=d, change="oil", dir="jump" if "jump" in sub else "drop", size=a,
                           step=0 if a < 8 else 1 if a < 12 else 2))
        elif typ.startswith("Geopolitical"):
            m = re.search(r"above (\d+(?:\.\d+)?)%", r["detail"])
            p = float(m.group(1)) if m else 0.0
            esc = "escalation" in sub
            ev.append(dict(day0=d, change="war", dir="shock", size=p + (1 if esc else 0),
                           step=1 if (esc or p >= 99) else 0))
    # one row per change, direction, step and day (as event_days keeps them)
    seen, out = set(), []
    for e in sorted(ev, key=lambda e: e["day0"]):
        k = (e["day0"], e["change"], e["dir"], e["step"])
        if k not in seen:
            seen.add(k)
            e["days"] = DAYS[e["change"]]
            out.append(e)
    return out


# ------------------------------------------------------------------ data --

def _open_csv(path: Path, **kw):
    for p in (path, path.with_suffix(".csv")):
        if p.exists():
            if zipfile.is_zipfile(p):
                zf = zipfile.ZipFile(p)
                cand = [i for i in zf.infolist() if i.filename.lower().endswith(".csv")] or zf.infolist()
                return pd.read_csv(zf.open(max(cand, key=lambda i: i.file_size).filename), **kw)
            return pd.read_csv(p, **kw)
    raise FileNotFoundError(path)


def download(raw: Path) -> None:
    key = os.environ.get("SHARADAR_API_KEY", "").strip()
    if not key:
        return
    import fetch_company_data as fcd   # noqa: E402
    for t in ("tickers", "fundamentals", "stocks"):
        if not (raw / f"{t}.zip").exists():
            t0 = time.time()
            p = fcd.download_table(t, key)
            log(f"{t}: {p.stat().st_size / 1e6:,.0f} MB in {time.time() - t0:,.0f}s")


def ff_market() -> pd.Series:
    ff = pd.read_csv(FF)
    return pd.Series(((ff["mkt_rf"] + ff["rf"]) / 100).values, index=pd.to_datetime(ff["date"]))


def traits(dates: pd.DatetimeIndex, r: np.ndarray, mkt: pd.Series) -> dict:
    """Price traits known at each day's close."""
    s = pd.Series(r, index=dates)
    m = mkt.reindex(dates)
    cov = s.rolling(252, min_periods=120).cov(m)
    var = m.rolling(252, min_periods=120).var()
    lr = np.log1p(s)
    return {"beta": (cov / var).values,
            "vol60": s.rolling(60, min_periods=40).std().values,
            "vol252": s.rolling(252, min_periods=120).std().values,
            "mom252": np.expm1(lr.rolling(252, min_periods=200).sum()).values,
            "mom21": np.expm1(lr.rolling(21, min_periods=15).sum()).values}


def load_units(raw: Path, mvp: dict) -> tuple[list[dict], pd.Series]:
    want_mvp = set(mvp) | {t.replace("-", ".") for t in mvp}
    tk = _open_csv(raw / "tickers.zip", dtype=str)
    tk.columns = [c.lower() for c in tk.columns]
    if "table" in tk.columns:
        tk = tk[tk["table"].fillna("").str.upper().isin(["SEP", "SF1", "STOCKS", "FUNDAMENTALS"])]
    cat = tk.get("category", pd.Series("", index=tk.index)).fillna("")
    keep = tk[cat.str.contains("Common Stock", case=False) | tk["ticker"].isin(want_mvp)].drop_duplicates("ticker")
    sector = dict(zip(keep["ticker"], keep.get("sector", pd.Series("", index=keep.index)).fillna("")))
    fama = dict(zip(keep["ticker"], keep.get("famaindustry", pd.Series("", index=keep.index)).fillna("")))
    want = set(keep["ticker"])
    parts = []
    for ch in _open_csv(raw / "stocks.zip", usecols=lambda c: c in ("ticker", "date", "closeadj"),
                        chunksize=2_000_000, dtype={"ticker": str}):
        parts.append(ch[ch["ticker"].isin(want)])
    px = pd.concat(parts, ignore_index=True)
    del parts
    px["date"] = pd.to_datetime(px["date"].astype(str).str[:10])
    px = px.sort_values(["ticker", "date"])
    log(f"tickers {len(want):,}; price rows {len(px):,}")
    fparts = []
    for ch in _open_csv(raw / "fundamentals.zip", chunksize=500_000, dtype=str):
        ch.columns = [c.lower() for c in ch.columns]
        dk = "datekey" if "datekey" in ch.columns else "date"
        cols = [c for c in ("revenue", "netinc", "equity", "debt", "marketcap") if c in ch.columns]
        ch = ch[(ch["dimension"] == "ART") & ch["ticker"].isin(want)][["ticker", dk] + cols].rename(columns={dk: "datekey"})
        fparts.append(ch)
    fu = pd.concat(fparts, ignore_index=True)
    fu["datekey"] = pd.to_datetime(fu["datekey"].str[:10], errors="coerce")
    for c in ("revenue", "netinc", "equity", "debt", "marketcap"):
        fu[c] = pd.to_numeric(fu[c], errors="coerce") if c in fu else np.nan
    fu = fu.dropna(subset=["datekey"]).sort_values(["ticker", "datekey"])
    fu_g = dict(tuple(fu.groupby("ticker")))
    secs = {s: i for i, s in enumerate(sorted(set(sector.values())))}
    famas = {s: i for i, s in enumerate(sorted(set(fama.values())))}
    units = []
    for t, g in px.groupby("ticker", sort=False):
        c = g["closeadj"].values.astype(float)
        if len(c) < 300:
            continue
        ok = (c[1:] > 0) & (c[:-1] > 0)
        r = np.clip(np.where(ok, c[1:] / np.where(c[:-1] > 0, c[:-1], 1) - 1, 0.0), -0.95, 3.0)
        dates = pd.DatetimeIndex(g["date"].values[1:])
        n = len(dates)
        cpx = c[1:]
        u = {"name": t, "mvp": t in want_mvp, "ind": famas.get(fama.get(t, ""), -1),
             "sector": secs.get(sector.get(t, ""), -1), "dates": dates, "ret": r}
        for k in ("logmcap", "ey", "bm", "de", "revg"):
            u[k] = np.full(n, np.nan)
        f = fu_g.get(t)
        if f is not None and len(f):
            fk = f["datekey"].values
            j = np.searchsorted(fk, dates.values, side="right") - 1
            has = j >= 0
            jj = np.where(has, j, 0)
            pi = np.searchsorted(dates.values, fk, side="right") - 1
            p_at = np.where(pi >= 0, cpx[np.clip(pi, 0, n - 1)], np.nan)
            mc = f["marketcap"].values[jj] * cpx / p_at[jj]
            mc = np.where(has & (mc > 0), mc, np.nan)
            u["logmcap"] = np.log(mc)
            u["ey"] = np.where(has, f["netinc"].values[jj] / mc, np.nan)
            u["bm"] = np.where(has, f["equity"].values[jj] / mc, np.nan)
            eq = f["equity"].values[jj]
            u["de"] = np.where(has & (eq > 0), f["debt"].values[jj] / np.where(eq > 0, eq, 1), np.nan)
            rev = f["revenue"].values
            fy = np.searchsorted(fk, fk - np.timedelta64(330, "D"), side="right") - 1
            prev = np.where(fy >= 0, rev[np.clip(fy, 0, None)], np.nan)
            gr = np.where(prev > 0, rev / np.where(prev > 0, prev, 1) - 1, np.nan)
            u["revg"] = np.where(has, gr[jj], np.nan)
        units.append(u)
    # The market: Kenneth French's market return, and after its last day the
    # value-weighted return of the large stocks here (so today's traits exist).
    mkt = ff_market()
    end = mkt.index.max()
    rows = defaultdict(lambda: [0.0, 0.0])
    for u in units:
        k = np.nonzero(u["dates"] > end)[0]
        for i in k:
            if i == 0:
                continue
            w = np.exp(u["logmcap"][i - 1]) if np.isfinite(u["logmcap"][i - 1]) else 0.0
            if w >= UNIVERSE_MIN:
                a = rows[u["dates"][i]]
                a[0] += w * u["ret"][i]
                a[1] += w
    fill = pd.Series({d: a[0] / a[1] for d, a in rows.items() if a[1] > 0}).sort_index()
    mkt = pd.concat([mkt, fill]).sort_index()
    mkt = mkt[~mkt.index.duplicated()]
    for u in units:
        u.update(traits(u["dates"], u["ret"], mkt))
    log(f"stock units {len(units):,} (MVP {sum(u['mvp'] for u in units)}); market through {mkt.index.max().date()}")
    return units, mkt


FEATS = ["beta", "vol60", "vol252", "mom252", "mom21", "logmcap", "ey", "bm", "de", "revg"]


def observations(units: list[dict], ev: list[dict], mkt: pd.Series) -> pd.DataFrame:
    ed = np.array([np.datetime64(e["day0"]) for e in ev])
    edays = np.array([e["days"] for e in ev])
    mv = mkt.rolling(21, min_periods=15).std()
    mprev = mv.index.searchsorted(pd.DatetimeIndex(ed), side="left") - 1
    mvol = mv.values[np.clip(mprev, 0, len(mv) - 1)]
    cols = defaultdict(list)
    for ui, u in enumerate(units):
        dates = u["dates"].values
        n = len(dates)
        cum = np.concatenate([[0.0], np.cumsum(np.log1p(u["ret"]))])
        idx = np.searchsorted(dates, ed, side="left")
        idc = np.clip(idx, 0, n - 1)
        gap = (dates[idc] - ed) / np.timedelta64(1, "D")
        okk = (idx < n) & (gap <= 5) & (idx >= 253) & (idx + edays <= n)
        if not okk.any():
            continue
        k = np.nonzero(okk)[0]
        i = idx[k]
        y = np.expm1(cum[i + edays[k]] - cum[i])
        prev = i - 1
        f = {nm: u[nm][prev] for nm in FEATS}
        good = np.isfinite(f["vol60"]) & (f["vol60"] > 0) & np.isfinite(y)
        cols["unit"].append(np.full(good.sum(), ui))
        cols["ev"].append(k[good])
        cols["y"].append(y[good])
        for nm in f:
            cols[nm].append(f[nm][good])
    df = pd.DataFrame({c: np.concatenate(v) for c, v in cols.items()})
    E = pd.DataFrame(ev)
    for c in ("change", "dir", "step", "size", "days", "day0"):
        df[c] = E[c].values[df["ev"].values]
    df["mvol"] = mvol[df["ev"].values]
    d = pd.to_datetime(df["day0"])
    df["yearf"] = d.dt.year + (d.dt.dayofyear - 1) / 365.25
    df["mvp"] = np.array([u["mvp"] for u in units])[df["unit"].values]
    df["ind"] = np.array([u["ind"] for u in units])[df["unit"].values]
    df["sector"] = np.array([u["sector"] for u in units])[df["unit"].values]
    df["uni"] = df["logmcap"] >= np.log(UNIVERSE_MIN)
    df["scale"] = df["vol60"] * np.sqrt(df["days"])
    df["z"] = df["y"] / df["scale"]
    df["cell"] = df["change"] + "|" + df["dir"] + "|" + df["step"].astype(str)
    df["cd"] = df["change"] + "|" + df["dir"]
    return df


# --------------------------------------------------------------- methods --

def quant(x: np.ndarray, qs) -> np.ndarray:
    xs = np.sort(x)
    n = len(xs)
    return np.array([xs[max(0, min(n - 1, int(round(q * (n - 1)))))] for q in qs])


def design(df: pd.DataFrame, cells: list[str], cds: list[str], inds: list, secs: list) -> pd.DataFrame:
    X = pd.DataFrame(index=df.index)
    X["beta"] = df["beta"].clip(-1, 4)
    X["vratio"] = np.log(df["vol60"] / df["vol252"]).clip(-2, 2)
    X["mom252"] = df["mom252"].clip(-0.95, 5)
    X["mom21"] = df["mom21"].clip(-0.8, 2)
    X["mvol_rel"] = np.log(df["mvol"] / df["vol60"]).clip(-4, 2)
    X["size"] = df["size"]
    X["logmcap"] = df["logmcap"]
    X["ey"] = df["ey"].clip(-1, 1)
    X["bm"] = df["bm"].clip(-1, 5)
    X["de"] = df["de"].clip(0, 10)
    X["revg"] = df["revg"].clip(-1, 5)
    X["cell"] = pd.Categorical(df["cell"], categories=cells)
    X["cd"] = pd.Categorical(df["cd"], categories=cds)
    X["ind"] = pd.Categorical(df["ind"], categories=inds)
    X["sector"] = pd.Categorical(df["sector"], categories=secs)
    return X


class Trees:
    """LightGBM quantile models of the move in swing units (as the test's 'trees')."""

    def __init__(self, tr: pd.DataFrame, cats: dict, cap: int = 600_000, seed: int = 7):
        import lightgbm as lgb
        if len(tr) > cap:
            tr = tr.iloc[np.random.default_rng(seed).choice(len(tr), cap, replace=False)]
        self.cats = cats
        X = design(tr, **cats)
        mdl = max(200, len(tr) // 2000)
        self.models = []
        for q in QS:
            m = lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=300, learning_rate=0.05,
                                  num_leaves=31, min_child_samples=mdl, subsample=0.8, subsample_freq=1,
                                  colsample_bytree=0.8, verbose=-1, random_state=seed)
            m.fit(X, tr["z"].values)
            self.models.append(m)

    def predict_z(self, df: pd.DataFrame) -> np.ndarray:
        X = design(df, **self.cats)
        out = np.column_stack([m.predict(X) for m in self.models])
        out.sort(axis=1)
        return out


def pooled_z(tr: pd.DataFrame) -> dict:
    return {k: np.sort(g["z"].values) for k, g in tr.groupby("cell")}


def qhat_of(lo: np.ndarray, hi: np.ndarray, z: np.ndarray) -> float:
    e = np.maximum(lo - z, z - hi)
    return float(np.quantile(e, 0.8)) if len(e) else 0.0


def step_uses(ev: list[dict], before: float | None) -> dict:
    """For each change, direction and step: the steps whose days it uses,
    pooled as the site pools them (scripts/what_if_data.py pooled: a step with
    under 10 past days joins the next milder one, the mildest the next one up)."""
    import what_if_data as wd
    days = defaultdict(lambda: defaultdict(list))
    for e in ev:
        y = int(e["day0"][:4]) + (dt.date.fromisoformat(e["day0"]).timetuple().tm_yday - 1) / 365.25
        if before is None or y < before:
            days[(e["change"], e["dir"])][STEPS[e["step"]]].append(e["day0"])
    out = {}
    for (c, d), st in days.items():
        for s, info in wd.pooled(st).items():
            use = [x for x in STEPS if set(st.get(x, [])) & set(info["days"])]
            out[(c, d, STEPS.index(s))] = {"use": [STEPS.index(x) for x in use], "pooled": info["pooled"],
                                           "days": len(info["days"]),
                                           "main": STEPS.index(max(use, key=lambda x: len(st.get(x, []))))}
    return out


def build(uni: pd.DataFrame, at: float, cats: dict, cap: int, uses: dict) -> dict:
    """Both ways built from these moves, with calibration on the last years."""
    def pool_q(tr):
        z = {k: g["z"].values for k, g in tr.groupby(["change", "dir", "step"])}
        out = {}
        for key, u in uses.items():
            parts = [z[(key[0], key[1], s)] for s in u["use"] if (key[0], key[1], s) in z]
            if parts:
                out[key] = np.sort(np.concatenate(parts))
        return out
    b = {"uses": uses, "pool": pool_q(uni)}
    b["pq"] = {k: quant(v, QS) for k, v in b["pool"].items()}
    fit = uni[uni["yearf"] < at - CAL_YEARS]
    cal = uni[uni["yearf"] >= at - CAL_YEARS]
    fq = {k: quant(v, QS) for k, v in pool_q(fit).items()}
    keys = list(zip(cal["change"], cal["dir"], cal["step"]))
    ok = np.array([k in fq for k in keys])
    qq = np.array([fq[k] for k, o in zip(keys, ok) if o])
    b["qhat_similar"] = qhat_of(qq[:, 0], qq[:, 2], cal["z"].values[ok]) if len(qq) else 0.0
    pc = Trees(fit, cats, cap).predict_z(main_cell(cal, uses))
    b["qhat_model"] = qhat_of(pc[:, 0], pc[:, 2], cal["z"].values)
    b["trees"] = Trees(uni, cats, cap)
    log(f"  built to {at:.1f}: calibration similar {b['qhat_similar']:+.3f}, model {b['qhat_model']:+.3f} swings")
    return b


def main_cell(df: pd.DataFrame, uses: dict) -> pd.DataFrame:
    """Rows with their step as pooled (a step with too few days takes its main step's)."""
    st = [uses.get((c, d, s), {}).get("main", s) for c, d, s in zip(df["change"], df["dir"], df["step"])]
    out = df.copy()
    out["step"] = st
    out["cell"] = out["change"] + "|" + out["dir"] + "|" + out["step"].astype(str)
    return out


def intervals(b: dict, df: pd.DataFrame) -> dict:
    """10th, 50th and 90th percentile in swing units for these rows, both ways, calibrated."""
    sim = np.array([b["pq"].get(k, [np.nan] * 3) for k in zip(df["change"], df["dir"], df["step"])], dtype=float)
    sim[:, 0] -= b["qhat_similar"]
    sim[:, 2] += b["qhat_similar"]
    mod = b["trees"].predict_z(main_cell(df, b["uses"]))
    mod[:, 0] -= b["qhat_model"]
    mod[:, 2] += b["qhat_model"]
    mod.sort(axis=1)
    return {"similar": sim, "model": mod}


def stretch(grid: np.ndarray, src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Map a sorted set so its 10th, 50th and 90th percentiles (src) fall on
    dst, piece by piece, keeping the outer slopes."""
    s10, s50, s90 = src
    d10, d50, d90 = dst
    lo = (d50 - d10) / max(s50 - s10, 1e-9)
    hi = (d90 - d50) / max(s90 - s50, 1e-9)
    return np.where(grid < s50, d50 + (grid - s50) * lo, d50 + (grid - s50) * hi)


def grid_of(sorted_z: np.ndarray) -> np.ndarray:
    n = len(sorted_z)
    pos = (np.arange(GRID) + 0.5) / GRID * (n - 1)
    return np.interp(pos, np.arange(n), sorted_z)


def stats(xs: np.ndarray) -> dict:
    q = quant(xs, QS)
    return {"mid": round(float(q[1]), 5), "lo": round(float(q[0]), 5), "hi": round(float(q[2]), 5)}


def check(g: pd.DataFrame) -> dict:
    """Range and lean check for one stock, change and direction (as the test)."""
    n = len(g)
    if n < MIN_TEST:
        return {"range_ok": False, "lean_ok": False, "test": n, "why": "too few days to check"}
    inside = float(g["inside"].mean())
    pm, ym = float(g["pm"].mean()), float(g["y"].median())
    return {"range_ok": RANGE_OK[0] <= inside <= RANGE_OK[1], "lean_ok": pm != 0 and ym != 0 and (pm > 0) == (ym > 0),
            "inside": round(inside, 3), "test": n}


# ------------------------------------------------------------------ main --

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=RAW)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--asof")
    ap.add_argument("--cap", type=int, default=600_000, help="most moves per tree fit")
    ap.add_argument("--keep-raw", action="store_true", help="leave downloaded tables in place")
    a = ap.parse_args()
    today = a.asof or dt.datetime.now(dt.timezone.utc).date().isoformat()
    mvp = {r["ticker"]: r for r in read_csv(MVP_LIST)}
    have = all((a.raw / f"{t}.zip").exists() or (a.raw / f"{t}.csv").exists()
               for t in ("tickers", "stocks", "fundamentals"))
    if not have:
        if not os.environ.get("SHARADAR_API_KEY", "").strip():
            print("No SHARADAR_API_KEY and no tables: no models this run.")
            return 0
        download(a.raw)
    ev = events()
    units, mkt = load_units(a.raw, mvp)
    if not have and not a.keep_raw:
        for t in ("tickers", "stocks", "fundamentals"):
            (a.raw / f"{t}.zip").unlink(missing_ok=True)
    df = observations(units, ev, mkt)
    uni = df[df["uni"]]
    log(f"moves {len(df):,}; large-stock moves {len(uni):,}")
    cats = {"cells": sorted(df["cell"].unique()), "cds": sorted(df["cd"].unique()),
            "inds": sorted(df["ind"].unique()), "secs": sorted(df["sector"].unique())}

    # Checks: built only from days before 2010, judged on each MVP stock's moves from 2010 on.
    u_chk = step_uses(ev, SPLIT)
    b_chk = build(uni[uni["yearf"] < SPLIT], SPLIT, cats, a.cap, u_chk)
    te = df[df["mvp"] & (df["yearf"] >= SPLIT)]
    te = te[[(c, d, s) in u_chk for c, d, s in zip(te["change"], te["dir"], te["step"])]]
    iv = intervals(b_chk, te)
    checks, total = {}, {}
    y = te["y"].values
    sc = te["scale"].values
    for m in ("similar", "model"):
        p = iv[m] * sc[:, None]
        ok = np.isfinite(p).all(axis=1)
        inside = (y >= p[:, 0]) & (y <= p[:, 2])
        total[m] = {"inside": round(float(inside[ok].mean()), 4), "moves": int(ok.sum()),
                    "width": round(float(np.median((p[ok, 2] - p[ok, 0]))), 5)}
        t2 = te[ok].assign(inside=inside[ok], pm=p[ok, 1])
        checks[m] = {k: check(g) for k, g in t2.groupby(["unit", "change", "dir"])}
    log(f"checks: similar {total['similar']}, model {total['model']}")

    # The page's ways: built from every day, applied to each MVP stock's traits today.
    u_all = step_uses(ev, None)
    b = build(uni, float(df["yearf"].max()) + 1 / 365.25, cats, a.cap, u_all)
    mv = mkt.rolling(21, min_periods=15).std()
    mvol_now = float(mv.iloc[-1])
    sizes = pd.DataFrame(ev).groupby(["change", "dir", "step"])["size"].median().to_dict()
    # Days behind each step: the news days that have moves in the pool (the
    # pool starts when the stock data does, so this can be fewer than the
    # site's count since 1994).
    dd = {k: set(g["day0"]) for k, g in uni.groupby(["change", "dir", "step"])}
    nday = {(c, d, s): len(set().union(*[dd.get((c, d, x), set()) for x in v["use"]])) or v["days"]
            for (c, d, s), v in u_all.items()}
    rows = []
    for ui, u in enumerate(units):
        if not u["mvp"] or not np.isfinite(u["vol60"][-1]) or u["vol60"][-1] <= 0:
            continue
        for (c, d, s) in u_all:
            r = {nm: u[nm][-1] for nm in FEATS}
            r.update(unit=ui, change=c, dir=d, step=s, size=sizes.get((c, d, s), 0.0), days=DAYS[c],
                     mvol=mvol_now, ind=u["ind"], sector=u["sector"])
            rows.append(r)
    now = pd.DataFrame(rows)
    now["scale"] = now["vol60"] * np.sqrt(now["days"])
    now["cell"] = now["change"] + "|" + now["dir"] + "|" + now["step"].astype(str)
    now["cd"] = now["change"] + "|" + now["dir"]
    ivn = intervals(b, now)
    companies = {}
    for i, r in enumerate(now.itertuples(index=False)):
        t = units[r.unit]["name"]
        key = (r.change, r.dir, r.step)
        pool = b["pool"].get(key)
        if pool is None:
            continue
        grid = grid_of(pool)
        src = b["pq"][key]
        comp = companies.setdefault(t, {"swing": round(float(r.vol60), 5), "similar": {}, "model": {}})
        for m in ("similar", "model"):
            moves = np.round(stretch(grid, src, ivn[m][i]) * r.scale, 5)
            st = {"m": moves.tolist(), "n": nday[key], "moves": int(len(pool)), "pooled": u_all[key]["pooled"], **stats(moves)}
            comp[m].setdefault(r.change, {}).setdefault(r.dir, {"steps": {}})["steps"][STEPS[r.step]] = st
    # checks into each company, plus its total over every change
    for m in ("similar", "model"):
        per = defaultdict(lambda: [0, 0, 0, 0])
        for (ui, c, d), chk in checks[m].items():
            t = units[ui]["name"]
            if t not in companies or c not in companies[t][m] or d not in companies[t][m][c]:
                continue
            companies[t][m][c][d]["check"] = chk
            if chk.get("inside") is not None:
                a4 = per[t]
                a4[0] += chk["inside"] * chk["test"]
                a4[1] += chk["test"]
                a4[2] += 1
                a4[3] += chk["range_ok"]
        for t, comp in companies.items():
            for c, dirs in comp[m].items():
                for d, v in dirs.items():
                    v.setdefault("check", {"range_ok": False, "lean_ok": False, "test": 0, "why": "too few days to check"})
            a4 = per.get(t)
            comp[m + "_total"] = ({"inside": round(a4[0] / a4[1], 3), "test": a4[1], "changes": a4[2], "passed": a4[3]}
                                  if a4 and a4[1] else None)
    a.out.mkdir(parents=True, exist_ok=True)
    out = {"asof": today, "data_through": str(mkt.index.max().date()), "split": SPLIT, "range_ok": RANGE_OK,
           "since": int(uni["yearf"].min()),
           "grid": GRID, "universe": {"stocks": int(uni["unit"].nunique()), "moves": int(len(uni))},
           "calibration": {"similar": round(b["qhat_similar"], 4), "model": round(b["qhat_model"], 4)},
           "test": total, "companies": companies}
    path = a.out / f"models_{today}.json"
    path.write_text(json.dumps(out), encoding="utf-8")
    log(f"What if models for {len(companies)} companies -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
