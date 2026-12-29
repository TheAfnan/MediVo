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
    assert.equal(await branch.count(), 120);
    assert.equal(
      await p
        .locator(".directoryFilters select")
        .first()
        .locator("option")
        .count(),
      16,
    );
    const cities = p.getByRole("combobox", { name: "City", exact: true });
    await cities.selectOption("Lucknow");
    assert.equal(await branch.count(), 102);
    await p.getByLabel("Confirmed eye test services only").check();
    assert.equal(await branch.count(), 7);
    await screen("lucknow");
    await p.getByLabel("Area", { exact: true }).selectOption("Gomti Nagar");
    assert.equal(await branch.count(), 2);
    await p.getByLabel("Area", { exact: true }).selectOption("");
    await p.getByLabel("Hospital type", { exact: true }).selectOption("public");
    assert.equal(await branch.count(), 1);
    await branch.first().click();
    await p.locator(".careSummary").waitFor();
    assert.match(await p.locator(".careSummary").innerText(), /Refraction/);
    assert.match(
      await p.locator(".bookingOption").innerText(),
      /Uttar Pradesh/,
    );
    await screen("kgmu");
    await p.getByRole("button", { name: "All hospitals", exact: true }).click();
    await cities.selectOption("Lucknow");
    await p.getByLabel("Hospital or locality").fill("Aliganj");
    await branch.filter({ hasText: "Eye-Q Aliganj" }).click();
    await p.locator(".careSummary").waitFor();
    assert.equal(
      await p.locator(".portalButton").getAttribute("href"),
      "https://www.eyeqindia.com/book-an-appointment/",
    );
    await p.getByRole("button", { name: "All hospitals", exact: true }).click();
    await cities.selectOption("Lucknow");
    await p.getByLabel("Hospital or locality").fill("Fatima");
    await branch.first().click();
    await p.locator(".careSummary").waitFor();
    assert.match(
      await p.locator(".careSummary").innerText(),
      /Insurer directory/,
    );
    assert.equal(await p.locator(".portalButton").count(), 0);
    await p.getByRole("button", { name: "All hospitals", exact: true }).click();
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
    const portal = p.locator(".portalButton");
    assert.equal(
      await portal.getAttribute("href"),
      "https://www.centreforsight.net/eye-hospitals-in-india/jaipur/jaipur-malviya-nagar",
    );
    assert.match(
      await p.locator(".bookingOption").innerText(),
      /Wait for the centre/,
    );
    assert.equal(await p.locator(".opdForm").count(), 0);
    assert.equal(
      await p.locator(".facilityNumber").getAttribute("href"),
      "tel:18001200477",
    );
    await p.getByRole("button", { name: "All hospitals", exact: true }).click();
    await p.locator(".hoursToggle input").check();
    assert.equal(await branch.count(), 11);
    const back = p.getByRole("button", { name: "All hospitals", exact: true });
    await branch.filter({ hasText: "SSKM" }).click();
    await p.locator(".unpublished").waitFor();
    assert.match(await p.locator(".opdWeek").innerText(), /9:00 am.*2:00 pm/);
    assert.equal(await p.locator(".opdForm").count(), 0);
    await back.click();
    await p.getByLabel("Hospital or locality").fill("Goa");
    await branch.filter({ hasText: "Ayurveda" }).click();
    await p.locator(".tokenHours").waitFor();
    assert.equal(await portal.count(), 0);
    assert.equal(await p.locator(".counterOnly").count(), 1);
    const visit = p.locator(".opdForm input[type=date]");
    const arrival = p.locator(".opdForm input[type=time]");
    const y = parseInt(await visit.getAttribute("min"), 10) + 1;
    const futureMonday = new Date(Date.UTC(y, 0, 4));
    futureMonday.setUTCDate(
      futureMonday.getUTCDate() + ((8 - futureMonday.getUTCDay()) % 7),
    );
    await visit.fill(futureMonday.toISOString().slice(0, 10));
    await arrival.fill("12:15");
    await p.locator(".checkArrival").click();
    await p.locator(".arrivalReport.token_cutoff").waitFor();
    assert.match(await p.locator(".arrivalReport").innerText(), /2:30 pm/);
    await screen("tokens");
    await arrival.fill("15:00");
    await p.locator(".checkArrival").click();
    await p.locator(".arrivalReport.within").waitFor();
    assert.match(await p.locator(".arrivalReport").innerText(), /90 min/);
    await back.click();
    await p
      .getByRole("combobox", { name: "City", exact: true })
      .selectOption("Chandigarh");
    await branch.filter({ hasText: "GMCH" }).click();
    await portal.waitFor();
    assert.equal(
      await portal.getAttribute("href"),
      "https://ors.gov.in/orsportal/selectAppointment",
    );
    assert.match(await p.locator(".bookingOption").innerText(), /Chandigarh/);
    await portal.scrollIntoViewIfNeeded();
    await screen("portal");
    const summer = new Date(Date.UTC(y, 5, 1));
    summer.setUTCDate(1 + ((8 - summer.getUTCDay()) % 7));
    await visit.fill(summer.toISOString().slice(0, 10));
    await p.locator(".seasonHours").waitFor();
    assert.match(await p.locator(".opdWeek").innerText(), /7:00 am.*10:00 am/);
    await arrival.fill("10:00");
    await p.locator(".checkArrival").click();
    await p.locator(".arrivalReport.late").waitFor();
    await screen("summer");
    await back.click();
    await p.locator(".hoursToggle input").check();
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
      "filters, sources, partial roster, token cutoff, split shifts, summer timing, next opening, trace",
    );
    await p.close();
  }
  assert.deepEqual(errors, []);
} finally {
  await b.close();
}
