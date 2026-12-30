"""Review screenshots for the model picker and Describe it designs: the What if
page as PR 58 builds it (sample data), before and with the design overlay, at
desktop and phone widths, in Chromium.

    python shots.py http://localhost:8000/ OUTDIR
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
base, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads((HERE / "picker.json").read_text())
css = (HERE / "overlay.css").read_text()
js = (HERE / "overlay.js").read_text()
STATES = ["before", "picker", "describe", "describe-result"]
SIZES = {"desktop": dict(viewport={"width": 1280, "height": 900}, device_scale_factor=1),
         "phone": dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)}
with sync_playwright() as p:
    b = p.chromium.launch()
    for size, opts in SIZES.items():
        for st in STATES:
            ctx = b.new_context(**opts)
            pg = ctx.new_page()
            pg.goto(base + "stock/NVDA/what-if/", wait_until="networkidle")
            if st == "describe-result":
                # set the page to what the typed scenario maps to: inflation hot (a lot),
                # rates up (extreme), sales growth off
                pg.locator('[data-sw="inflation"]:visible').first.click()
                pg.locator('[data-seg="rates-step"]:visible button[data-v="extreme"]').first.click()
                pg.locator('[data-sw="growth"]:visible').first.click()
            if st != "describe":
                pg.locator("[data-run]:visible").first.click()
                pg.wait_for_timeout(1500)
            if st != "before":
                pg.add_style_tag(content=css)
                pg.add_script_tag(content=js)
                pg.evaluate("([s, c]) => window.dzApply(s, c)", [st, cfg])
                pg.wait_for_timeout(300)
            # sideways scroll check
            sw = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            pg.evaluate("window.scrollTo(0, 0)")
            f = out / f"{st}-{size}.png"
            pg.screenshot(path=str(f), full_page=True)
            print(f.name, "sideways scroll px:", sw, flush=True)
            ctx.close()
    b.close()
