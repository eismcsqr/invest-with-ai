"""What if model research (Dec 30 2026). Research only: nothing here feeds the site.

Compares ways to predict a stock's move on a past-news day:
  replay      the site today: the stock's own past moves on days of that
              change and size (pooled with milder sizes below 10 days)
  scaled      cross-stock replay: moves on those days for every stock,
              measured in each stock's own usual daily swing, then scaled
              back by this stock's swing going into the day
  linear      quantile regression across stocks on traits
  trees       boosted trees (LightGBM quantile) across stocks on traits
on two groupings of past days ("current" sizes, "finer" sizes with a
language-model grade of each tariff notice), and three ways to use history
("all" days, "recent7" = the last 7 years only, "weighted" = all days,
a day 5 years older counting half).

Protocols (every method is built only from days before the days it is
judged on):
  split2010   build before 2010, judge 2010 on
  test2022    build before 2022, judge 2022 on (all vs recent vs weighted)
  yearly      for each year from 2010: build before it, judge that year

Panels: "groups" (Kenneth French's 49 industry portfolios, no key needed) or
"stocks" (Sharadar daily prices and fundamentals, personal licence: the
data and any per-company result stay on the runner; only aggregate scores
are written).

    python research.py --panel groups --out results/
    python research.py --panel stocks --raw raw/sharadar --out results/
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import events as evmod  # noqa: E402

QS = (0.1, 0.5, 0.9)
MIN_DAYS = 10
HALF_LIFE = 5.0
TECH49 = ["Chips", "Softw", "Hardw", "BusSv"]
GROUP49 = {"Chips": "Chips", "Chip equipment": "Chips", "Electronic parts": "Chips",
           "Hardware and storage": "Hardw", "Networking": "Hardw",
           "Software": "Softw", "IT services": "BusSv", "Internet platforms": "BusSv"}
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


# ------------------------------------------------------------------ data --

def market(root: Path) -> pd.Series:
    ff = pd.read_csv(root / "data/french/ff_factors_daily.csv")
    ff["date"] = pd.to_datetime(ff["date"])
    return pd.Series(((ff["mkt_rf"] + ff["rf"]) / 100).values, index=ff["date"])


def traits(dates: pd.DatetimeIndex, r: np.ndarray, mkt: pd.Series) -> dict[str, np.ndarray]:
    """Price traits known at the close of each day (use index i-1 for day i)."""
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


def group_units(root: Path, mkt: pd.Series) -> list[dict]:
    df = pd.read_csv(root / "data/french/industry49_daily_vw.csv")
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"] >= "1990-01-01"].set_index("date")
    units = []
    for k, g in enumerate(df.columns):
        v = pd.to_numeric(df[g], errors="coerce")
        v = v[(v > -99) & v.notna()] / 100
        if len(v) < 500:
            continue
        u = {"name": g, "kind": "group", "eval": g in TECH49, "ind": k, "dates": v.index,
             "ret": v.values.astype(float)}
        u.update(traits(v.index, u["ret"], mkt))
        units.append(u)
    return units


def _zip_csv(path: Path, usecols=None, chunksize=None, dtype=None):
    import zipfile
    if zipfile.is_zipfile(path):
        zf = zipfile.ZipFile(path)
        cand = [i for i in zf.infolist() if i.filename.lower().endswith(".csv")] or zf.infolist()
        name = max(cand, key=lambda i: i.file_size).filename
        return pd.read_csv(zf.open(name), usecols=usecols, chunksize=chunksize, dtype=dtype)
    return pd.read_csv(path, usecols=usecols, chunksize=chunksize, dtype=dtype)


def stock_units(root: Path, raw: Path, mkt: pd.Series) -> list[dict]:
    mvp = pd.read_csv(root / "config/mvp_list.csv")
    mvp_t = {t.replace("-", "."): g for t, g in zip(mvp["ticker"], mvp["group"])}
    mvp_t.update({t: g for t, g in zip(mvp["ticker"], mvp["group"])})
    tk = _zip_csv(raw / "tickers.zip")
    tk.columns = [c.lower() for c in tk.columns]
    if "table" in tk.columns:
        tk = tk[tk["table"].astype(str).str.upper().isin(["SEP", "SF1", "STOCKS", "FUNDAMENTALS"])]
    cat = tk.get("category", pd.Series("", index=tk.index)).fillna("").astype(str)
    keep = tk[cat.str.contains("Common Stock", case=False, na=False) | tk["ticker"].isin(mvp_t)]
    keep = keep.drop_duplicates("ticker")
    sector = dict(zip(keep["ticker"], keep.get("sector", pd.Series("", index=keep.index)).fillna("").astype(str)))
    fama = dict(zip(keep["ticker"], keep.get("famaindustry", pd.Series("", index=keep.index)).fillna("").astype(str)))
    want = set(keep["ticker"])
    log(f"tickers kept {len(want)} of {tk['ticker'].nunique()}; categories e.g. {cat.value_counts().head(4).to_dict()}")
    if not want:
        raise SystemExit("no tickers kept")
    parts = []
    for ch in _zip_csv(raw / "stocks.zip", usecols=lambda c: c in ("ticker", "date", "closeadj"),
                       chunksize=2_000_000):
        ch = ch[ch["ticker"].isin(want)]
        parts.append(ch)
    px = pd.concat(parts, ignore_index=True)
    del parts
    px["date"] = pd.to_datetime(px["date"].astype(str).str[:10])
    px = px.sort_values(["ticker", "date"])
    log(f"price rows {len(px):,}")
    fcols = None
    fparts = []
    for ch in _zip_csv(raw / "fundamentals.zip", chunksize=500_000, dtype=str):
        ch.columns = [c.lower() for c in ch.columns]
        dk = "datekey" if "datekey" in ch.columns else "date"
        ch = ch[(ch["dimension"] == "ART") & ch["ticker"].isin(want)]
        fcols = [c for c in ("revenue", "netinc", "equity", "debt", "marketcap") if c in ch.columns]
        ch = ch[["ticker", dk] + fcols].rename(columns={dk: "datekey"})
        fparts.append(ch)
    fu = pd.concat(fparts, ignore_index=True)
    fu["datekey"] = pd.to_datetime(fu["datekey"].str[:10], errors="coerce")
    for c in fcols:
        fu[c] = pd.to_numeric(fu[c], errors="coerce")
    fu = fu.dropna(subset=["datekey"]).sort_values(["ticker", "datekey"])
    log(f"fundamental rows {len(fu):,}")
    secs = {s: i for i, s in enumerate(sorted(set(sector.values())))}
    famas = {s: i for i, s in enumerate(sorted(set(fama.values())))}
    fu_g = dict(tuple(fu.groupby("ticker")))
    units = []
    for t, g in px.groupby("ticker", sort=False):
        c = g["closeadj"].values.astype(float)
        d = pd.DatetimeIndex(g["date"].values)
        ok = (c[1:] > 0) & (c[:-1] > 0)
        if ok.sum() < 300:
            continue
        r = np.where(ok, c[1:] / np.where(c[:-1] > 0, c[:-1], 1) - 1, 0.0)
        r = np.clip(r, -0.95, 3.0)
        dates = d[1:]
        u = {"name": t, "kind": "stock", "eval": t in mvp_t, "mvp_group": GROUP49.get(mvp_t.get(t, ""), "BusSv"),
             "ind": famas.get(fama.get(t, ""), -1), "sector": secs.get(sector.get(t, ""), -1),
             "dates": dates, "ret": r}
        u.update(traits(dates, r, mkt))
        # point-in-time fundamentals: latest annual-to-date (trailing 12 months) filing before each day
        f = fu_g.get(t)
        n = len(dates)
        for k in ("logmcap", "ey", "bm", "de", "revg"):
            u[k] = np.full(n, np.nan)
        if f is not None and len(f):
            fk = f["datekey"].values
            j = np.searchsorted(fk, dates.values, side="right") - 1
            has = j >= 0
            jj = np.where(has, j, 0)
            # price at each filing date, to move its market value to today
            pi = np.searchsorted(dates.values, fk, side="right") - 1
            cpx = c[1:]
            p_at = np.where(pi >= 0, cpx[np.clip(pi, 0, n - 1)], np.nan)
            mc_f = f["marketcap"].values if "marketcap" in f else np.full(len(f), np.nan)
            mc = mc_f[jj] * cpx / p_at[jj]
            mc = np.where(has & (mc > 0), mc, np.nan)
            u["logmcap"] = np.log(mc)
            for k, col in (("ey", "netinc"), ("bm", "equity")):
                if col in f:
                    u[k] = np.where(has, f[col].values[jj] / mc, np.nan)
            if "debt" in f and "equity" in f:
                eq = f["equity"].values[jj]
                u["de"] = np.where(has & (eq > 0), f["debt"].values[jj] / np.where(eq > 0, eq, 1), np.nan)
            if "revenue" in f:
                rev = f["revenue"].values
                # revenue a year earlier: the latest filing at least ~330 days before this one
                fy = np.searchsorted(fk, fk - np.timedelta64(330, "D"), side="right") - 1
                prev = np.where(fy >= 0, rev[np.clip(fy, 0, None)], np.nan)
                gr = np.where(prev > 0, rev / np.where(prev > 0, prev, 1) - 1, np.nan)
                u["revg"] = np.where(has, gr[jj], np.nan)
        units.append(u)
    log(f"stock units {len(units)} (MVP with prices {sum(u['eval'] for u in units)})")
    return units


# ---------------------------------------------------------- observations --

FEATS_PRICE = ["beta", "vol60", "vol252", "mom252", "mom21"]
FEATS_FUND = ["logmcap", "ey", "bm", "de", "revg"]


def observations(units: list[dict], events: list[dict], mkt: pd.Series, end: str) -> pd.DataFrame:
    ev = [e for e in events if e["day0"] <= end]
    ed = np.array([np.datetime64(e["day0"]) for e in ev])
    edays = np.array([e["days"] for e in ev])
    mv = mkt.rolling(21, min_periods=15).std()
    mvol = mv.reindex(pd.DatetimeIndex(ed), method="ffill").shift(0).values  # filled from the prior close
    # use the market's swing up to the day before: look up the previous trading day
    mprev = mv.index.searchsorted(pd.DatetimeIndex(ed), side="left") - 1
    mvol = mv.values[np.clip(mprev, 0, len(mv) - 1)]
    fund = any(u["kind"] == "stock" for u in units)
    cols = defaultdict(list)
    for ui, u in enumerate(units):
        dates = u["dates"].values
        n = len(dates)
        cum = np.concatenate([[0.0], np.cumsum(np.log1p(u["ret"]))])
        idx = np.searchsorted(dates, ed, side="left")
        okk = (idx < n)
        idc = np.clip(idx, 0, n - 1)
        gap = (dates[idc] - ed) / np.timedelta64(1, "D")
        okk &= (gap <= 5) & (idx >= 253) & (idx + edays <= n)
        if not okk.any():
            continue
        k = np.nonzero(okk)[0]
        i = idx[k]
        y = np.expm1(cum[i + edays[k]] - cum[i])
        prev = i - 1
        f = {nm: (u[nm] if nm in u else np.full(n, np.nan))[prev] for nm in FEATS_PRICE + (FEATS_FUND if fund else [])}
        good = np.isfinite(f["vol60"]) & (f["vol60"] > 0) & np.isfinite(y)
        k, y, prev = k[good], y[good], prev[good]
        cols["unit"].append(np.full(len(k), ui))
        cols["ev"].append(k)
        cols["y"].append(y)
        for nm in f:
            cols[nm].append(f[nm][good])
    df = pd.DataFrame({c: np.concatenate(v) for c, v in cols.items()})
    E = pd.DataFrame(ev)
    for c in ("change", "dir", "fdir", "cur", "fine", "size", "grade", "days", "day0"):
        df[c] = E[c].values[df["ev"].values]
    df["mvol"] = mvol[df["ev"].values]
    df["date"] = pd.to_datetime(df["day0"])
    df["yearf"] = df["date"].dt.year + (df["date"].dt.dayofyear - 1) / 365.25
    df["eval"] = np.array([u["eval"] for u in units])[df["unit"].values]
    df["kind"] = np.array([u["kind"] for u in units])[df["unit"].values]
    df["ind"] = np.array([u.get("ind", -1) for u in units])[df["unit"].values]
    if fund:
        df["sector"] = np.array([u.get("sector", -1) for u in units])[df["unit"].values]
    df["scale"] = df["vol60"] * np.sqrt(df["days"])
    df["z"] = df["y"] / df["scale"]
    return df


# ------------------------------------------------------------ quantiles --

def wquant(x: np.ndarray, w: np.ndarray | None, qs=QS) -> np.ndarray:
    if w is None:
        xs = np.sort(x)
        n = len(xs)
        return np.array([xs[max(0, min(n - 1, int(round(q * (n - 1)))))] for q in qs])
    o = np.argsort(x)
    xs, ws = x[o], w[o]
    c = np.cumsum(ws)
    c = (c - 0.5 * ws) / c[-1]
    return np.interp(qs, c, xs)


def cellkey(df: pd.DataFrame, scheme: str):
    d = df["dir"] if scheme == "cur" else df["fdir"]
    s = df["cur"] if scheme == "cur" else df["fine"]
    return df["change"].values, d.values, s.values


def pooled_steps(have: dict[int, int], s: int) -> list[int]:
    """Steps used for step s: s, then milder ones while under MIN_DAYS, then the next one up."""
    steps = sorted(have)
    use, n = [s], have.get(s, 0)
    lower = [x for x in steps if x < s][::-1]
    upper = [x for x in steps if x > s]
    for x in lower:
        if n >= MIN_DAYS:
            break
        use.append(x)
        n += have[x]
    for x in upper:
        if n >= MIN_DAYS:
            break
        use.append(x)
        n += have[x]
    return use


def replay(tr: pd.DataFrame, te: pd.DataFrame, w: np.ndarray | None, scheme: str, scaled: bool,
           fallback: dict | None) -> np.ndarray:
    """Replay quantiles. scaled=False: each unit's own days (the site);
    scaled=True: every unit's days in units of usual swing, times this unit's swing."""
    out = np.full((len(te), 3), np.nan)
    tc, td, ts = cellkey(tr, scheme)
    ec, edir, es = cellkey(te, scheme)
    val = tr["z"].values if scaled else tr["y"].values
    ww = w if w is not None else None
    if scaled:
        pools = defaultdict(lambda: defaultdict(list))
        for i, (c, d, s) in enumerate(zip(tc, td, ts)):
            pools[(c, d)][s].append(i)
        cache = {}
        te_keys = list(zip(ec, edir, es))
        for j, key in enumerate(te_keys):
            if key not in cache:
                p = pools.get(key[:2], {})
                have = {k: len(v) for k, v in p.items()}
                if not have:
                    cache[key] = None
                else:
                    ii = np.concatenate([p[x] for x in pooled_steps(have, key[2]) if x in p])
                    cache[key] = wquant(val[ii], None if ww is None else ww[ii])
            q = cache[key]
            if q is not None:
                out[j] = q
        return out * te["scale"].values[:, None]
    # own days per unit
    pools = defaultdict(lambda: defaultdict(list))
    tu = tr["unit"].values
    for i, (u, c, d, s) in enumerate(zip(tu, tc, td, ts)):
        pools[(u, c, d)][s].append(i)
    cache = {}
    eu = te["unit"].values
    for j in range(len(te)):
        key = (eu[j], ec[j], edir[j], es[j])
        if key not in cache:
            q = None
            for unit in [key[0]] + ([fallback[key[0]]] if fallback and key[0] in fallback else []):
                p = pools.get((unit, key[1], key[2]), {})
                have = {k: len(v) for k, v in p.items()}
                if not have:
                    continue
                use = [x for x in pooled_steps(have, key[3]) if x in p]
                ii = np.concatenate([p[x] for x in use])
                if len(ii) >= MIN_DAYS:
                    q = wquant(val[ii], None if ww is None else ww[ii])
                    break
            cache[key] = q
        if cache[key] is not None:
            out[j] = cache[key]
    return out


def design(df: pd.DataFrame, scheme: str, fund: bool, cats=None):
    c, d, s = cellkey(df, scheme)
    cell = pd.Series([f"{a}|{b}|{x}" for a, b, x in zip(c, d, s)], index=df.index)
    cd = pd.Series([f"{a}|{b}" for a, b in zip(c, d)], index=df.index)
    X = pd.DataFrame(index=df.index)
    X["beta"] = df["beta"].clip(-1, 4)
    X["vratio"] = np.log(df["vol60"] / df["vol252"]).clip(-2, 2)
    X["mom252"] = df["mom252"].clip(-0.95, 5)
    X["mom21"] = df["mom21"].clip(-0.8, 2)
    X["mvol_rel"] = np.log(df["mvol"] / df["vol60"]).clip(-4, 2)
    X["size"] = df["size"]
    if fund:
        X["logmcap"] = df["logmcap"]
        X["ey"] = df["ey"].clip(-1, 1)
        X["bm"] = df["bm"].clip(-1, 5)
        X["de"] = df["de"].clip(0, 10)
        X["revg"] = df["revg"].clip(-1, 5)
    if scheme == "fine":
        X["grade"] = df["grade"]
    return X, cell, cd


def trees(tr, te, w, scheme, fund, cap=600_000, seed=7):
    import lightgbm as lgb
    if len(tr) > cap:
        rs = np.random.default_rng(seed).choice(len(tr), cap, replace=False)
        tr = tr.iloc[rs]
        w = None if w is None else w[rs]
    Xtr, celltr, cdtr = design(tr, scheme, fund)
    Xte, cellte, cdte = design(te, scheme, fund)
    cats = sorted(set(celltr) | set(cellte))
    cdc = sorted(set(cdtr) | set(cdte))
    for X, cell, cd, df in ((Xtr, celltr, cdtr, tr), (Xte, cellte, cdte, te)):
        X["cell"] = pd.Categorical(cell, categories=cats)
        X["cd"] = pd.Categorical(cd, categories=cdc)
        X["ind"] = pd.Categorical(df["ind"].values, categories=sorted(set(tr["ind"]) | set(te["ind"])))
        if fund:
            X["sector"] = pd.Categorical(df["sector"].values, categories=sorted(set(tr["sector"]) | set(te["sector"])))
    out = np.zeros((len(te), 3))
    mdl = max(200, len(tr) // 2000)
    for k, q in enumerate(QS):
        m = lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=300, learning_rate=0.05,
                              num_leaves=31, min_child_samples=mdl, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.8, verbose=-1, random_state=seed)
        m.fit(Xtr, tr["z"].values, sample_weight=w)
        out[:, k] = m.predict(Xte)
    out.sort(axis=1)
    return out * te["scale"].values[:, None]


def linear(tr, te, w, scheme, fund, cap=60_000, seed=7):
    import statsmodels.api as sm
    rng = np.random.default_rng(seed)
    p = None if w is None else w / w.sum()
    rs = rng.choice(len(tr), min(cap, len(tr)), replace=len(tr) < cap or p is not None, p=p)
    tr = tr.iloc[rs]
    Xtr, celltr, cdtr = design(tr, scheme, fund)
    Xte, cellte, cdte = design(te, scheme, fund)
    med = Xtr.median()
    def prep(X, cell, cd, cells, cds):
        X = X.copy()
        for c in list(X.columns):
            miss = X[c].isna()
            if miss.any() and c in ("logmcap", "ey", "bm", "de", "revg"):
                X[c + "_na"] = miss.astype(float)
            X[c] = X[c].fillna(med[c])
        D = pd.get_dummies(pd.Categorical(cell.where(cell.isin(cells)), categories=cells), dtype=float)
        D.index = X.index
        B = pd.get_dummies(pd.Categorical(cd.where(cd.isin(cds)), categories=cds), dtype=float).mul(X["beta"].values, axis=0)
        B.index = X.index
        B.columns = [f"beta*{c}" for c in B.columns]
        return pd.concat([X.drop(columns=["size"]), D, B], axis=1)
    cells = sorted(set(celltr))
    cds = sorted(set(cdtr))
    A = prep(Xtr, celltr, cdtr, cells, cds)
    T = prep(Xte, cellte, cdte, cells, cds).reindex(columns=A.columns, fill_value=0.0)
    keep = A.columns[A.std() > 0]
    A, T = A[keep], T[keep]
    mu, sd = A.mean(), A.std().replace(0, 1)
    A, T = (A - mu) / sd, (T - mu) / sd
    A.insert(0, "const", 1.0)
    T.insert(0, "const", 1.0)
    out = np.zeros((len(te), 3))
    for k, q in enumerate(QS):
        try:
            r = sm.QuantReg(tr["z"].values, A.values).fit(q=q, max_iter=2000)
            out[:, k] = T.values @ r.params
        except Exception as e:  # noqa: BLE001
            log("linear fit failed", q, e)
            out[:, k] = np.nan
    out.sort(axis=1)
    return out * te["scale"].values[:, None]


# --------------------------------------------------------------- scoring --

def pinball(y, q, a):
    d = y - q
    return np.mean(np.maximum(a * d, (a - 1) * d))


def score(te: pd.DataFrame, pred: np.ndarray, ref: np.ndarray | None = None) -> dict:
    y = te["y"].values
    ok = np.isfinite(pred).all(axis=1)
    if ref is not None:
        ok &= np.isfinite(ref).all(axis=1)
    y, p = y[ok], pred[ok]
    if len(y) == 0:
        return {"n": 0}
    inside = (y >= p[:, 0]) & (y <= p[:, 2])
    loss = np.mean([pinball(y, p[:, k], q) for k, q in enumerate(QS)])
    l50 = pinball(y, p[:, 1], 0.5)
    l50_0 = pinball(y, np.zeros_like(y), 0.5)
    out = {"n": int(len(y)), "covered": round(float(inside.mean()), 4),
           "width_med": round(float(np.median(p[:, 2] - p[:, 0])), 5),
           "loss": float(loss), "lean_skill": round(float(1 - l50 / l50_0), 4)}
    # does the lean hold: per unit and change/direction with 10+ judged days,
    # the sign of the predicted middle vs the sign of what happened
    t = te[ok].assign(pm=p[:, 1], y=y)
    g = t.groupby(["unit", "change", "dir"]).agg(pm=("pm", "mean"), ym=("y", "median"), n=("y", "size"))
    g = g[(g["n"] >= 10) & (g["pm"] != 0) & (g["ym"] != 0)]
    out["lean_holds"] = round(float(((g["pm"] > 0) == (g["ym"] > 0)).mean()), 3) if len(g) else None
    out["lean_cells"] = int(len(g))
    by = {}
    for c in sorted(t["change"].unique()):
        mm = (t["change"] == c).values
        by[c] = round(float(inside[mm].mean()), 3)
    out["covered_by_change"] = by
    if ref is not None:
        r = ref[ok]
        rl = np.mean([pinball(y, r[:, k], q) for k, q in enumerate(QS)])
        out["skill_vs_replay"] = round(float(1 - loss / rl), 4)
        out["width_vs_replay"] = round(float(np.median(p[:, 2] - p[:, 0]) / np.median(r[:, 2] - r[:, 0])), 3)
    return out


# ------------------------------------------------------------ protocols --

def weights(df: pd.DataFrame, at: float, variant: str):
    if variant != "weighted":
        return None
    return np.power(0.5, (at - df["yearf"].values) / HALF_LIFE)


def train_mask(df, start_year, variant):
    m = df["yearf"] < start_year
    if variant == "recent7":
        m &= df["yearf"] >= start_year - 7
    return m.values


def _fit(meth, tr, te, w, scheme, fund, cap):
    if meth == "scaled":
        return replay(tr, te, w, scheme, True, None)
    if meth == "trees":
        return trees(tr, te, w, scheme, fund, cap=cap)
    return linear(tr, te, w, scheme, fund)


def run_methods(tr, te, variant, at, fund, fallback, methods, schemes, cap=600_000):
    """Predictions for each method and grouping. Cross-stock methods also get a
    calibrated version ("+cal"): the range is widened or narrowed so that it
    would have held 80% of the last 3 training years, judged by a copy built
    without those years (split conformal, in units of each stock's swing)."""
    w_all = weights(tr, at, variant)
    preds = {}
    uni_m = tr["uni"].values if "uni" in tr else np.ones(len(tr), bool)
    uni = tr[uni_m]
    wu = None if w_all is None else w_all[uni_m]
    for scheme in schemes:
        for meth in methods:
            if meth == "linear" and scheme == "fine":
                continue
            t1 = time.time()
            if meth == "replay":
                if fund:   # stocks: the stock's own days, else its industry group's (as the site does)
                    preds[(meth, scheme)] = replay(tr, te, w_all, scheme, False, fallback)
                else:
                    preds[(meth, scheme)] = replay(tr, te, w_all, scheme, False, None)
                continue
            p = _fit(meth, uni, te, wu, scheme, fund, cap)
            preds[(meth, scheme)] = p
            # calibration on the last 3 training years
            fit_m = (uni["yearf"] < at - 3).values
            cal = uni[~fit_m]
            if fit_m.sum() > 1000 and len(cal) > 200:
                pc = _fit(meth, uni[fit_m], cal, None if wu is None else wu[fit_m], scheme, fund, cap)
                ok = np.isfinite(pc).all(axis=1)
                sc = cal["scale"].values[ok]
                e = np.maximum((pc[ok, 0] - cal["y"].values[ok]) / sc, (cal["y"].values[ok] - pc[ok, 2]) / sc)
                qhat = float(np.quantile(e, 0.8)) if len(e) else 0.0
                s_te = te["scale"].values
                pp = p.copy()
                pp[:, 0] -= qhat * s_te
                pp[:, 2] += qhat * s_te
                pp.sort(axis=1)
                preds[(meth + "+cal", scheme)] = pp
            log(f"  {meth}/{scheme}/{variant}: {time.time() - t1:.0f}s")
    return preds


def protocol_split(df, start, variants, fund, fallback, methods, schemes, end_year=None):
    res = {}
    te = df[(df["yearf"] >= start) & df["eval"]]
    if end_year:
        te = te[te["yearf"] < end_year]
    for v in variants:
        tr = df[train_mask(df, start, v)]
        preds = run_methods(tr, te, v, start, fund, fallback, methods, schemes)
        ref = preds.get(("replay", "cur"))
        for (m, s), p in preds.items():
            res[f"{m}|{s}|{v}"] = score(te, p, ref)
        # the site's replay as built from all days is the common reference
        if v == variants[0]:
            base = ref
        else:
            for (m, s), p in preds.items():
                res[f"{m}|{s}|{v}"]["skill_vs_replay_all"] = score(te, p, base).get("skill_vs_replay")
    return res


def protocol_yearly(df, years, variants, fund, fallback, methods, schemes, cap=250_000):
    res = {}
    store = defaultdict(list)
    for Y in years:
        te = df[(df["yearf"] >= Y) & (df["yearf"] < Y + 1) & df["eval"]]
        if len(te) == 0:
            continue
        log(f"year {Y}: {len(te)} judged moves")
        for v in variants:
            tr = df[train_mask(df, Y, v)]
            preds = run_methods(tr, te, v, Y, fund, fallback, methods, schemes, cap)
            for (m, s), p in preds.items():
                store[f"{m}|{s}|{v}"].append((Y, te, p))
    # the reference for skill: replay|cur|all
    ref_by_year = {Y: p for Y, _, p in store.get("replay|cur|all", [])}
    for key, items in store.items():
        tes = pd.concat([t for _, t, _ in items])
        ps = np.vstack([p for _, _, p in items])
        rf = np.vstack([ref_by_year[Y] for Y, _, _ in items]) if ref_by_year else None
        r = score(tes, ps, rf)
        per = {}
        for Y, t, p in items:
            s1 = score(t, p)
            per[str(Y)] = s1.get("covered")
        r["covered_by_year"] = per
        vals = [x for x in per.values() if x is not None]
        r["years_in_75_90"] = f"{sum(0.75 <= x <= 0.90 for x in vals)} of {len(vals)}"
        res[key] = r
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=HERE.parent.parent)
    ap.add_argument("--panel", choices=["groups", "stocks"], default="groups")
    ap.add_argument("--raw", type=Path, default=Path("raw/sharadar"))
    ap.add_argument("--out", type=Path, default=HERE / "results")
    ap.add_argument("--quick", action="store_true", help="fewer protocols, for a first look")
    a = ap.parse_args()
    root = a.repo
    mkt = market(root)
    end = str(mkt.index.max().date())
    events = evmod.load(root, HERE / "tariff_grades.csv")
    fund = a.panel == "stocks"
    if fund:
        units = stock_units(root, a.raw, mkt) + group_units(root, mkt)
        for u in units:
            if u["kind"] == "group":
                u["eval"] = False
    else:
        units = group_units(root, mkt)
    df = observations(units, events, mkt, end)
    fallback = None
    if fund:
        gi = {u["name"]: i for i, u in enumerate(units) if u["kind"] == "group"}
        fallback = {i: gi[u["mvp_group"]] for i, u in enumerate(units) if u["eval"] and u["mvp_group"] in gi}
        # cross-stock training universe: stocks worth $1 billion or more at the time
        df["uni"] = (df["kind"] == "stock") & (df["logmcap"] >= np.log(1e9))
        log(f"universe rows {int(df['uni'].sum()):,}; eval rows {int(df['eval'].sum()):,}")
    log(f"observations {len(df):,}; through {end}")
    methods = ["replay", "scaled", "linear", "trees"]
    schemes = ["cur", "fine"]
    out = {"panel": a.panel, "data_through": end, "observations": int(len(df)),
           "judged_units": int(df.loc[df["eval"], "unit"].nunique()), "events": len(events)}
    out["split2010"] = protocol_split(df, 2010, ["all", "recent7", "weighted"], fund, fallback, methods, schemes)
    write(a.out, a.panel, out)
    out["test2022"] = protocol_split(df, 2022, ["all", "recent7", "weighted"], fund, fallback, methods, schemes)
    write(a.out, a.panel, out)
    if not a.quick:
        years = list(range(2010, int(end[:4]) + 1))
        out["yearly"] = protocol_yearly(df, years, ["all", "recent7", "weighted"], fund, fallback,
                                        ["replay", "scaled", "trees"], ["cur"])
        write(a.out, a.panel, out)
    log("done")


def write(outdir: Path, panel: str, out: dict):
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"{panel}.json").write_text(json.dumps(out, indent=1, default=float))
    lines = [f"What if model research, panel {panel}, data through {out['data_through']}, "
             f"{out['observations']:,} moves, {out['judged_units']} judged"]
    for proto in ("split2010", "test2022", "yearly"):
        if proto not in out:
            continue
        lines.append(f"\n== {proto}")
        lines.append(f"{'method|grouping|history':32} {'n':>7} {'inside':>7} {'width':>7} {'skill':>7} {'w/rep':>6} {'lean':>6} {'leanok':>6}  by change / years")
        for k, r in out[proto].items():
            if not r.get("n"):
                continue
            extra = r.get("years_in_75_90") or " ".join(f"{c[:4]}={v:.0%}" for c, v in r["covered_by_change"].items())
            lines.append(f"{k:32} {r['n']:7d} {r['covered']:7.1%} {r['width_med'] * 100:6.2f}% "
                         f"{r.get('skill_vs_replay', 0):+7.3f} {r.get('width_vs_replay', 1):6.2f} "
                         f"{r['lean_skill']:+6.3f} {str(r.get('lean_holds')):>6}  {extra}")
    (outdir / f"{panel}.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
