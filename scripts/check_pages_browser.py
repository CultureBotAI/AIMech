# /// script
# dependencies = ["playwright>=1.56,<2"]
# ///
"""Check generated pages with Chromium via uv run scripts/check_pages_browser.py.

Install Playwright's Chromium or set CHROMIUM_EXECUTABLE to a local browser.
"""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = Path(__file__).resolve().parents[1] / "pages"


def check_map(page):
    url = (PAGES / "map.html").as_uri()
    page.goto(url + "?q=absent-test-point-0000")
    status = page.locator("#map-count")
    assert "No matching points" in status.inner_text(), status.inner_text()
    page.goto(url + "?q=AIMech%3AAdam")
    assert status.inner_text().startswith("1 / "), status.inner_text()


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        try:
            page = browser.new_page()
            check_map(page)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
