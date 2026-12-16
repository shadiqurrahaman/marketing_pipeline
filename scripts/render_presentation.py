"""Render docs/presentation/index.html to docs/presentation/presentation.pdf.

One 1280x720 slide per page. Optional: --preview DIR also writes one PNG per slide.
Usage: python scripts/render_presentation.py [--preview DIR]
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "docs" / "presentation" / "index.html"
PDF = ROOT / "docs" / "presentation" / "presentation.pdf"


def launch(p):
    try:
        return p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        return p.chromium.launch(headless=True)


def main() -> None:
    preview_dir = Path(sys.argv[sys.argv.index("--preview") + 1]) if "--preview" in sys.argv else None
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(DECK.as_uri(), wait_until="load")
        page.wait_for_timeout(500)
        page.emulate_media(media="print")
        page.pdf(path=str(PDF), prefer_css_page_size=True, print_background=True)
        print(f"Saved {PDF}")

        if preview_dir:
            preview_dir.mkdir(parents=True, exist_ok=True)
            count = page.locator("section.slide").count()
            for n in range(count):
                page.locator("section.slide").nth(n).screenshot(path=str(preview_dir / f"slide_{n + 1:02d}.png"))
            print(f"Saved {count} slide previews to {preview_dir}")
        browser.close()


if __name__ == "__main__":
    main()
