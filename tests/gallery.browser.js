// Optional UI regression check. Run with Playwright and Chrome available.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
const root = path.resolve(__dirname, "../public");
const origin = "https://gallery.test";

async function check(browser) {
  const context = await browser.newContext();
  const errors = [];
  context.on("weberror", e => errors.push(e.error().message));
  const serve = route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    const file = url.pathname.endsWith("/") ? url.pathname + "index.html" : url.pathname;
    return route.fulfill({path: path.join(root, file)});
  };
  await context.route("**/*", serve);
  const page = await context.newPage();
  page.setDefaultTimeout(3000);
  const find = selector => page.locator(selector).first();
  const saved = find(".saved-only");
  // Stable multi-image series even when a new release takes the top slot.
  const card = find('.results article[data-id="mist-03"]');
  const fav = card.locator(".favorite");
  const visible = () => page.locator(".results article:visible").count();
  await page.goto(origin + "/zh/#library");
  const total = await visible();
  assert(total > 1);
  await fav.press("Space");
  assert.equal(await fav.getAttribute("aria-pressed"), "true");
  await saved.click();
  assert.equal(await visible(), 1);
  await page.reload();
  assert.equal(await visible(), 1);
  await find('[data-filter="mist"]').click();
  await find("input[type=search]").fill("mist");
  assert.equal(await visible(), 1);
  await find('[data-filter="paper"]').click();
  assert.equal(await visible(), 0);
  await find('[data-filter="mist"]').click();
  await find("input[type=search]").fill("no-such-wallpaper");
  assert.equal(await visible(), 0);
  await find(".empty button").click();
  assert.equal(await visible(), total);
  await find(".lang").click();
  await page.waitForSelector("html.ready[lang=en]");
  assert.equal(await fav.getAttribute("aria-pressed"), "true");
  const second = await context.newPage();
  await second.goto(origin + await card.locator("a").getAttribute("href"));
  const detail = second.locator(".paging .favorite");
  assert.equal(await detail.getAttribute("aria-pressed"), "true");
  await second.keyboard.press("ArrowRight");
  assert.equal(await detail.getAttribute("aria-pressed"), "false");
  await second.goBack();
  assert.equal(await detail.getAttribute("aria-pressed"), "true");
  await detail.click();
  await page.waitForFunction(() => document.querySelector(".saved-only span").textContent === "0");
  await detail.click();
  await page.waitForFunction(() => document.querySelector(".saved-only span").textContent === "1");
  await second.close();
  await saved.click();
  await fav.click();
  assert.equal(await visible(), 0);
  assert(await find(".empty").isVisible());
  await find(".empty button").click();
  for (const route of ["/zh/series/mist/", "/styles/quiet-nature/", "/zh/devices/iphone-duo/"]) {
    await page.goto(origin + route);
    const heart = find(".results .favorite");
    await heart.click();
    assert.equal(await heart.getAttribute("aria-pressed"), "true");
    await heart.click();
    assert.equal(await heart.getAttribute("aria-pressed"), "false");
  }
  await page.goto(origin + "/");
  const mode = name => find('button[data-mode="' + name + '"]');
  const original = () => find(".copy .download").getAttribute("href");
  const first = await original();
  assert(await find(".clock").isVisible());
  const overlay = page.waitForResponse(origin + "/home-screen.svg");
  await mode("home").press("Enter");
  assert((await overlay).ok());
  assert.equal(await original(), first);
  assert(!(await find(".clock").isVisible()));
  assert.equal(await page.locator(".screen").evaluateAll(nodes =>
    nodes.filter(el => getComputedStyle(el, "::before").backgroundImage.includes("home-screen.svg")).length), 2);
  await find("input[type=range]").press("End");
  await find('[data-step="1"]').click();
  assert.equal(await mode("home").getAttribute("aria-pressed"), "true");
  assert.equal(await find("input[type=range]").inputValue(), "55");
  assert.notEqual(await original(), first);
  await page.waitForFunction(() => {
    const data = window.T9_readAppData();
    const id = document.querySelector(".copy .download").dataset.id;
    const next = data.items.find(item => item.id === id).img.preview;
    return [...document.querySelectorAll(".screen img")].every(img =>
      img.naturalWidth > 0 && img.currentSrc === new URL(next, location.href).href);
  });
  await mode("image").click();
  assert(!(await find(".clock").isVisible()));
  assert(!(await find(".screen i").isVisible()));
  await mode("lock").click();
  assert(await find(".clock").isVisible());
  await page.addInitScript(() => Object.defineProperty(window, "localStorage", {
    get() { throw new Error("Blocked"); }
  }));
  await page.reload();
  await fav.click();
  assert(await find(".notice").isVisible());
  assert.equal(await fav.getAttribute("aria-pressed"), "false");
  assert.equal(await visible(), total);
  assert(await original());
  assert.deepEqual(errors, []);
  await context.close();

  const plain = await browser.newPage({ javaScriptEnabled: false });
  await plain.route("**/*", serve);
  await plain.goto(origin + "/zh/");
  assert.equal(await plain.locator(".favorite:visible").count(), 0);
  await plain.locator(".tile").first().click();
  assert(await plain.locator(".download").getAttribute("href"));
  await plain.close();
}
(async () => {
  const browser = await chromium.launch({channel:"chrome"});
  try { await check(browser); console.log("PASS gallery browser checks"); }
  finally { await browser.close(); }
})();
