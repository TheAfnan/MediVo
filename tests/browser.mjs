import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
const base = "http://127.0.0.1:3101";
const pin = fs.readFileSync(".test-browser/inbox-pin.txt", "utf8").trim();
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: ["--no-sandbox"],
});
const failures = [];
const results = [];
function report(msg) {
  console.log("PASS", msg);
  results.push(msg);
}
const page = async (w, h) => {
  const ctx = await browser.newContext({
    viewport: { width: w, height: h },
    timezoneId: "Asia/Kolkata",
    reducedMotion: "reduce",
  });
  const p = await ctx.newPage();
  p.setDefaultTimeout(25000);
  p.on("pageerror", (e) => failures.push(e.message));
  await p.goto(base);
  await p.locator("#patient").waitFor();
  return p;
};
const picture = async (p, name) => {
  await p.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images, (i) => i.decode()));
  });
  await p.screenshot({ path: "evidence/" + name + ".png", fullPage: true });
};
const checkWidth = async (p) => {
  for (const w of [320, 360, 390, 420, 540, 768, 900, 1024, 1280, 1440]) {
    await p.setViewportSize({ width: w, height: 860 });
    const spill = await p.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert.ok(spill <= 0, "Horizontal overflow at " + w + " px");
  }
};
const audit = async (p, name) => {
  const { violations } = await new AxeBuilder({ page: p })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  for (const v of violations)
    failures.push([name, v.id, ...v.nodes.map((n) => n.target.join(" "))]);
  if (!violations.length) report("Automated WCAG A/AA scan on " + name);
};
try {
  const a = await page(1440, 900);
  await picture(a, "sign-in");
  await audit(a, "Sign in");
  await a.keyboard.press("Tab");
  assert.ok(
    await a.locator("select").evaluate((e) => e === document.activeElement),
  );
  await a.keyboard.press("Tab");
  await a.keyboard.press("Enter");
  await a.locator("dialog").waitFor();
  await a.keyboard.press("Escape");
  await a.locator("dialog").waitFor({ state: "detached" });
  report("Keyboard focus, help and Escape");
  await a.locator(".primary").click();
  await a.getByRole("alert").waitFor();
  await a.locator("#patient").fill("MV-9999");
  await a.keyboard.press("Enter");
  await a.getByText(/couldn’t find/).waitFor();
  await a.locator(".profile").first().focus();
  await a.keyboard.press("Enter");
  assert.equal(await a.locator("#patient").inputValue(), "MV-1042");
  await a.keyboard.press("Enter");
  await a.locator("#code").waitFor();
  await picture(a, "verification");
  await audit(a, "Verification");
  await a.locator(".inboxCallout button").click();
  await a.locator("#inlinePin").fill(pin);
  await a.locator("dialog .primary").click();
  await a.locator("dialog").waitFor({ state: "detached" });
  assert.equal(a.context().pages().length, 1);
  const operator = await a.context().newPage();
  await operator.goto(base + "/inbox");
  await operator.locator("#pin").fill(pin);
  await operator.locator("button.primary").click();
  const letter = async (id) => {
    const row = operator
      .locator(".letter")
      .filter({ hasText: id })
      .locator("output");
    await row.waitFor();
    return await row.innerText();
  };
  const first = await letter("MV-1042");
  assert.equal(first.length, 6);
  assert.equal(await a.locator("#code").inputValue(), first);
  await a.locator("#code").fill(first === "999999" ? "888888" : "999999");
  await a.keyboard.press("Enter");
  await a.getByRole("alert").waitFor();
  await a.locator("#code").fill(first);
  await a.keyboard.press("Enter");
  await a.locator(".visit").first().waitFor();
  assert.equal(await a.locator(".visit").count(), 2);
  assert.match(await a.locator(".appointments").innerText(), /9:30 AM/);
  assert.match(await a.locator(".appointments").innerText(), /12:15 PM/);
  report("Bad ID, incorrect code, protected code inbox and keyboard login");
  await picture(a, "dashboard");
  await audit(a, "Dashboard");
  await a.locator(".visit").first().click();
  await a.getByText(/10:00 AM/).waitFor();
  await picture(a, "appointment");
  await audit(a, "Details");
  await a.keyboard.press("Escape");
  await a.locator(".switch button").last().click();
  assert.equal(await a.locator(".visit").count(), 1);
  await a.locator(".activity .textLink").click();
  assert.equal(await a.locator("dialog .events button").count(), 3);
  await a.locator("dialog .events button").last().click();
  await a.locator("dialog .detailHead").waitFor();
  await a.keyboard.press("Escape");
  await a.reload();
  await a.locator(".visit").first().waitFor();
  assert.equal(await a.locator(".visit").count(), 2);
  report("Appointment details, past visits, history and refresh");
  const b = await page(360, 800);
  await picture(b, "mobile-login");
  await b.locator("select").selectOption("hi");
  await picture(b, "hindi-login");
  await checkWidth(b);
  await b.setViewportSize({ width: 360, height: 800 });
  await b.locator(".profile").filter({ hasText: "MV-2086" }).click();
  await b.locator(".primary").click();
  await b.locator("#code").waitFor();
  await operator.locator(".mailControls button").first().click();
  await b.locator("#code").fill(await letter("MV-2086"));
  await b.locator(".primary").click();
  await b.locator(".visit").first().waitFor();
  assert.equal(await b.locator(".visit").count(), 1);
  assert.ok((await b.locator(".visit").innerText()).includes("10:45"));
  await picture(b, "hindi-dashboard");
  await audit(b, "Hindi dashboard");
  await b.locator(".switch button").last().click();
  await b.locator(".noVisits").waitFor();
  assert.ok(!(await b.locator("body").innerText()).includes("Meera"));
  const fetchApi = async (p, path) =>
    p.evaluate(async (path) => {
      const r = await fetch("/api/" + path, { headers: { "x-medivo": "1" } });
      return { status: r.status, body: await r.json() };
    }, path);
  const firstVisit = (await fetchApi(a, "me")).body.visits[0].id;
  assert.equal((await fetchApi(b, "visits/" + firstVisit)).status, 404);
  assert.equal((await fetchApi(b, "inbox")).status, 401);
  assert.equal((await fetchApi(a, "me")).body.patient.code, "MV-1042");
  report(
    "Two isolated patients, cross-account denial, restricted operator route and empty history",
  );
  await a.setViewportSize({ width: 360, height: 800 });
  await picture(a, "mobile-dashboard");
  await checkWidth(a);
  await a.locator("select").selectOption("hi");
  await checkWidth(a);
  await picture(a, "hindi-desktop");
  await a.locator("select").selectOption("en");
  report("English and Hindi dashboard viewport sweep from 320 to 1440 px");
  await a.context().setOffline(true);
  await a.locator(".center h2").waitFor();
  assert.ok(!(await a.locator("body").innerText()).includes("Meera"));
  await a.context().setOffline(false);
  await a.locator(".primary").click();
  await a.locator(".visit").first().waitFor();
  report("Offline screen hides private visits and recovers after retry");
  await operator.locator(".center .primary").click();
  await operator.locator(".mailControls button").last().click();
  await operator.locator("#pin").waitFor();
  await a.locator(".userToggle").click();
  await a.locator(".menu button").click();
  await a.locator("#patient").waitFor();
  assert.equal((await fetchApi(a, "me")).status, 401);
  await checkWidth(a);
  assert.equal((await fetchApi(b, "me")).status, 200);
  report("Inbox lock and sign-out preserve the other patient session");
  assert.deepEqual(failures, []);
  fs.writeFileSync(
    "evidence/browser-results.json",
    JSON.stringify({ browser: browser.version(), results }, null, 2),
  );
} finally {
  if (failures.length) console.log(failures);
  await browser.close();
}
