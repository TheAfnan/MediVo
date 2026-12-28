// Check the private preview entry point with a disposable Codespaces fixture.
import assert from "node:assert/strict";
import { chromium } from "playwright";
const root = "http://127.0.0.1:3000";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
try {
  const page = await browser.newPage();
  await page.goto(root);
  await page.locator(".phAnswer").waitFor();
  assert.equal(page.url(), root + "/phone");
  assert.match(await page.locator(".phIdentity").innerText(), /Meera Sharma/);
  await page.locator(".phAudio").click();
  await page.locator('[data-key="2"]').click();
  await page.locator('[data-stage="visits"]').waitFor();
  assert.equal(await page.locator(".phList button").count(), 2);
  await page.locator(".phEnd").click();
  await page.locator(".phBack").click();
  await page.locator(".phoneLink").waitFor();
  const login = (origin,patient) => page.request.post(root + "/api/demo/start",{
    headers:{"x-medivo":"1", origin},data:{patient}
  });
  const allowed = "https://medivo-preview-ci-3000.app.github.dev";
  assert.equal((await login(allowed,"MV-1042")).status(),200);
  assert.equal((await login(allowed,"MV-2086")).status(),410);
  assert.equal((await login("https://other-3000.app.github.dev","MV-1042")).status(),403);
  console.log("PASS isolated preview origin, Meera entry, handset and dashboard");
} finally {
  await browser.close();
}
