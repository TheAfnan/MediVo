// Use the patient demo only. All calendar writes here would be a test failure.
import { chromium } from "playwright";
import assert from "node:assert/strict";
const base = process.env.PORTAL_URL;
if (!base) throw Error("Set PORTAL_URL");
const b = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const errors = [];
try {
  for (const width of [390, 1280, 320]) {
    const p = await b.newPage({
      viewport: { width, height: 860 },
      ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
    });
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("response", (r) => {
      if (r.status() >= 400 && r.url().includes("/api/"))
        errors.push(r.url() + " " + r.status());
    });
    p.setDefaultTimeout(60000);
    await p.goto(base, { timeout: 85000 });
    const launch = p.locator(".facilityLaunch");
    await launch.waitFor();
    await p.evaluate(() => document.fonts.ready);
    async function screen(label) {
      const excess = await p.evaluate(() =>
        Array.from(
          document.querySelectorAll(
            "html,body,dialog,.hospitalPanel,.branchList",
          ),
        )
          .filter((x) => x.scrollWidth > x.clientWidth + 1)
          .map(
            (x) =>
              x.tagName +
              "." +
              x.className +
              ":" +
              (x.scrollWidth - x.clientWidth),
          ),
      );
      if (process.env.SHOTS)
        await p.screenshot({
          path: process.env.SHOTS + "/" + label + width + ".png",
        });
      assert.deepEqual(excess, []);
    }
    await screen("dash");
    await launch.click();
    await p.locator(".hospitalPanel").waitFor();
    const branch = p.locator(".branch");
    assert.equal(await branch.count(), 9);
    await screen("find");
    await p
      .getByRole("combobox", { name: "City", exact: true })
      .selectOption("Jaipur");
    await p
      .getByRole("combobox", { name: "Care", exact: true })
      .selectOption("Eye care");
    assert.equal(await branch.count(), 2);
    await p.getByLabel("Hospital or locality").fill("Malviya");
    assert.equal(await branch.count(), 1);
    await branch.first().click();
    await p.locator(".unpublished").waitFor();
    assert.equal(await p.locator(".opdForm").count(), 0);
    assert.equal(
      await p.locator(".facilityNumber").getAttribute("href"),
      "tel:18001200477",
    );
    await p.getByRole("button", { name: "All hospitals", exact: true }).click();
    await p.locator(".hoursToggle input").check();
    assert.equal(await branch.count(), 2);
    await branch.filter({ hasText: "Guru Nanak" }).click();
    await p.locator(".opdForm").waitFor();
    const date = p.locator(".opdForm input[type=date]");
    const day = new Date((await date.getAttribute("min")) + "T12:00:00Z");
    day.setUTCDate(day.getUTCDate() + ((6 - day.getUTCDay() + 7) % 7 || 7));
    await date.fill(day.toISOString().slice(0, 10));
    const time = p.locator(".opdForm input[type=time]");
    await time.fill("10:15");
    await p.locator(".checkArrival").click();
    await p.locator(".arrivalReport.within").waitFor();
    assert.match(await p.locator(".arrivalReport").innerText(), /45 min/);
    await screen("plan");
    await time.fill("11:00");
    await p.locator(".checkArrival").click();
    await p.locator(".arrivalReport.late").waitFor();
    assert.match(
      await p.locator(".arrivalReport").innerText(),
      /Next regular window/,
    );
    assert.equal(await p.locator(".hospitalSources a").count(), 2);
    await p.getByRole("button", { name: "View steps" }).click();
    await p.getByText("Hospital sources", { exact: true }).first().waitFor();
    console.log(
      "PASS",
      width,
      "search, source links, unverified time, registration cutoff, next opening, trace",
    );
    await p.close();
  }
  assert.deepEqual(errors, []);
} finally {
  await b.close();
}
