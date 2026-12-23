"""Offline check of the filings data for the letter-grade test
(scripts/filings_signals.py) on made-up filings: no network, no secrets, no
real company data.

Checks that the Business, Risk factors and management's discussion sections
are found past a table of contents, that a 10-K's similarity to last year is
1 for the same text and lower for a rewrite, that each Strategy rubric family
counts its own words (and supply-chain "disruption" doesn't count as a
disruptive rival), and that the insider reader keeps only open-market buys and
sales by insiders of the listed companies, with dates read from SEC's format.

    python tests/filings_signals_sample.py
"""
from __future__ import annotations

import datetime as dt
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import filings_signals as fs      # noqa: E402

BUSINESS = ("Item 1. Business\nWe sell a platform with strong network effects and a growing "
            "developer ecosystem. Customers sign multi-year contracts and our renewal rates are "
            "high because the software is mission-critical. We hold over 300 patents and "
            "proprietary technology. We benefit from economies of scale as the largest provider. "
            "We had 40 million monthly active users. Supply chain disruption raised costs. "
            "Open-source alternatives and lower-cost competitors may take share. "
            "We announced price increases across our plans.\n")
RISK = "Item 1A. Risk Factors\nOur customers may leave. Competition is intense in our markets.\n"
MDNA = ("Item 7. Management's Discussion and Analysis\nRecurring revenue grew. Pricing power held "
        "as our brand recognition grew.\nItem 7A. Quantitative disclosures\nItem 8. Statements\n")
TOC = "Item 1. Business 3\nItem 1A. Risk Factors 9\nItem 7. Management 20\n"


def html_of(text: str) -> bytes:
    body = "".join(f"<p>{ln}</p>" for ln in text.split("\n"))
    return f"<html><body><ix:header>hidden 999</ix:header>{body}</body></html>".encode()


def check_tenk() -> None:
    doc = html_of(TOC + BUSINESS + RISK + "Item 2. Properties\nOffices.\n" + MDNA)
    text = fs.fast_text(doc)
    assert "hidden 999" not in text
    sec = fs.sections(text)
    assert "network effects" in sec["business"] and "Risk Factors" not in sec["business"][20:]
    assert "Competition is intense" in sec["risk"] and "Properties" not in sec["risk"]
    assert "Pricing power" in sec["mdna"] and "Quantitative" not in sec["mdna"]
    c = fs.rubric_counts(sec["business"] + "\n" + sec["mdna"])
    assert c["network"] == 2, c            # network effects, developer ecosystem
    assert c["switching"] == 4, c          # multi-year contracts, renewal rates, mission-critical, recurring revenue
    assert c["scale"] == 2, c              # economies of scale, largest provider
    assert c["cornered"] >= 3, c           # patents, proprietary technology, brand
    assert c["aggregator"] == 1, c         # monthly active users
    assert c["disruption"] == 2, c         # open-source alternatives, lower-cost competitors (not supply chain)
    assert c["pricing"] == 2, c            # price increases, pricing power
    r1, wc1 = fs.tenk_row(doc, None)
    assert r1["sim"] == "" and r1["words"] > 50
    r2, _ = fs.tenk_row(doc, wc1)
    assert abs(float(r2["sim"]) - 1.0) < 1e-9, r2["sim"]
    other = html_of(TOC + "Item 1. Business\nWe now make garden furniture and outdoor lighting "
                    "for retail stores in rural towns.\n" + RISK + MDNA)
    r3, _ = fs.tenk_row(other, wc1)
    assert float(r3["sim"]) < 0.6, r3["sim"]
    print("10-K ok")


def tsv(rows: list[list[str]]) -> str:
    return "\n".join("\t".join(r) for r in rows) + "\n"


def check_insiders() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("SUBMISSION.tsv", tsv([
            ["ACCESSION_NUMBER", "FILING_DATE", "ISSUERCIK", "DOCUMENT_TYPE"],
            ["A1", "05-MAR-2015", "123", "4"],
            ["A2", "06-MAR-2015", "123", "3"],
            ["A3", "07-MAR-2015", "999", "4"]]))
        z.writestr("REPORTINGOWNER.tsv", tsv([
            ["ACCESSION_NUMBER", "RPTOWNERCIK"], ["A1", "555"], ["A2", "556"], ["A3", "557"]]))
        z.writestr("NONDERIV_TRANS.tsv", tsv([
            ["ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES"],
            ["A1", "02-MAR-2015", "P", "100"],
            ["A1", "02-MAR-2015", "M", "100"],
            ["A1", "03-MAR-2015", "S", "50"],
            ["A2", "02-MAR-2015", "P", "10"],
            ["A3", "02-MAR-2015", "P", "10"]]))
    rows = fs.insider_rows(buf.getvalue(), {"0000000123"})
    assert rows == [["0000000123", "555", "2015-03-02", "2015-03-05", "P"],
                    ["0000000123", "555", "2015-03-03", "2015-03-05", "S"]], rows
    assert fs.sec_date("15-MAR-2024") == "2024-03-15" and fs.sec_date("bad") == ""
    qs = fs.quarters(dt.date(2006, 8, 1))
    assert qs == ["2006q1", "2006q2", "2006q3"], qs
    print("insiders ok")


def main() -> int:
    check_tenk()
    check_insiders()
    print("filings signals sample: all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
