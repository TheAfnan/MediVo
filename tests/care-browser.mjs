// Browser-only saved visits and comparisons. Never submit an external booking.
import { chromium } from "playwright";
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";
const base = process.env.PORTAL_URL;
if (!base) throw Error("Set PORTAL_URL");
const b = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
const p = await b.newPage({
  viewport: { width: 1260, height: 900 },
  ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
  permissions: ["clipboard-read", "clipboard-write"],
});
p.setDefaultTimeout(16000);
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("response", (r) => {
  if (r.status() >= 400 && r.url().includes("/api/"))
    errors.push(r.status() + " " + r.url());
});
const row = (id) => p.locator('.careRow[data-id="' + id + '"]');
const button = (name) => p.getByRole("button", { name, exact: true });
const tab = (key) => p.locator('[data-tab="' + key + '"]').click();
const count = async (n) => {
  await p.waitForFunction(
    (n) => document.querySelectorAll(".careRow").length === n,
    n,
  );
};
const check = async (tag) => {
  assert.ok(
    await p.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );
  if (process.env.SHOTS)
    await p.screenshot({ path: process.env.SHOTS + "/" + tag + ".png" });
};
try {
  await p.goto(base, { timeout: 90000 });
  await count(8);
  const records = () =>
    p.evaluate(async () => {
      const response = await fetch("/api/me", {
        headers: { "x-medivo": "1" },
        cache: "no-store",
      });
      if (!response.ok)
        throw new Error("visit check failed " + response.status);
      return (await response.json()).visits;
    });
  const before = await records();
  assert.equal(await p.locator(".careHeading h2 span").textContent(), "102");
  const search = p.locator(".careSearch input");
  await search.fill("eye test");
  await count(7);
  await p
    .getByRole("combobox", { name: "Locality", exact: true })
    .selectOption("Gomti Nagar");
  await count(2);
  await button("Reset").click();
  await p.getByLabel("Choose city").selectOption("New Delhi");
  assert.ok(await row("aiims").isVisible());
  await p.getByLabel("Choose city").selectOption("Lucknow");
  await p.getByLabel("Confirmed eye tests", { exact: true }).check();
  await count(7);
  await row("lko-kgmu").locator(".careSave").click();
  for (const id of ["lko-kgmu", "lko-aliganj", "lko-sam"])
    await row(id).locator("input").check();
  assert.equal(await p.locator(".careRow input:disabled").count(), 4);
  await p.locator(".compareDock button").first().click();
  assert.equal(await p.locator(".careComparison section").count(), 3);
  await check("compare");
  await p.getByRole("button", { name: "Remove KGMU", exact: true }).click();
  await p.setViewportSize({ width: 390, height: 844 });
  await check("compare390");
  await p.locator(".careComparison .careLink").first().click();
  const actions = p.locator(".detailActions");
  await actions.waitFor();
  assert.match(await p.locator(".careSummary").innerText(), /Aliganj/);
  assert.match(
    await actions.locator("a").getAttribute("href"),
    /^https:\/\/www.google.com\/maps\/dir\//,
  );
  assert.match(
    await p.locator(".portalButton").getAttribute("href"),
    /^https:\/\/www.eyeqindia.com\//,
  );
  await actions.getByText("Copy details").click();
  const copied = await p.evaluate(() => navigator.clipboard.readText());
  assert.ok(copied.includes("Aliganj") && !copied.includes("Meera"));
  await actions.getByText("Plan visit").click();
  const form = p.locator(".planForm");
  const at = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
  await form.locator("[type=date]").fill(at);
  await form.locator("[type=time]").fill("10:15");
  await form.locator("select").selectOption("120");
  await check("plan390");
  await button("Save plan").click();
  await p.locator(".planView summary").click();
  await p.locator(".planView input").first().check();
  await p.locator(".assistant .voiceHeader button[aria-label=Close]").click();
  await p.reload({ timeout: 90000 });
  await count(8);
  await tab("saved");
  await count(1);
  assert.ok(await row("lko-kgmu").isVisible());
  await tab("plans");
  await count(1);
  assert.ok(await row("lko-aliganj").isVisible());
  assert.match(await p.locator(".planView summary").innerText(), /1\/3/);
  await check("itinerary");
  const download = p.waitForEvent("download");
  await button("Add to calendar").click();
  const file = await download,
    raw = await readFile(await file.path(), "utf8");
  assert.ok(file.suggestedFilename().endsWith(".ics"));
  assert.ok(raw.includes("DTSTART:" + at.replaceAll("-", "") + "T044500Z"));
  assert.ok(
    raw.includes("TRIGGER:-PT120M") &&
      raw.includes("STATUS:TENTATIVE") &&
      !raw.includes("Meera"),
  );
  assert.ok(raw.split("\r\n").every((line) => Buffer.byteLength(line) <= 75));
  await button("Edit").click();
  await form.locator("[type=time]").fill("12:30");
  await button("Save plan").click();
  assert.match(await p.locator(".planView").innerText(), /12:30/);
  await button("Remove").click();
  await button("Remove plan from Medivo").click();
  await count(0);
  await tab("demo");
  await p.locator(".visit").first().click();
  await p.getByText("Appointment details", { exact: true }).waitFor();
  await p.keyboard.press("Escape");
  await tab("find");
  await p.locator(".careRow").first().waitFor();
  await p.evaluate(() => localStorage.setItem("mv-language", "hi"));
  await p.reload();
  await count(8);
  await search.fill("अलीगंज");
  await row("lko-aliganj").waitFor();
  await p.setViewportSize({ width: 320, height: 900 });
  await check("hindi320");
  assert.match(await p.locator(".careHero").innerText(), /लखनऊ/);
  await p.setViewportSize({ width: 1024, height: 900 });
  await check("hindi1024");
  assert.deepEqual(await records(), before);
  assert.deepEqual(errors, []);
  console.log(
    "PASS real directory, filters, save, compare, official links, Maps target, copy, checklist, ICS in IST, edit, remove, Hindi, demo isolated",
  );
} catch (e) {
  console.log((await p.locator("body").innerText()).slice(-500));
  throw e;
} finally {
  await b.close();
}
