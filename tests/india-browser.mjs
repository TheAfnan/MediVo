// Run with "node tests/india-browser.mjs". All requests stay in Playwright.
import { chromium } from "playwright";
import { randomBytes, createHmac } from "node:crypto";
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";
import AxeBuilder from "@axe-core/playwright";
const origin = "https://trial.example.org";
const key = randomBytes(32).toString("base64");
const tag = (text) => createHmac("sha256", key).update(text).digest("hex");
const html = (await readFile("server/india.html", "utf-8")).replace(
  "{key_check}",
  tag("check|" + origin),
);
const js = await readFile("server/india.js", "utf-8");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
try {
  for (const width of [1320, 375]) {
    const context = await browser.newContext({
      viewport: { width, height: 875 },
    });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));
    await page.route("**/*", (r) => {
      const url = r.request().url();
      if (url === origin + "/")
        return r.fulfill({ body: html, contentType: "text/html" });
      if (url === origin + "/india.js")
        return r.fulfill({ body: js, contentType: "text/javascript" });
      errors.push("Unexpected network request");
      return r.abort();
    });
    await page.goto(origin);
    const check = async () => {
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        true,
      );
      const a11y = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      assert.deepEqual(
        a11y.violations.map((v) => v.id),
        [],
      );
    };
    await check();
    if (process.env.TRIAL_SCREENSHOTS)
      await page.screenshot({
        path: process.env.TRIAL_SCREENSHOTS + "/india" + width + ".png",
        fullPage: true,
      });
    await page.fill("#sid", "demo_sid");
    await page.fill("#to", "08000000001");
    await page.fill("#from", "+91 90000 00001");
    await page.fill("#secret", "wrong key");
    await page.click("button[type=submit]");
    await page.waitForSelector("#error:not(:empty)");
    assert.equal(await page.isVisible("#result"), false);
    await page.fill("#secret", key);
    await page.click("button[type=submit]");
    await page.waitForSelector("#result");
    assert.equal(
      await page.inputValue("#url"),
      origin +
        "/voice/incoming/" +
        tag("exotel|demo_sid|8000000001|9000000001"),
    );
    assert.equal(await page.inputValue("#secret"), "");
    assert.equal(await page.isVisible("#pin"), false);
    await page.click("#show");
    assert.equal(
      await page.innerText("#pin"),
      String(parseInt(tag("demo|1042").slice(0, 8), 16) % 1000000).padStart(
        6,
        "0",
      ),
    );
    await check();
    await page.click("#clear");
    assert.equal(await page.inputValue("#url"), "");
    assert.equal(await page.textContent("#pin"), "");
    assert.deepEqual(errors, []);
    console.log(
      "PASS India trial URL, PIN, private fields, accessibility and layout",
      width,
    );
    await context.close();
  }
} finally {
  await browser.close();
}
