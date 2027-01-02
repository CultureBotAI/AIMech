# /// script
# dependencies = ["playwright>=1.56,<2"]
# ///
"""Check generated pages with Chromium via uv run scripts/check_pages_browser.py.

Install Playwright's Chromium or set CHROMIUM_EXECUTABLE to a local browser.
"""

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = Path(__file__).resolve().parents[1] / "pages"


def check_map(page):
    url = (PAGES / "map.html").as_uri()
    page.goto(url + "?q=absent-test-point-0000")
    status = page.locator("#map-count")
    assert "No matching points" in status.inner_text(), status.inner_text()
    # AIO:Layer is a record ID and aio:Layer is a class. Only a record link
    # should narrow the search to one point.
    data = json.loads((PAGES / "corpus_map.json").read_text(encoding="utf-8"))
    matches = sum(
        any("aio:layer" in field.lower() for field in (name, rid, data["classes"][group]))
        for _, _, group, rid, name in data["points"]
    )
    assert matches > 1
    page.goto(url + "?q=aio%3ALayer")
    legacy = status.inner_text()
    page.goto(url + "?id=AIO%3ALayer")
    exact = status.inner_text()
    search = page.locator("#map-search")
    search.fill("aio:Layer")
    inclusive = f"{matches} / {data['n']} matched"
    results = (legacy, exact, status.inner_text())
    assert results == (inclusive, f"1 / {data['n']} matched", inclusive), results
    page.reload()
    assert status.inner_text() == inclusive
    page.goto(url + "?id=AIMech%3AAdam")
    assert status.inner_text().startswith("1 / "), status.inner_text()
    search.press("Escape")
    page.reload()
    assert status.inner_text() == f"{data['n']} concepts shown"


def check_shared_map_point(page):
    # Put two real records at the centre so a later projection cannot move the test target.
    path = PAGES / "map.html"
    page.goto(path.as_uri())
    payload = page.locator("#corpus-map-data").text_content()
    data = json.loads(payload)
    pair = [p for p in data["points"] if p[4].startswith(("FedRep (", "FedTHE ("))]
    assert len(pair) == 2
    for point in pair:
        point[:2] = [0.5, 0.5]
    data["points"] = pair
    page.set_content(path.read_text(encoding="utf-8").replace(payload, json.dumps(data)))

    canvas = page.locator("#corpus-map")
    canvas.click()
    links = page.locator("dialog a")
    assert links.all_text_contents() == [p[4] for p in pair], page.url
    assert [link.get_attribute("href") for link in links.all()] == [data["hrefs"][p[3]] for p in pair]
    page.keyboard.press("Escape")
    canvas.press("ArrowRight")
    canvas.press("Enter")
    assert links.first.is_visible()
    page.keyboard.press("Escape")

    page.locator("#map-search").fill("FedTHE")
    canvas.click()
    fedthe = next(p[3] for p in pair if p[4].startswith("FedTHE ("))
    page.wait_for_url((PAGES / data["hrefs"][fedthe]).as_uri())


def check_table_filters(page):
    """The same search must select the same concepts in the figure and its table."""
    page.goto((PAGES / "map.html").as_uri() + "?id=AIO%3ALayer")
    page.locator("#map-table summary").click()
    rows = page.locator("#map-table-body tr")
    rows.first.wait_for()
    assert rows.count() == 1
    assert rows.first.locator("code").inner_text() == "AIO:Layer"
    assert rows.first.locator("a").get_attribute("href") == "aio/Layer.html"
    page.locator("#map-search").fill("personalized federated learning")
    names = rows.locator("a").all_text_contents()
    assert any(n.startswith("FedRep (") for n in names)
    assert any(n.startswith("FedTHE (") for n in names)
    assert page.locator("#map-count").inner_text().startswith(f"{len(names)} / ")

    page.goto((PAGES / "graph.html").as_uri())
    page.locator("#graph-table summary").click()
    nodes = page.locator("#graph-node-body tr")
    edges = page.locator("#graph-edge-body tr")
    nodes.first.wait_for()
    graph = json.loads(page.locator("#network-graph-data").text_content())
    assert nodes.count() == len(graph["nodes"])
    assert edges.count() == len(graph["edges"])
    page.locator("#graph-search").fill("absent-test-point-0000")
    assert nodes.count() == edges.count() == 0


def check_phone_layout(page):
    uri = "https://w3id.org/aio/TrainingStrategySubset"
    page.goto((PAGES / "aio/TrainingStrategy.html").as_uri())
    code = page.get_by_text(uri, exact=True)
    widths = {}
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 800})
        assert code.is_visible() and code.inner_text() == uri
        assert code.evaluate("el => getComputedStyle(el).userSelect") != "none"
        widths[width] = page.evaluate("document.documentElement.scrollWidth")
    assert widths == {320: 320, 390: 390}, widths

    identifier = page.get_by_text("AIMech:AsynchronousSuccessiveHalving", exact=True)
    for width in (320, 390, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert identifier.evaluate("el => el.getClientRects().length === 1")
        assert page.evaluate("document.documentElement.scrollWidth") == width

    for path in ("index.html", "curated/DelayedRejectionAdaptiveMetropolis.html"):
        page.goto((PAGES / path).as_uri())
        for width in (320, 390):
            page.set_viewport_size({"width": width, "height": 800})
            actual = page.evaluate("document.documentElement.scrollWidth")
            assert actual == width, (path, width, actual)
            # File paths and the concept ID should not split a word to fit the page.
            selector = ".card-body code" if path == "index.html" else ".detail-id, .callout a code"
            labels = page.locator(selector)
            assert labels.count() > 0
            assert labels.evaluate_all("""els => els.every(el => {
                const text = document.createRange();
                text.selectNodeContents(el);
                return text.getClientRects().length === 1;
            })""")

    # Long layer names, source URLs, equations, paths and revision hashes.
    for path in (
        "aio/GlobalAveragePooling3DLayer.html",
        "curated/TwoStageHardThresholdingWithVotingAndPluralityRuleForInvalidInstruments.html",
        "curated/FABOLAS.html",
        "curated/IterativeThresholdSearch.html",
        "curated/GaussianLossSmoothedMixedModelVariationalInference.html",
    ):
        page.goto((PAGES / path).as_uri())
        for width in (320, 390):
            page.set_viewport_size({"width": width, "height": 800})
            actual = page.evaluate("document.documentElement.scrollWidth")
            assert actual == width, (path, width, actual)

    page.goto((PAGES / "curated/DemandExecutionCoPE.html").as_uri())
    note = page.locator(".identity-box")
    for width in (320, 390, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert note.evaluate("el => el.scrollWidth <= el.clientWidth")
        assert page.evaluate("document.documentElement.scrollWidth") == width


def check_heading_words(page):
    # Count labels should move below a long heading before a word splits.
    for path, selector, width in (
        ("curated/Adam.html", ".section-header > span", 390),
        ("index.html", ".card-count", 390),
        ("schema.html", ".schema-enum > p:not(.meta)", 390),
    ):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto((PAGES / path).as_uri())
        labels = page.locator(selector)
        assert labels.count()
        assert labels.evaluate_all(r"""els => els.every(el => {
            const text = el.firstChild;
            const range = document.createRange();
            return [...text.data.matchAll(/[A-Za-z]+/g)].every(match => {
                range.setStart(text, match.index);
                range.setEnd(text, match.index + match[0].length);
                return range.getClientRects().length === 1;
            });
        })"""), path


def check_map_width(page):
    url = (PAGES / "map.html").as_uri() + "?id=AIMech%3ADelayedRejectionAdaptiveMetropolis"
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto(url)
        assert page.locator("#map-count").inner_text().startswith("1 / ")
        # A clipped canvas can leave the document width unchanged.
        canvas, frame = page.locator("#corpus-map").evaluate(
            "el => [el.clientWidth, el.parentElement.clientWidth]"
        )
        assert 0 < canvas == frame <= width, (width, canvas, frame)


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        try:
            page = browser.new_page()
            check_map(page)
            check_shared_map_point(page)
            check_table_filters(page)
            check_phone_layout(page)
            check_heading_words(page)
            check_map_width(page)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
