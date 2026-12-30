// Exercise all provider links without opening a booking form or placing a call.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const rows = JSON.parse(
  readFileSync(
    new URL("../server/regional_branches.json", import.meta.url),
    "utf8",
  ),
);
const base = process.env.PORTAL_URL;
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const clock = (s) => {
  const [h, m] = s.split(":");
  return (+h % 12 || 12) + ":" + m + (+h < 12 ? " am" : " pm");
};
try {
  const page = await browser.newPage({
    viewport: { width: 360, height: 780 },
    ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400 && r.url().includes("/api/"))
      errors.push(r.url() + " " + r.status());
  });
  page.setDefaultTimeout(22000);
  await page.goto(base, { timeout: 95000 });
  await page.locator(".facilityLaunch").click();
  const finder = page.locator(".hospitalPanel");
  await finder.waitFor();
  const city = finder.getByLabel("City", { exact: true });
  const area = finder.getByLabel("Area", { exact: true });
  const back = finder.getByRole("button", {
    name: "All hospitals",
    exact: true,
  });
  for (const r of rows) {
    console.log(r.id);
    await city.selectOption(r.city);
    await area.selectOption(r.area[0]);
    const branch = finder.locator(".branch").filter({ hasText: r.name });
    assert.equal(await branch.count(), 1, r.name);
    await branch.click();
    await finder.locator(".careSummary").waitFor();
    assert.equal(await finder.locator("h3").innerText(), r.name);
    const timing = await finder.locator(".opdBlock").innerText();
    assert.ok(
      timing.includes(
        {
          opd: "OPD hours",
          clinic: "Branch hours",
          registration: "OPD registration",
          confirm: "Call for OPD hours",
        }[r.scope],
      ),
      timing,
    );
    for (const key of ["weekdays", "saturday", "sunday", "undated"])
      if (r[key])
        assert.ok(timing.includes(r[key].map(clock).join(" – ")), timing);
    if (r.until_last_patient)
      assert.match(timing, /8:30 am.*Until the last patient/);
    assert.equal(await finder.locator(".opdForm").count(), +!!r.weekdays);
    const channel = await finder.locator(".bookingOption h4").innerText();
    assert.equal(
      channel,
      {
        enquiry: "Contact the hospital",
        call: "Book by phone",
        request: "Request an appointment",
      }[r.route],
    );
    assert.equal(
      await finder.locator(".portalButton").getAttribute("href"),
      new URL(r.url).href,
    );
    const phone = finder.locator(".facilityNumber");
    if (r.phone)
      assert.equal(
        await phone.getAttribute("href"),
        "tel:" + r.phone.replaceAll(" ", ""),
      );
    else assert.equal(await phone.count(), 0);
    const sources = await finder
      .locator(".hospitalSources a")
      .evaluateAll((v) => v.map((a) => a.href));
    assert.ok(sources.includes(new URL(r.source).href));
    assert.equal(
      await finder.evaluate((el) => el.scrollWidth > el.clientWidth + 1),
      false,
      r.id,
    );
    await back.click();
  }
  assert.deepEqual(errors, []);
  console.log(
    "PASS",
    rows.length,
    "mobile branch details, correct scheduling labels, hours, telephone, evidence and provider destinations",
    new Set(rows.map((r) => r.city)).size,
    "cities",
  );
} finally {
  await browser.close();
}
