"""Offline check of the New products counts (scripts/new_products.py) on a
made-up filing: no network, no secrets, no real company data.

Checks that the press release is taken from exhibit 99.1 (not the 8-K cover
or a later exhibit), that cautionary and results-boilerplate sentences are
left out, and that only sentences with the stock page's New products words
count as new.

    python tests/new_products_sample.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import new_products as npd       # noqa: E402

RELEASE = """<html><body>
<p>Example Corp today reported financial results for its third quarter of fiscal year twenty.</p>
<p>During the quarter we launched the Atlas platform for data center customers around the world.</p>
<p>We introduced two next-generation sensors that our automotive customers began testing this month.</p>
<p>Our enterprise software business continued to grow with strong demand from large customers.</p>
<p>The company will host a conference call and webcast to discuss these quarterly results today.</p>
<p>Forward-looking statements in this release involve risks that could cause results to differ.</p>
<p>New products may not be accepted by customers and could fail to reach the market on time.</p>
<p>Our cloud services team signed several multi-year agreements with government agencies.</p>
</body></html>"""

FILING = f"""<SEC-DOCUMENT>
<DOCUMENT>
<TYPE>8-K
<TEXT><html><body><p>We launched a brand new product line that is only on the cover page today.</p></body></html></TEXT>
</DOCUMENT>
<DOCUMENT>
<TYPE>EX-99.2
<TEXT><html><body><p>We introduced a new product in this investor presentation that should not count.</p></body></html></TEXT>
</DOCUMENT>
<DOCUMENT>
<TYPE>EX-99.1
<TEXT>{RELEASE}</TEXT>
</DOCUMENT>
</SEC-DOCUMENT>"""


def main() -> int:
    text = npd.release_text(FILING.encode())
    assert text and "Atlas platform" in text and "cover page" not in text, text
    n, k = npd.count(text)
    # Plain sentences: Atlas, sensors, enterprise, cloud = 4; new: Atlas, sensors = 2.
    assert (n, k) == (4, 2), (n, k)
    only_99 = FILING.replace("EX-99.1", "EX-99")
    assert "Atlas" in npd.release_text(only_99.encode())
    none = FILING.replace("EX-99.1", "EX-10.1").replace("EX-99.2", "EX-10.2")
    assert npd.release_text(none.encode()) is None
    print("new products sample: all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
