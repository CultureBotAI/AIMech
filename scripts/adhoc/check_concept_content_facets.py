"""Check the AIMech table pilot for the fleet record-content rollout (2026-12-12).

Inputs: the current checkout's curated and imported YAML, and a local or public browse URL.
Outputs: source distributions and checked record counts. Use --counts-only to inspect sources offline.
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from runpy import run_path
from urllib.parse import urljoin

import yaml

ROOT = Path(__file__).resolve().parents[2]
KEYS = ("aliases", "sources", "mappings", "claims")
STATES = {"+": "present", "-": "missing", "?": "unassessed", "/": "inapplicable"}


def known(value):
    return "+" if value else "-"


def source_rows():
    rows = {}
    targets = set()
    for path in sorted((ROOT / "data/curated").glob("*.yaml")):
        doc = yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)
        sources = {source["source_id"] for source in doc.get("evidence_sources", [])}
        mapped = {m["target"] for m in doc.get("aio_mappings", [])}
        targets.update(mapped)
        cited = {ev.get("source_id") for claim in doc.get("claims", []) for ev in claim.get("evidence", [])}
        mapping = "+" if mapped else "-" if doc.get("aio_no_match") else "?"
        rows[doc["id"]] = known(doc.get("aliases")) + known(sources) + mapping + known(cited & sources)
    for path in sorted((ROOT / "data/aio").glob("*.yaml")):
        doc = yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)
        aliases = any(syn.get("value") for syn in doc.get("synonyms", []))
        rows[doc["id"]] = known(aliases) + known(doc.get("definition_sources")) + known(doc["id"] in targets) + "/"
    return rows


def check_browser(browser, url, expected, width, screenshots):
    from playwright.sync_api import expect

    page = browser.new_page(viewport={"width": width, "height": 850})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url + "?origin=all&context=pilot#conceptTable")
    table = page.locator('#conceptTable tbody tr')
    rendered = table.evaluate_all("""rows => Object.fromEntries(rows.map(r => {
      const strip = r.querySelector('[role=img][aria-label]');
      const keys = ['aliases', 'sources', 'mappings', 'claims'];
      const labels = ['Alternative names', 'Listed sources', 'AIO–curated mappings', 'Claims with cited evidence'];
      const states = {present: ['+', '+', 'Recorded'], missing: ['-', '−', 'Not recorded'],
        unassessed: ['?', '?', 'Not assessed'], inapplicable: ['/', '/', 'Inapplicable']};
      const cells = [...strip.querySelectorAll('[data-feature]')];
      const descriptions = cells.map((c,i) => {
        const [code, mark, label] = states[c.dataset.state];
        if (c.dataset.feature !== keys[i] || code !== r.dataset.contentVector[i] || !c.textContent.startsWith(mark))
          throw new Error('Cell differs from its indexed state');
        return labels[i] + ': ' + label;
      });
      if (cells.length !== keys.length || strip.getAttribute('aria-label') !== descriptions.join('. '))
        throw new Error('Incomplete strip description');
      return [r.querySelector('code').textContent.trim(), r.dataset.contentVector];
    }))""")
    assert rendered == expected
    panel = page.locator(".content-filter-panel")
    panel.locator('summary').focus()
    page.keyboard.press('Enter')
    expect(panel).to_have_attribute("open", "")
    visible = page.locator('#conceptTable tr[data-content-vector]:visible')

    def verify(criteria):
        matches = sorted(k for k, vector in expected.items() if all(vector[i] == s for i, s in criteria.items()))
        expect(page.locator('#matchCount')).to_have_text(str(len(matches)))
        actual = visible.evaluate_all("rows => rows.map(r => r.querySelector('code').textContent.trim())")
        assert sorted(actual) == matches

    def choose(i, char):
        page.locator(f'[data-content-filter="{KEYS[i]}"]').select_option(STATES[char] if char else '')

    for i in range(len(KEYS)):
        for state in sorted({v[i] for v in expected.values()}):
            choose(i, state)
            verify({i: state})
        choose(i, None)
    choose(0, '-')
    choose(2, '+')
    verify({0: '-', 2: '+'})
    page.locator('#sortSelect').select_option('name-desc')
    previous = page.url
    assert 'context=pilot' in previous and previous.endswith('#conceptTable')
    page.reload()
    verify({0: '-', 2: '+'})
    visible.first.locator('a').first.click()
    page.go_back()
    verify({0: '-', 2: '+'})
    page.locator('#searchInput').fill('literal-no-match-<>')
    expect(page.locator('#emptyResults')).to_be_visible()
    page.locator('#resetFilters').click()
    verify({})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    if screenshots:
        table.first.evaluate("row => row.scrollIntoView({block:'center'})")
        page.screenshot(path=screenshots / f'aimech-facets-{width}.png')
    for state in ('+', '-'):
        choose(0, state)
        link = visible.first.locator('a').first
        target = urljoin(page.url, link.get_attribute('href'))
        link.click()
        expect(page).to_have_url(target)
        assert page.get_by_text('Aliases:', exact=True).count() + page.get_by_text('Synonyms:', exact=True).count() == (state == '+')
        page.go_back()
    assert not errors, errors
    page.close()
    print(f'{width}px: signed combinations, every source cohort, details, bookmarks, sort and keyboard verified')


def check_bookmarked_tables(browser, url, expected):
    from playwright.sync_api import expect

    page = browser.new_page()
    for route, feature, index, state in (
        ('browse.html', 'mappings', 2, 'unassessed'),
        ('kinds/algorithm.html', 'claims', 3, 'inapplicable'),
        ('branches/Layer.html', 'aliases', 0, 'missing'),
    ):
        address = urljoin(url, route) + '?content-' + feature + '=' + state
        page.goto(address)
        control = page.locator(f'[data-content-filter="{feature}"]')
        expect(control).to_have_value(state)
        expect(page).to_have_url(address)
        local = page.locator('#conceptTable tbody tr code').all_text_contents()
        wanted = sorted(i for i in local if STATES[expected[i][index]] == state)
        expect(page.locator('#matchCount')).to_have_text(str(len(wanted)))
        assert sorted(page.locator('#conceptTable tbody tr:visible code').all_text_contents()) == wanted
        if not wanted:
            expect(page.locator('#emptyResults')).to_be_visible()
        page.locator('#resetFilters').click()
        expect(page.locator('#matchCount')).to_have_text(str(len(local)))
        if not wanted and state in ('unassessed', 'inapplicable'):
            expect(control.locator(f'option[value="{state}"]')).to_have_count(0)
            page.goto(address)
            control.select_option('present')
            expect(control.locator(f'option[value="{state}"]')).to_have_count(0)
        if route == 'browse.html':
            page.goto(address)
            page.evaluate("""() => {
                const target = new URL(location.href);
                target.searchParams.set('content-mappings', 'inapplicable');
                history.pushState(null, '', target);
                dispatchEvent(new PopStateEvent('popstate'));
            }""")
            expect(control).to_have_value('inapplicable')
            expect(control.locator('option[value="unassessed"]')).to_have_count(0)
            page.go_back()
            expect(control).to_have_value('unassessed')
            expect(control.locator('option[value="inapplicable"]')).to_have_count(0)
            expect(control.locator('option[value="missing"]')).to_have_count(1)
    page.close()


def check_content_failures(browser, url):
    from playwright.sync_api import expect

    route_url = urljoin(url, 'branches/TrainingStrategy.html')
    profile_tag = r'(<script id="contentProfile"[^>]*>)(.*?)(</script>)'
    for fault in (
        'unavailable script', 'invalid profile', 'invalid vector', 'unassessed',
        'missing panel', 'missing aliases', 'stale labels', 'unknown bookmark', 'unknown without script',
    ):
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        if fault in ('unavailable script', 'unknown without script'):
            page.route('**/record-facets.js', lambda route: route.abort())
        elif fault != 'unknown bookmark':
            def change_html(route):
                response = route.fetch()
                html = response.text()
                if fault == 'invalid profile':
                    html, changes = re.subn(profile_tag, r'\1{"version":99}\3', html, count=1, flags=re.S)
                elif fault == 'missing panel':
                    html, changes = re.subn(r'<details class="content-filter-panel".*?</details>', '',
                                            html, count=1, flags=re.S)
                elif fault == 'missing aliases':
                    html, changes = re.subn(r'<label><span>Alternative names</span><select [^>]*>.*?</select></label>',
                                            '', html, count=1, flags=re.S)
                elif fault == 'stale labels':
                    html, changes = re.subn(r'<details class="content-filter-panel"[^>]*>',
                                            """<details class="content-filter-panel" data-state-labels='{"future":null}'>""",
                                            html, count=1)
                else:
                    pattern = r'data-content-vector="([+?/-]+)"'
                    old = re.search(pattern, html).group(1)
                    vector = '?' + old[1:] if fault == 'unassessed' else 'invalid'
                    html, changes = re.subn(pattern, f'data-content-vector="{vector}"', html, count=1)
                    if fault == 'unassessed':
                        profile = json.loads(re.search(profile_tag, html, re.S).group(2))
                        renderer = run_path(str(ROOT / 'src/aimech/claw_facets/facets.py'))['Facets'](profile)
                        assert renderer.strip(old) in html
                        html = html.replace(renderer.strip(old), renderer.strip(vector), 1)
                assert changes == 1
                route.fulfill(response=response, body=html)
            page.route('**/branches/TrainingStrategy.html*', change_html)

        requested = 'future' if fault.startswith('unknown') else 'unassessed'
        clean_url = route_url + '?context=pilot&content-layout=cards'
        address = clean_url + '&content-aliases=' + requested
        page.goto(address)
        aliases = page.locator('[data-content-filter="aliases"]')
        rows = page.locator('#conceptTable tbody tr')
        visible = page.locator('#conceptTable tbody tr:visible')
        missing_control = fault in ('missing panel', 'missing aliases')
        if missing_control:
            expect(aliases).to_have_count(0)
        else:
            expect(aliases).to_have_value(requested)
        expect(page).to_have_url(address)
        if fault in ('unassessed', 'stale labels'):
            size = int(fault == 'unassessed')
            expect(aliases).to_be_enabled()
            expect(aliases.locator('option:checked')).to_have_text(f'Not assessed ({size})')
            expect(page.locator('#matchCount')).to_have_text(str(size))
            expect(visible).to_have_count(size)
            if size:
                expect(visible.locator('[data-feature="aliases"]')).to_have_attribute('data-state', 'unassessed')
        else:
            if not missing_control:
                if fault == 'unknown bookmark':
                    expect(aliases).to_be_enabled()
                else:
                    expect(aliases).to_be_disabled()
                expect(aliases.locator('option:checked')).to_contain_text('count unavailable')
            expect(visible).to_have_count(0)
            expect(page.locator('#contentUnavailable')).to_be_visible()
            expect(page.locator('#contentUnavailable')).to_contain_text('selected content filters are unavailable')
            expect(page.locator('#matchCount')).to_be_hidden()
            expect(page.locator('#emptyResults')).to_be_hidden()
        page.locator('#resetFilters').click()
        expect(page).to_have_url(clean_url)
        if fault in ('unassessed', 'stale labels', 'unknown bookmark'):
            expect(page.locator('#contentUnavailable')).to_be_hidden()
        else:
            expect(page.locator('#contentUnavailable')).to_be_visible()
        expect(visible).to_have_count(rows.count())
        page.locator('#sortSelect').select_option('name-desc')
        assert visible.evaluate_all(
            'rows => rows.every((row, i) => !i || rows[i - 1].dataset.name.localeCompare(row.dataset.name) >= 0)'
        )
        sample = rows.filter(has_text='Content assessment unavailable') if fault == 'invalid vector' else rows.first
        record_id = sample.locator('code').text_content()
        page.locator('#searchInput').fill(record_id)
        expected_matches = rows.evaluate_all(
            """(items, id) => items.filter(row => row.dataset.search.toLowerCase().includes(id.toLowerCase()))
               .map(row => row.querySelector('code').textContent)""", record_id
        )
        expect(visible.locator('code')).to_have_text(expected_matches)
        expect(sample.locator('td:first-child a')).to_be_visible()
        if fault == 'invalid vector':
            expect(sample).to_contain_text('Content assessment unavailable')
        page.locator('#searchInput').fill('no-such-concept-for-this-fixture')
        expect(visible).to_have_count(0)
        expect(page.locator('#emptyResults')).to_be_visible()
        assert not errors, errors
        page.close()
    print('Verified nine cases covering missing components, control metadata, signed counts and native recovery.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', nargs='?')
    parser.add_argument('--counts-only', action='store_true')
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    expected = source_rows()
    for i, key in enumerate(KEYS):
        print(key, dict(Counter(vector[i] for vector in expected.values())))
    print(len(expected), 'source records')
    if args.counts_only:
        return
    if not args.url:
        parser.error('pass the browse URL or --counts-only')
    from playwright.sync_api import sync_playwright

    with sync_playwright() as runner:
        browser = runner.chromium.launch(channel='chrome')
        if args.screenshots:
            args.screenshots.mkdir(parents=True, exist_ok=True)
        for width in (1280, 390):
            check_browser(browser, args.url, expected, width, args.screenshots)
        check_bookmarked_tables(browser, args.url, expected)
        check_content_failures(browser, args.url)
        offline = browser.new_page(java_script_enabled=False)
        offline.goto(args.url)
        assert offline.locator('#conceptTable [role=img][aria-label]').count() == len(expected)
        assert offline.locator('#conceptTable tbody tr a').first.is_visible()
        browser.close()


if __name__ == '__main__':
    main()
