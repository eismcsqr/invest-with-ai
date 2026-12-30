"""Moonshots against their filings (stock page rethink, approved Dec 30, 2026).

For every bet in config/moonshots.json: open its filing on sec.gov, check
the form and filing date match the file, and find the quote word for word in
one of the filing's documents (the main document, or an exhibit such as an
earnings release). Runs in the site workflow, which can reach sec.gov.

    python tests/moonshots_check.py

Prints one ::error:: line per problem and exits 1 if there is any.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import stock_sections as ss   # noqa: E402

PROBLEMS: list[str] = []


def want(ok: bool, msg: str) -> None:
    if not ok:
        PROBLEMS.append(msg)
        print(f"::error::{msg}")


def flat(s: str) -> str:
    return re.sub(r"[^a-z0-9$%]+", " ", ss.norm(s).lower()).strip()


def main() -> int:
    data = json.loads((ROOT / "config" / "moonshots.json").read_text(encoding="utf-8"))
    n = 0
    for t, bets in data["companies"].items():
        if isinstance(bets, str):
            continue
        for b in bets:
            n += 1
            src = b["source"]
            acc = src["accession"]
            base = f"https://www.sec.gov/Archives/edgar/data/{int(src['cik'])}/{acc.replace('-', '')}/"
            idx = ss.fetch_json(base + "index.json")
            p = f"moonshots {t} {b['title']!r}"
            if not idx:
                want(False, f"{p}: filing {acc} not found on sec.gov")
                continue
            docs = [i["name"] for i in idx.get("directory", {}).get("item", [])
                    if i["name"].lower().endswith((".htm", ".html", ".txt")) and "index" not in i["name"].lower()]
            hdr = ss.fetch(base + f"{acc}-index.htm") or b""
            head = hdr.decode("utf-8", "replace")
            want(f">{src['form']}<" in head or f"Form {src['form']}" in head,
                 f"{p}: filing {acc} is not a {src['form']}")
            want(src["filed"] in head, f"{p}: filing {acc} was not filed on {src['filed']}")
            q = flat(b["quote"])
            found = ""
            for d in sorted(docs, key=lambda x: (not x.lower().startswith(t.lower()[:3]), len(x)))[:12]:
                body = ss.fetch(base + d)
                if body and q in flat(ss.page_text(body)):
                    found = d
                    break
            want(bool(found), f"{p}: quote not found word for word in filing {acc}")
            if found:
                print(f"ok {t} {b['title']}: quote in {found} ({src['form']} filed {src['filed']})")
    print(f"Moonshots: {n} bets checked against sec.gov, {len(PROBLEMS)} problem(s)")
    return 1 if PROBLEMS else 0


if __name__ == "__main__":
    sys.exit(main())
