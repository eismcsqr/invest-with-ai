"""Ready-made What if results (design approved Dec 30: "Go with both").

For each stock and each everyday change (interest rates up, inflation hot, new
tariffs, oil jump, war or attack) at "A lot", on the day of the news, this
works out exactly what the stock's What if page shows when you run that one
change: the same past moves, the same source rule (the stock's own days, else
its industry group's), the same ordinary days, the same seeded 10,000 replays
and the same headline words. It mirrors run(), stats() and the headline in
site/assets/what-if.js; tests/prominence_flow.py checks a card against the
page in a real browser.

These results feed three places: the card on each stock page, What if across
your list on My list, and Start from a what if on the home page. Only changes
whose ranges passed the check get a verdict; the lean ("leaned up/down") shows
only where the lean check passed too.
"""
from __future__ import annotations

import math

N = 10000
SEED = 20261230
STEP = "lot"
CHANGES = ["rates", "inflation", "tariffs", "oil", "war"]
BASE_DIR = {"rates": "up", "inflation": "hot", "tariffs": "new", "oil": "jump", "war": "shock"}
DAYS = {"rates": 1, "inflation": 1, "tariffs": 2, "oil": 2, "war": 2}
WIDER, CALMER, GAP = 1.15, 0.87, 0.002   # same thresholds as what-if.js

_M = 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    return (a * b) & _M


def mulberry32(seed: int):
    """Same numbers as rng() in what-if.js (mulberry32), in the same order."""
    s = seed & _M

    def r() -> float:
        nonlocal s
        s = (s + 0x6D2B79F5) & _M
        t = _imul(s ^ (s >> 15), 1 | s)
        t = ((t + _imul(t ^ (t >> 7), 61 | t)) & _M) ^ t
        return ((t ^ (t >> 14)) & _M) / 4294967296
    return r


_DRAWS: dict[int, list[float]] = {}


def draws(k: int) -> list[float]:
    """The run's random numbers for one change with k ordinary days per run:
    per replay, one for the change, then k for ordinary days."""
    if k not in _DRAWS:
        r = mulberry32(SEED)
        _DRAWS[k] = [r() for _ in range(N * (1 + k))]
    return _DRAWS[k]


def q(s: list[float], p: float) -> float:
    i = math.floor(p * (len(s) - 1) + 0.5)          # Math.round
    return s[max(0, min(len(s) - 1, i))]


def stats(xs: list[float]) -> dict:
    s = sorted(xs)
    fell = sum(1 for x in s if x < 0)
    return {"mid": q(s, 0.5), "lo": q(s, 0.1), "hi": q(s, 0.9), "bad": q(s, 0.05), "fell": fell / len(s)}


def run_one(moves: list[float], ordinary: list[float], k: int) -> tuple[dict, dict]:
    """run() in what-if.js for one change on the day of the news."""
    d = draws(k)
    nm, no = len(moves), len(ordinary)
    scen, ords = [0.0] * N, [0.0] * N
    w = 1 + k
    for i in range(N):
        b = i * w
        tot = 1.0
        tot *= 1 + moves[math.floor(d[b] * nm)]
        scen[i] = tot - 1
        o = 1.0
        for j in range(1, w):
            o *= 1 + ordinary[math.floor(d[b + j] * no)]
        ords[i] = o - 1
    return stats(scen), stats(ords)


def one(data: dict, c: str) -> dict | None:
    """The ready-made result for change c, as picks() and run() would do it."""
    ch = (data.get("changes") or {}).get(c, {}).get(BASE_DIR[c])
    if not ch or not ch["steps"].get(STEP):
        return None
    info, check = ch["steps"][STEP], ch["check"]
    own = bool(data.get("own")) and info["src"] == "own"
    if not own and info.get("g"):
        info, check = info["g"], ch.get("gcheck") or check
    ordinary = data["ordinary"] if own else (data.get("gordinary") or data["ordinary"])
    you, ord_ = run_one(info["m"], ordinary, DAYS[c])
    ratio = (you["hi"] - you["lo"]) / max(1e-9, ord_["hi"] - ord_["lo"])
    swing = "wider" if ratio > WIDER else "calmer" if ratio < CALMER else "about"
    gap = you["mid"] - ord_["mid"]
    lean_ok = bool(check.get("lean"))
    lean = ("down" if gap < 0 else "up") if lean_ok and abs(gap) > GAP else "none"
    return {"key": c, "you": you, "ord": ord_, "ratio": ratio, "swing": swing, "lean": lean,
            "range": bool(check.get("range")), "lean_ok": lean_ok, "n": info["n"],
            "src": "own" if own else "group", "days": DAYS[c]}


def ready(data: dict) -> dict[str, dict]:
    """Every everyday change that has past days at A lot, for one stock."""
    out = {}
    for c in CHANGES:
        r = one(data, c)
        if r:
            out[c] = r
    return out


def strength(r: dict) -> float:
    """How far the swings were from usual, either way (for picking and ordering)."""
    return abs(math.log(max(r["ratio"], 1e-9)))


def pick(results: dict[str, dict]) -> dict | None:
    """The card's change: the checked one that swung most differently from usual."""
    ok = [r for r in results.values() if r["range"]]
    return max(ok, key=lambda r: (strength(r), -CHANGES.index(r["key"]))) if ok else None


def compact(r: dict) -> list:
    """For assets/stocks.json (My list): middle, 8 in 10 range, ordinary
    middle and range (fractions, 6 places), the swing ratio, and a code:
    swing (w wider, c calmer, a about), lean (u, d, n), range checked (1/0)."""
    y, o = r["you"], r["ord"]
    code = {"wider": "w", "calmer": "c", "about": "a"}[r["swing"]] + r["lean"][0] + ("1" if r["range"] else "0")
    return [round(y["mid"], 6), round(y["lo"], 6), round(y["hi"], 6),
            round(o["mid"], 6), round(o["lo"], 6), round(o["hi"], 6), round(r["ratio"], 4), code]
