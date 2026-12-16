"""Save the running dashboard as PNG and PDF (for submission).

Needs the dashboard running (python -m streamlit run dashboard/app.py).
Uses the local Google Chrome if present (no download); otherwise run
`python -m playwright install chromium` once.
Usage: python scripts/capture_dashboard.py [url]
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "img"
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
WIDTH = 1500


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)  # local Google Chrome
        except Exception:
            # No Chrome installed: use Playwright's Chromium (python -m playwright install chromium)
            browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": WIDTH, "height": 1000}, device_scale_factor=2)
        page.goto(URL, wait_until="networkidle")
        # Wait for the last visual to render, then for Plotly charts to draw.
        page.wait_for_selector("table.pbi-table", timeout=60_000)
        page.wait_for_selector(".js-plotly-plot .main-svg", timeout=60_000)
        page.wait_for_timeout(2_500)

        height = page.evaluate(
            "() => Math.max(document.querySelector('[data-testid=\"stMainBlockContainer\"], .block-container')?.scrollHeight || 0,"
            " document.body.scrollHeight)"
        )
        page.set_viewport_size({"width": WIDTH, "height": int(height) + 40})
        page.wait_for_timeout(1_000)

        png = OUT_DIR / "dashboard.png"
        page.screenshot(path=str(png), full_page=True)

        pdf = OUT_DIR / "dashboard.pdf"
        page.emulate_media(media="screen")
        page.pdf(path=str(pdf), width=f"{WIDTH}px", height=f"{int(height) + 60}px",
                 print_background=True, margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        browser.close()
    print(f"Saved {png}\nSaved {pdf}")


if __name__ == "__main__":
    main()
