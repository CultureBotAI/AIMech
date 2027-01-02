// AIMech concept-tree release check, 2026-12-15. Input: Pages directory URL.
// Verifies public counts, a declared AIO parent, native links, history and keyboard navigation.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {parseArgs} = require("node:util");
const { chromium } = require("playwright");

async function checkSkip(page) {
  const address = page.url();
  const skip = page.getByRole("link", {name: "Skip to main content", exact: true});
  assert.equal(await skip.count(), 1);
  await skip.press("Enter");
  assert.equal(page.url(), address, "Skipping navigation must preserve the tree selection");
  assert.equal(await page.locator("main:focus").count(), 1);
}

async function verify(browser, base, width, checkLocalFiles) {
  const page = await browser.newPage({viewport: {width, height: 850}});
  const errors = [];
  const requests = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => requests.push(new URL(request.url()).pathname));
  page.on("response", response => {
    if (response.status() >= 400) errors.push(response.status() + " " + response.url());
  });
  page.on("requestfailed", request => {
    if (request.failure()?.errorText !== "net::ERR_ABORTED") errors.push(request.url());
  });
  try {
    const response = await page.request.get(new URL("index.json", base).href);
    assert.ok(response.ok());
    const index = await response.json();
    if (checkLocalFiles) {
      for (const row of index) assert.ok(fs.statSync(path.join(__dirname, "../../pages", row.page)).isFile(), row.page);
    }
    const family = index.find(row => row.id === "AIO:AbstractRNNCell");
    assert.ok(family.branches.includes("Layer"));
    await page.goto(new URL("index.html", base).href);
    await page.getByRole("link", {name: "Explore the concept tree"}).click();
    await page.locator(".mt-chart-link").first().waitFor();
    await page.getByRole("link", {name: "Concept tree overview", exact: true}).focus();
    await page.keyboard.press("Enter");
    await page.getByRole("heading", {name: "Largest categories"}).waitFor();
    await page.getByRole("link", {name: "Browse all concepts"}).click();
    await page.getByRole("link", {name: "Explore the concept tree"}).click();
    await page.locator(".mt-chart-link").first().waitFor();
    assert.ok(!requests.some(path => path.endsWith("concept-tree-edges.json")));
    for (const [origin, label] of Object.entries({aio: "AIO classes", curated: "Curated concepts"})) {
      const count = index.filter(row => row.origin === origin).length;
      const group = page.locator("summary").filter({hasText: label});
      assert.equal((await group.locator(".mt-count").textContent()).replaceAll(",", ""), String(count));
    }
    const algorithms = index.filter(row => row.origin === "curated" && row.kind === "algorithm");
    const branch = page.locator("details").filter({has: page.locator("summary", {hasText: "Curated concepts"})});
    if (!await branch.evaluate(element => element.open)) await branch.locator("summary").click();
    await branch.locator('.mt-category[href="#group=curated&category=algorithm"]').click();
    await page.locator(".mt-record").first().waitFor();
    assert.ok(algorithms.length > 50);
    await page.getByRole("link", {name: "Next", exact: true}).click();
    await page.getByText("Page 2 of ", {exact: false}).last().waitFor({state: "attached"});
    await checkSkip(page);
    const selection = page.locator(".mt-record").first();
    const id = await selection.locator(".mt-id").textContent();
    assert.ok(algorithms.some(row => row.id === id));
    await selection.click();
    await page.locator(".mt-primary-id").filter({hasText: id}).waitFor();
    const input = page.getByRole("textbox", {name: "Open a record by ID"});
    await input.fill("AIMech:ZeroOneAdamLinearizedLocalStepCompressedAdam");
    await input.press("Enter");
    const mapping = page.locator(".mt-edge").filter({hasText: "related_match"});
    await mapping.locator(".mt-target").filter({hasText: "AIO:ArtificialNeuralNetwork"}).waitFor();
    assert.equal(await mapping.getByRole("link", {name: "Source", exact: true}).count(), 0);
    await page.locator(".mt-back").click();
    await page.locator(".mt-primary-id").filter({hasText: id}).waitFor();
    await input.fill(family.id);
    await input.press("Enter");
    await page.getByRole("heading", {name: family.name, exact: true}).waitFor();
    const deepLink = page.url();
    await checkSkip(page);
    const parent = page.locator(".mt-edge").filter({hasText: "subClassOf"}).getByRole("link", {name: /Layer.*AIO:Layer/});
    await parent.focus();
    await page.keyboard.press("Enter");
    await page.getByRole("heading", {name: "Layer", exact: true}).waitFor();
    await page.goBack();
    await page.locator(".mt-primary-id").filter({hasText: family.id}).waitFor();
    const full = page.getByRole("link", {name: "Open full record"});
    await Promise.all([page.waitForURL(new URL(family.page, base).href), full.click()]);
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

async function verifyRecovery(browser, base, width) {
  const page = await browser.newPage({viewport: {width, height: 850}});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  try {
    // A failed initial load must recover on the original deep link.
    await page.route("**/index.json", route => route.fulfill({status: 503, body: ""}), {times: 1});
    await page.route("**/concept-tree-edges.json", route => route.fulfill({
      json: {"AIO:AbstractRNNCell": [["subClassOf", "AIO:UnavailableInCurrentIndex"]]},
    }));
    await page.route("**/concept-tree-edges.json", route => route.fulfill({status: 503, body: ""}), {times: 1});
    await page.goto(new URL("concept-tree.html#record=AIO%3AAbstractRNNCell", base).href);
    await page.getByRole("button", {name: "Retry"}).click();
    await page.getByRole("button", {name: "Retry"}).click();
    await page.getByRole("link", {name: "Open full record"}).waitFor();
    await page.locator(".mt-target").filter({hasText: "AIO:UnavailableInCurrentIndex"}).waitFor();
    assert.equal(await page.getByRole("link", {name: "AIO:UnavailableInCurrentIndex"}).count(), 0);
    const category = "concept-tree.html#group=curated&category=algorithm&page=2";
    await page.goto("about:blank");
    const coldPage = await page.goto(new URL(category + "&record=missing", base).href);
    assert.ok(coldPage?.ok(), "Expected a fresh tree document for the missing identifier.");
    await page.getByText("This identifier has no local record.").waitFor();
    await page.getByRole("link", {name: "Return to category"}).click();
    await page.locator(".mt-record").first().waitFor();
    assert.equal(page.url(), new URL(category, base).href);
    assert.deepEqual(errors, []);
    console.log(width + "px: transient index failure, stale target and cold recovery passed.");
  } finally { await page.close(); }
}

async function main() {
  const {values, positionals} = parseArgs({
    options: {"local-files": {type: "boolean"}}, allowPositionals: true,
  });
  if (positionals.length !== 1) throw new Error("Pass one Pages directory or tree page URL.");
  const base = new URL(positionals[0]);
  if (base.pathname.endsWith(".html")) base.pathname = new URL(".", base).pathname;
  if (!base.pathname.endsWith("/")) base.pathname += "/";
  base.search = "";
  base.hash = "";
  const checkLocalFiles = values["local-files"];
  if (checkLocalFiles && !["localhost", "127.0.0.1", "[::1]"].includes(base.hostname)) {
    throw new Error("--local-files requires the URL of the local preview.");
  }
  const browser = await chromium.launch({channel: "chrome"});
  try {
    for (const width of [320, 1280]) {
      await verify(browser, base, width, checkLocalFiles);
      await verifyRecovery(browser, base, width);
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
