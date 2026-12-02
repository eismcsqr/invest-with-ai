"""Stock mapping: link every scored company to its macro and industry
readings through its industry group (tracker, Basic launch tab).

A company carries two group labels in the company run
(raw/company_results/company_scores_<date>.csv):
  detailed_group  Sharadar's French industry field (his 48 groups, by name)
  broad_group     French's 12 groups, from the company's SIC code

Macro (per factor, from the measured tests, relative to the market):
  Exposure = the group's measured reaction, turned into -3..+3:
    0 when the test's 95% range crosses zero ("no clear reaction");
    otherwise sign x round(3 x |slope| / largest clear 12-group slope),
    at least 1 and at most 3. Confidence is the test's.
  Inflation, spending and dollar: French's 12 groups (only level tested).
  Rates: French's 49 groups where the company's detailed group has a clear
    result (more specific); otherwise the 12-group result, with confidence
    capped at Medium, and Low when the 49-group slope points the other way.
  Inflation confidence is capped at Medium: its surprise is a free
    stand-in for consensus forecasts (score review).
  Effect now = exposure x the Macro now reading (results/macro_now/).
  Range: the reading's range, and a smaller exposure when confidence is
  below High (Medium: one less; Low: down to zero), as in the industry run.

Industry: the company's broad group's row in results/industry_run/scores.csv
  (scored factors with score, range and confidence; unscored factors
  listed with the reason).

Everything written here is group-level, so it can sit in the public repo:
  results/stock_mapping/macro_exposure.csv  exposure per group and factor
  results/stock_mapping/group_links.csv     each of the 48 groups (at its
                                             usual broad group) with its
                                             macro effects and industry scores
The per-company join runs on the runner in scripts/stock_view.py.

Standard library only. Run: python scripts/stock_mapping.py
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
RESULTS = ROOT / "results"
OUT = RESULTS / "stock_mapping"

FACTORS = ["rates", "inflation", "spending", "dollar"]
FACTOR_NAMES = {"rates": "Interest rates", "inflation": "Inflation",
                "spending": "Consumer spending", "dollar": "US dollar"}
TESTS = {
    "rates": RESULTS / "rates_test" / "sensitivity.csv",
    "inflation": RESULTS / "macro_factor_tests" / "inflation_sensitivity.csv",
    "spending": RESULTS / "macro_factor_tests" / "spending_sensitivity.csv",
    "dollar": RESULTS / "macro_factor_tests" / "dollar_sensitivity.csv",
}
RATES49 = RESULTS / "rates_test_49" / "sensitivity.csv"
TEST_UNITS = {"rates": "per +10 bp on Fed days", "inflation": "per +0.1 pt core CPI surprise",
              "spending": "per +10 bp on retail sales days", "dollar": "per +1% dollar move"}
BROAD_NAMES = {
    "NoDur": "Consumer staples", "Durbl": "Consumer durables", "Manuf": "Manufacturing",
    "Enrgy": "Energy", "Chems": "Chemicals", "BusEq": "Business equipment and tech",
    "Telcm": "Telecom", "Utils": "Utilities", "Shops": "Retail and wholesale",
    "Hlth": "Healthcare", "Money": "Finance", "Other": "Other",
}
CONF = ["Low", "Medium", "High"]


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def lower(conf: str, cap: str) -> str:
    return CONF[min(CONF.index(conf), CONF.index(cap))]


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


# ---------------------------------------------------------------- exposures --

def test_rows(path: Path) -> dict[str, dict]:
    out = {}
    for r in read_csv(path):
        out[r["sector"]] = {
            "slope": float(r["xs_slope"]), "lo": float(r["xs_lo"]), "hi": float(r["xs_hi"]),
            "confidence": r["confidence"], "name": r["name"],
        }
    return out


def clear(t: dict) -> bool:
    return t["lo"] > 0 or t["hi"] < 0


def to_exposure(t: dict, scale: float) -> int:
    if not clear(t) or scale <= 0:
        return 0
    mag = min(3, max(1, half_up(3 * abs(t["slope"]) / scale)))
    return mag if t["slope"] > 0 else -mag


class MacroExposures:
    """Measured exposure per broad group and factor, plus 49-group rates."""

    def __init__(self) -> None:
        self.tests = {f: test_rows(p) for f, p in TESTS.items()}
        self.rates49 = test_rows(RATES49)
        self.scale = {}
        for f, rows in self.tests.items():
            clear_slopes = [abs(t["slope"]) for t in rows.values() if clear(t)]
            self.scale[f] = max(clear_slopes) if clear_slopes else 0.0

    def broad(self, f: str, g: str) -> dict:
        t = self.tests[f].get(g)
        if t is None:
            return {"exposure": 0, "confidence": "Low", "source": "no test for this group",
                    "slope": None, "lo": None, "hi": None}
        conf = t["confidence"]
        if f == "inflation":
            conf = lower(conf, "Medium")
        return {"exposure": to_exposure(t, self.scale[f]), "confidence": conf,
                "source": f"French 12: {t['name']}", "slope": t["slope"],
                "lo": t["lo"], "hi": t["hi"]}

    def for_group(self, f: str, broad: str, ff49: str | None) -> dict:
        b = self.broad(f, broad)
        if f != "rates" or not ff49 or ff49 not in self.rates49:
            return b
        t = self.rates49[ff49]
        if clear(t):
            return {"exposure": to_exposure(t, self.scale["rates"]), "confidence": t["confidence"],
                    "source": f"French 49: {t['name']}", "slope": t["slope"],
                    "lo": t["lo"], "hi": t["hi"]}
        out = dict(b)
        out["confidence"] = lower(b["confidence"], "Medium")
        if b["exposure"] and (t["slope"] > 0) != (b["exposure"] > 0):
            out["confidence"] = "Low"
        out["source"] = b["source"] + f" (French 49 {t['name']} unclear: {t['slope']:+.2f})"
        return out


# ------------------------------------------------------------------ readings --

def macro_now() -> dict[str, dict]:
    path = RESULTS / "macro_now" / "readings.csv"
    out = {}
    for r in read_csv(path):
        out[r["factor"]] = {
            "reading": int(r["reading"]), "low": int(r["reading_low"]),
            "high": int(r["reading_high"]), "confidence": r["confidence"],
            "move": r["move"], "month": r["latest_month"],
        }
    return out


def industry_scores() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in read_csv(RESULTS / "industry_run" / "scores.csv"):
        out.setdefault(r["group"], []).append(r)
    return out


def groups48() -> dict[str, dict]:
    return {r["sharadar_name"]: r for r in read_csv(CONFIG / "french48_groups.csv")}


def exposure_options(exposure: int, conf: str) -> set[int]:
    if exposure == 0:
        return {0}
    sign = 1 if exposure > 0 else -1
    if conf == "High":
        return {exposure}
    if conf == "Medium":
        return {exposure, exposure - sign} if abs(exposure) > 1 else {exposure, 0}
    return {exposure, 0}


# ---------------------------------------------------------------------- link --

class Mapper:
    """Links a company's group labels to its macro and industry readings."""

    def __init__(self) -> None:
        self.exp = MacroExposures()
        self.now = macro_now()
        self.industry = industry_scores()
        self.g48 = groups48()

    def link(self, detailed: str, broad: str) -> dict:
        g = self.g48.get(detailed or "")
        ff49 = g["ff49"] if g else None
        if broad not in BROAD_NAMES:
            broad = "Other"
        macro = []
        for f in FACTORS:
            e = self.exp.for_group(f, broad, ff49)
            n = self.now[f]
            effects = [r * x for r in range(n["low"], n["high"] + 1)
                       for x in exposure_options(e["exposure"], e["confidence"])]
            macro.append({
                "factor": f, "name": FACTOR_NAMES[f], "exposure": e["exposure"],
                "exposure_confidence": e["confidence"], "source": e["source"],
                "slope": e["slope"], "unit": TEST_UNITS[f],
                "reading": n["reading"], "move": n["move"], "reading_confidence": n["confidence"],
                "effect": e["exposure"] * n["reading"], "effect_low": min(effects),
                "effect_high": max(effects),
                "confidence": lower(e["confidence"], n["confidence"]),
            })
        industry = []
        for r in self.industry.get(broad, []):
            scored = r["status"] == "scored"
            industry.append({
                "factor": r["factor"], "exposure": int(r["exposure"]), "scored": scored,
                "reading": int(float(r["reading"])) if scored else None,
                "score": int(float(r["score"])) if scored else None,
                "score_low": int(float(r["score_low"])) if scored else None,
                "score_high": int(float(r["score_high"])) if scored else None,
                "confidence": r["confidence"] if scored else "",
                "why_not": "" if scored else r["note"],
                "period": r["latest_period"], "evidence": r["evidence"],
            })
        return {
            "detailed_group": detailed or "", "detailed_name": g["name"] if g else "",
            "ff49": ff49 or "", "ff49_fit": g["ff49_fit"] if g else "",
            "broad_group": broad, "broad_name": BROAD_NAMES[broad],
            "macro": macro, "industry": industry,
        }


# ---------------------------------------------------------------------- main --

def main() -> None:
    m = Mapper()
    exp_rows = []
    for f in FACTORS:
        for g in BROAD_NAMES:
            e = m.exp.broad(f, g)
            exp_rows.append({"level": "French 12", "group": g, "name": BROAD_NAMES[g],
                             "factor": f, "exposure": e["exposure"], "confidence": e["confidence"],
                             "slope": e["slope"], "lo": e["lo"], "hi": e["hi"],
                             "unit": TEST_UNITS[f]})
    for code, t in m.exp.rates49.items():
        exp_rows.append({"level": "French 49", "group": code, "name": t["name"],
                         "factor": "rates", "exposure": to_exposure(t, m.exp.scale["rates"]),
                         "confidence": t["confidence"], "slope": t["slope"], "lo": t["lo"],
                         "hi": t["hi"], "unit": TEST_UNITS["rates"]})
    write_csv(OUT / "macro_exposure.csv", exp_rows)

    links = []
    pairs = [(name, g["usual_broad"]) for name, g in m.g48.items()]
    pairs += [("", b) for b in BROAD_NAMES]          # companies with no detailed group
    for detailed, broad in pairs:
        L = m.link(detailed, broad)
        row = {"detailed_group": detailed or "(none)", "name": L["detailed_name"] or "(none)",
               "ff49": L["ff49"], "broad_group": broad, "broad_name": L["broad_name"]}
        for x in L["macro"]:
            row[f"{x['factor']}_exposure"] = x["exposure"]
            row[f"{x['factor']}_effect"] = x["effect"]
            row[f"{x['factor']}_range"] = f"{x['effect_low']} to {x['effect_high']}"
            row[f"{x['factor']}_confidence"] = x["confidence"]
        scored = [i for i in L["industry"] if i["scored"]]
        row["industry_scored"] = f"{len(scored)} of {len(L['industry'])}"
        row["industry_scores"] = "; ".join(f"{i['factor']} {i['score']:+d}" for i in scored)
        row["rates_source"] = L["macro"][0]["source"]
        links.append(row)
    write_csv(OUT / "group_links.csv", links)
    print(f"wrote {len(exp_rows)} exposure rows and {len(links)} group links")


if __name__ == "__main__":
    main()
