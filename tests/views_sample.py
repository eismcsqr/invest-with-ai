"""Offline check of the Views lane (scripts/views_signals.py and
scripts/score_views.py) on made-up data: no network, no secrets, no real
company data.

Checks reading revenue guidance (ranges, single figures, plus or minus,
billions and millions; reported results and yearly guidance left out), the
chief executive named in a quote, tone counts, quarterly revenue as first
reported (fourth quarter from the year), matching each claim to the quarter
in progress with no look-ahead, dropping misreads, voices' records and the
shortlist, that signals on a date use only what was public by then, that a
planted signal shows up in the rank check on development quarters only, and
that the written files hold no ticker.

    python tests/views_sample.py OUT_DIR
"""
from __future__ import annotations

import datetime as dt
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import score_12m as s12          # noqa: E402
import score_views as sv         # noqa: E402
import views_signals as vs       # noqa: E402


def check_reading() -> None:
    g = vs.guidance
    assert g("For the fourth quarter of fiscal 2024, the company expects revenue to be in the "
             "range of $1.10 billion to $1.15 billion.") == (1.10e9, 1.15e9)
    lo, hi = g("Outlook for the third quarter: Revenue is expected to be $32.5 billion, plus or "
               "minus 2%.")
    assert abs(lo - 31.85e9) < 1 and abs(hi - 33.15e9) < 1
    assert g("For the second quarter, we expect revenue of approximately $450 million.") == (450e6, 450e6)
    assert g("Q3 revenue is expected to be in the range of $78 million - $80 million") == (78e6, 80e6)
    assert g("Revenue for the third quarter was $1.2 billion, compared to $1.0 billion.") is None
    assert g("For fiscal year 2025, we expect revenue of $10.0 billion to $10.2 billion.") is None
    assert g("We expect revenue growth of 10% for the quarter.") is None
    assert g("For the quarter we expect revenue between $120 and $125.") is None   # under $1M
    assert vs.ceo_name("“A record quarter,” said Jensen Huang, founder and CEO of NVIDIA.") == "Jensen Huang"
    assert vs.ceo_name("Lisa Su, AMD chair and CEO, said, “We delivered.”") == "Lisa Su"
    assert vs.ceo_name("“Great,” said Amy Hood, chief financial officer.") == ""
    assert vs.ceo_name("“A strong year,” said AMD Chair and CEO Dr. Lisa Su.") == "Lisa Su"
    assert vs.ceo_name("“Strong,” said Teradyne CEO and President Mark Jagiela.") == "Mark Jagiela"
    assert vs.ceo_name("“Strong,” said Mark Jagiela, CEO and President.") == "Mark Jagiela"
    assert vs.ceo_name("CFO commentary: Colette Kress, executive vice president and chief financial "
                       "officer, reviews results with the CEO, said the company.") == ""
    assert vs.ceo_name("Colette Kress, executive vice president and chief financial officer, spoke. "
                       "“A record quarter,” said Jensen Huang, founder and CEO of NVIDIA.") == "Jensen Huang"
    head = "NVIDIA's outlook for the third quarter of fiscal 2025 is as follows:"
    lo, hi = g("Revenue is expected to be $32.5 billion, plus or minus 2%.", head)
    assert abs(lo - 31.85e9) < 1
    assert g("Revenue is expected to be $32.5 billion, plus or minus 2%.",
             "Fiscal 2025 annual outlook as follows:") is None
    t = vs.tone("We are confident. Demand is unprecedented and incredible, despite macroeconomic headwinds.")
    assert (t["confident"], t["promo"], t["cautious"]) == (1, 2, 2), t
    facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [
        {"start": "2020-01-01", "end": "2020-03-31", "val": 100, "filed": "2020-05-01"},
        {"start": "2020-01-01", "end": "2020-03-31", "val": 101, "filed": "2021-05-01"},  # restated
        {"start": "2020-04-01", "end": "2020-06-30", "val": 110, "filed": "2020-08-01"},
        {"start": "2020-07-01", "end": "2020-09-30", "val": 120, "filed": "2020-11-01"},
        {"start": "2020-01-01", "end": "2020-12-31", "val": 460, "filed": "2021-02-20"},
    ]}}}}}
    q = vs.quarterly_revenue(facts)
    assert q == [("2020-03-31", 100.0, "2020-05-01"), ("2020-06-30", 110.0, "2020-08-01"),
                 ("2020-09-30", 120.0, "2020-11-01"), ("2020-12-31", 130.0, "2021-02-20")], q
    print("guidance, chief executives, tone and reported revenue: ok")


def check_claims() -> None:
    actuals = [{"cik": "1", "end": "2020-03-31", "value": "100", "filed": "2020-05-01"},
               {"cik": "1", "end": "2020-06-30", "value": "112", "filed": "2020-08-01"},
               {"cik": "1", "end": "2020-09-30", "value": "90", "filed": "2020-11-01"}]
    claims = [{"cik": "1", "accession": "a1", "filed": "2020-05-01", "low": "105", "high": "110"},
              {"cik": "1", "accession": "a2", "filed": "2020-08-01", "low": "95", "high": "100"},
              {"cik": "1", "accession": "a3", "filed": "2020-08-02", "low": "900", "high": "950"},
              {"cik": "1", "accession": "a4", "filed": "2020-11-01", "low": "90", "high": "95"}]
    sc = sv.score_claims(claims, actuals)
    by = {c["accession"]: c for c in sc}
    assert by["a1"]["status"] == "beat" and by["a1"]["end"] == "2020-06-30"
    assert by["a2"]["status"] == "missed" and by["a2"]["known"] == "2020-11-01"
    assert "a3" not in by, "misread kept"          # 9x the last quarter
    assert "a4" not in by, "no reported quarter yet"
    tones = [{"cik": "1", "accession": "a1", "filed": "2020-05-01", "ceo": "Pat Doe",
              "words": "400", "confident": "4", "cautious": "0", "promo": "2"},
             {"cik": "1", "accession": "a2", "filed": "2020-08-01", "ceo": "Pat Doe",
              "words": "400", "confident": "0", "cautious": "4", "promo": "0"}]
    s_idx, t_idx = sv.index_by_cik(sc, tones)
    # On 2020-10-01 the miss of a2 isn't public yet (reported 2020-11-01).
    s = sv.signals("1", "2020-10-01", s_idx, t_idx)
    assert "credibility" not in s and abs(s["surprise"] - (112 / 107.5 - 1)) < 1e-9, s
    assert s["tone_shift"] == -20.0 and s["promo"] == 0.0, s
    s2 = sv.signals("1", "2020-12-01", s_idx, t_idx)
    assert s2["surprise"] < 0, s2
    mvp = [{"ticker": "AAA", "name": "A Co", "cik": "0000000001", "group": "Software"},
           {"ticker": "BBB", "name": "B Co", "cik": "0000000002", "group": "Chips"}]
    recs = sv.mvp_records(sc, tones + [{"cik": "1", "accession": "a9", "filed": "2022-06-01",
                                         "ceo": "", "words": "400", "confident": "0",
                                         "cautious": "0", "promo": "0"}], mvp)
    assert recs[0]["chief_executive"] == "", "an old name shown though recent releases quote none"
    recs = sv.mvp_records(sc, tones, mvp)
    a, b = recs
    assert a["chief_executive"] == "Pat Doe" and a["forecasts"] == 2 and a["met_or_beaten"] == 0.5
    assert a["status"] == "too few forecasts to show" and a["ceo_forecasts"] == 2
    assert b["status"] == "no revenue guidance in releases" and b["forecasts"] == 0
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        sv.write_mvp(Path(d), recs)
        rows = sv.rows(Path(d) / sv.MVP_TABLE)
        assert rows[0]["met_or_beaten"] == "0.500" and rows[1]["met_or_beaten"] == ""
    print("claims matched to the quarter in progress, no look-ahead, MVP records: ok")


def check_voices_and_report(out: Path) -> None:
    rng = random.Random(4)
    scored, tones = [], []
    names = {}
    for k in range(30):
        cik, ceo = str(k), f"Leader No{k}"
        names[cik] = f"Company {k}"
        good = 0.9 if k < 5 else 0.5
        for j in range(16):
            y = 2015 + j // 2
            acc = f"{k}-{j}"
            f = f"{y}-0{2 + 3 * (j % 2)}-01"
            st = "met" if rng.random() < good else "missed"
            scored.append({"cik": cik, "accession": acc, "filed": f, "end": f, "known": f,
                           "status": st, "err": 0.02 if st == "met" else -0.05})
            tones.append({"cik": cik, "accession": acc, "filed": f, "ceo": ceo, "words": "500",
                          "confident": "3", "cautious": "1", "promo": str(k % 4)})
    v = sv.voices(scored, tones, names)
    sl = sv.shortlist(v)
    assert len(sl) == 30 and sum(int(k.split()[-1][2:]) < 5 for k, _ in sl[:6]) >= 4, sl[:6]
    import edgar_compare as ec
    # Planted rank check: credibility lines up with the outcome, development quarters only.
    tickers = [f"T{i}" for i in range(150)]
    cik_of = {t: str(i) for i, t in enumerate(tickers)}
    s_list, t_list = [], []
    for i in range(150):
        for j in range(30):
            d = (dt.date(2011, 1, 1) + dt.timedelta(days=91 * j)).isoformat()
            st = "met" if i % 3 else "missed"
            s_list.append({"cik": str(i), "accession": f"{i}-{j}", "filed": d, "end": d,
                           "known": d, "status": st, "err": 0.0})
    s_idx, t_idx = sv.index_by_cik(s_list, t_list)
    panel = []
    for j in range(56):
        d = dt.date(2012, 3, 31) + dt.timedelta(days=91 * j)
        feats = {t: {"g8": "Software"} for t in tickers}
        outs = {t: ((0.1 if int(t[1:]) % 3 else -0.1) + rng.gauss(0, 0.1), 0) for t in tickers}
        panel.append({"date": d, "features": feats, "outcomes": outs,
                      "members": frozenset(tickers[:60])})
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    uni = lambda q, u, mvp: q["members"] if u == "pit" else q["features"].keys()
    rc = sv.rank_check(panel, dev, cik_of, s_idx, t_idx, set(), ec.spearman, uni)
    m = s12.summ(rc["res"]["tech8"]["credibility"])
    assert len(rc["count"]["pit"]["credibility"]) == len(dev)
    assert m["mean"] > 0.3 and len(rc["res"]["tech8"]["credibility"]) == len(dev), m
    sv.report(out, scored, 500, v, rc, s12.summ, ec.spearman, 480, 400)
    for f in (sv.REPORT, sv.TABLE):
        text = (out / f).read_text()
        assert "Leader No0" in text
        for t in tickers:
            assert f"{t} " not in text and f"{t}," not in text and f"{t}|" not in text, (f, t)
    print("voices, shortlist, rank check on development quarters, report without tickers: ok")


def check_data_loop(out: Path) -> None:
    """The reader's main loop on three made-up companies: tables written,
    companies marked done, complete flag set; a rerun reads nothing."""
    import types
    keep = {n: getattr(vs, n) for n in ["OUT", "CLAIMS", "TONE_CSV", "ACTUALS", "NAMES",
                                        "DONE", "COMPLETE", "TEXTS", "REFRESH_FILE",
                                        "REFRESHED", "one_company"]}
    old_np = sys.modules.get("new_products")
    try:
        vs.OUT = out / "views"
        for n in ["CLAIMS", "TONE_CSV", "ACTUALS", "NAMES", "DONE", "COMPLETE", "TEXTS",
                  "REFRESHED"]:
            setattr(vs, n, vs.OUT / keep[n].name)
        fake = types.ModuleType("new_products")
        fake.tech_ciks = lambda: ["1", "2", "3"]
        sys.modules["new_products"] = fake
        calls = []
        def one(c):
            calls.append(c)
            return ([[c, "a", "2020-01-01", "1000000", "2000000"]],
                    [[c, "a", "2020-01-01", "Pat Doe", 300, 1, 0, 0]],
                    [[c, "2020-03-31", "5", "2020-05-01"]], f"Company {c}")
        vs.one_company = one
        vs.REFRESH_FILE = out / "refresh_views.txt"
        vs.main()
        assert vs.COMPLETE.exists() and len(sv.rows(vs.CLAIMS)) == 3
        assert len(sv.rows(vs.TONE_CSV)) == 3 and len(sv.rows(vs.NAMES)) == 3
        vs.main()
        assert len(calls) == 3, calls
        # Saved texts rebuild the tables with no download (VIEWS_REREAD=1).
        vs.TEXTS = vs.OUT / "text"
        vs.save_texts("9", [("acc9", "2021-02-01", "For the first quarter, we expect revenue "
                             "between $10 million and $12 million. “Good,” said Pat Doe, CEO.")])
        import os
        os.environ["VIEWS_REREAD"] = "1"
        vs.main()
        os.environ.pop("VIEWS_REREAD")
        cl = sv.rows(vs.CLAIMS)
        assert len(cl) == 1 and cl[0]["low"] == "10000000", cl
        assert sv.rows(vs.TONE_CSV)[0]["ceo"] == "Pat Doe"
        # A new date in the refresh file reads every company again, once.
        vs.REFRESH_FILE.write_text("2027-02-20\n")
        vs.main()
        assert len(calls) == 6 and vs.REFRESHED.read_text().strip() == "2027-02-20", calls
        assert len(sv.rows(vs.CLAIMS)) == 3
        vs.main()
        assert len(calls) == 6, "refreshed twice"
    finally:
        for n, v in keep.items():
            setattr(vs, n, v)
        if old_np is not None:
            sys.modules["new_products"] = old_np
        else:
            sys.modules.pop("new_products", None)
    print("reader loop: tables, done list, complete flag, no rereads: ok")


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/views_sample")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    check_reading()
    check_claims()
    check_data_loop(out)
    check_voices_and_report(out)
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
