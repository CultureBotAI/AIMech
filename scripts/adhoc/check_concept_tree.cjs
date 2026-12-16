// AIMech concept-tree release check, 2026-12-15. Input: Pages directory URL.
// Verifies public counts, a declared AIO parent, native links, history and keyboard navigation.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

async function verify(browser, base, width) {
  const page = await browser.newPage({viewport: {width, height: 850}});
  const errors = [];
  const requests = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => requests.push(new URL(request.url()).pathname));
  try {
    const index = await (await page.request.get(new URL("index.json", base).href)).json();
    const family = index.find(row => row.id === "AIO:AbstractRNNCell");
    assert.ok(family.branches.includes("Layer"));
    await page.goto(new URL("index.html", base).href);
    await page.getByRole("link", {name: "Explore the concept tree"}).click();
    await page.locator(".mt-chart-link").first().waitFor();
    assert.ok(!requests.some(path => path.endsWith("concept-tree-edges.json")));
    for (const [origin, label] of Object.entries({aio: "AIO classes", curated: "Curated concepts"})) {
      const count = index.filter(row => row.origin === origin).length;
      const group = page.locator("summary").filter({hasText: label});
      assert.equal((await group.locator(".mt-count").textContent()).replaceAll(",", ""), String(count));
    }
    const input = page.getByRole("textbox", {name: "Open a record by ID"});
    await input.fill(family.id);
    await input.press("Enter");
    await page.getByRole("heading", {name: family.name, exact: true}).waitFor();
    const deepLink = page.url();
    const parent = page.locator(".mt-edge").filter({hasText: "subClassOf"}).getByRole("link", {name: /Layer.*AIO:Layer/});
    await parent.focus();
    await page.keyboard.press("Enter");
    await page.getByRole("heading", {name: "Layer", exact: true}).waitFor();
    await page.goBack();
    await page.locator(".mt-primary-id").filter({hasText: family.id}).waitFor();
    const full = page.getByRole("link", {name: "Open full record"});
    await full.click();
    assert.equal(page.url(), new URL(family.page, base).href);
    await page.getByRole("heading", {name: family.name, exact: true}).waitFor();
    await page.goBack();
    await full.waitFor();
    assert.equal(page.url(), deepLink);
    await page.reload();
    await parent.waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(errors, []);
    console.log(width + "px: " + index.length + " records, declared parent, full record and Back passed.");
  } finally {
    await page.close();
  }
}

async function main() {
  const browser = await chromium.launch({channel: "chrome"});
  try {
    for (const width of [320, 1280]) await verify(browser, new URL(process.argv[2]), width);
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
