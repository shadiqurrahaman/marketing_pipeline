"""Render docs/er_diagram.mmd (Mermaid) to docs/img/er_diagram.png.

GitHub draws the Mermaid block in README.md natively; the PNG is for viewers
that don't (PDF exports, plain Markdown previews). Needs internet access to
load Mermaid from the jsDelivr CDN, and a browser like the other scripts.
Usage: python scripts/render_er_diagram.py
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "er_diagram.mmd"
PNG = ROOT / "docs" / "img" / "er_diagram.png"
MERMAID_JS = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><script src="{js}"></script>
<style>body {{ margin: 0; background: #fff; }} #out {{ display: inline-block; padding: 24px; }}</style>
</head><body><div id="out"></div><script>
mermaid.initialize({{ startOnLoad: false, theme: "neutral", er: {{ useMaxWidth: false }},
                      fontFamily: "Segoe UI, Helvetica, Arial, sans-serif" }});
mermaid.render("er", {source}).then(r => {{
  document.getElementById("out").innerHTML = r.svg;
  document.body.dataset.done = "1";
}});
</script></body></html>"""


def launch(p):
    try:
        return p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        return p.chromium.launch(headless=True)


def main() -> None:
    html = PAGE.format(js=MERMAID_JS, source=json.dumps(SOURCE.read_text(encoding="utf-8")))
    PNG.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 1600, "height": 1200}, device_scale_factor=2)
        page.set_content(html, wait_until="networkidle")
        page.wait_for_selector("body[data-done='1']", timeout=30_000)
        page.locator("#out").screenshot(path=str(PNG))
        browser.close()
    print(f"Saved {PNG}")


if __name__ == "__main__":
    main()
