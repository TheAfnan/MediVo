// Signed-in practice entry never uses carrier credentials.
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { login, root } from "./phone-fixture.mjs";

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const patient = await login("MV-1042");
const errors = [];
const me = async () => (await patient.get("/api/me")).json();
const before = (await me()).visits;
const page = await browser.newPage({
  storageState: await patient.storageState(),
  timezoneId: "Asia/Kolkata",
  reducedMotion: "reduce",
});
page.setDefaultTimeout(60000);
page.on("pageerror", (err) => errors.push(err.message));
const find = (s) => page.locator(s);
const stage = (s) =>
  find('.phPanel[data-stage="' + s + '"][aria-busy="false"]').waitFor();
const press = async (key, next) => {
  await find('.phPad [data-key="' + key + '"]').click();
  await stage(next);
};
const capture = async (name) => {
  await page.evaluate(() => document.fonts.ready);
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  );
  await page.screenshot({
    path: ".release/line-" + name + ".png",
    fullPage: true,
  });
};
try {
  await page.goto(root + "/line");
  await stage("idle");
  await capture("home");
  await find(".phAudio").click();
  for (const [lang, title, width] of [
    ["1", "अपनी मुलाकातें", 390],
    ["2", "Check appointments", 1366],
    ["3", "अपॉइंटमेंट चेक करें", 360],
  ]) {
    await page.setViewportSize({ width, height: 860 });
    await find(".phCallAction").click();
    await stage("language");
    await press(lang, "welcome");
    await press("5", "services");
    await press("1", "guide");
    assert.match(await find(".phDetail").innerText(), /Malviya|मालवीय/);
    await press("*", "services");
    await press("*", "welcome");
    await press("1", "member");
    assert.equal(await find("[data-practice]").innerText(), "1042");
    await page.keyboard.press("9");
    await page.keyboard.press("*");
    await page.keyboard.type("1042");
    await stage("pin");
    const pin = await find("[data-practice]").innerText();
    assert.match(pin, /^[0-9]{6}$/);
    if (width < 500) {
      for (const d of pin)
        await find(".linePad button").filter({ hasText: d }).click();
    } else await page.keyboard.type(pin);
    await stage("menu");
    assert.equal(await find("[data-practice]").count(), 0);
    assert.ok((await find(".phList").innerText()).includes(title));
    await capture("menu-" + lang);
    await press("2", "visits");
    assert.equal(await find(".phList button").count(), 2);
    if (process.env.PHONE_AUDIO === "1") {
      const response = page.waitForResponse((r) =>
        r.url().endsWith("/api/phone/speak"),
      );
      await find(".phAudio").click();
      const r = await response;
      assert.equal(r.status(), 200);
      const data = await r.body();
      assert.equal(data.subarray(0, 4).toString(), "RIFF");
      assert.ok(data.length > 20000);
      await find(".phAudio")
        .filter({ hasText: /Speaking|बोल रहे/ })
        .waitFor();
      await find(".phAudio").click();
    }
    await find(".phEnd").click();
    await stage("idle");
  }
  await find(".phBack").click();
  await find(".lineLink").click();
  await stage("idle");
  assert.deepEqual((await me()).visits, before);
  assert.deepEqual(errors, []);
  console.log(
    "PASS line preview, three languages, practice ID and PIN, public directions, private visits and mobile",
  );
} finally {
  await browser.close();
  await patient.dispose();
}
