// Uses disposable test database only, started by tests/release_browser.sh.
import fs from "node:fs";
import { chromium, request } from "playwright";
import assert from "node:assert/strict";
const root = "http://127.0.0.1:3101";
const headers = { origin: root, "x-medivo": "1" };
const errors = [];
const readPin = (name) =>
  fs.readFileSync(".test-browser/" + name + "-pin.txt", "utf8").trim();
const login = async (code) => {
  const operator = await request.newContext({
    baseURL: root,
    extraHTTPHeaders: headers,
  });
  const patient = await request.newContext({
    baseURL: root,
    extraHTTPHeaders: headers,
  });
  assert.ok(
    (
      await operator.post("/api/inbox/unlock", {
        data: { pin: readPin("inbox") },
      })
    ).ok(),
  );
  assert.ok(
    (await patient.post("/api/code", { data: { patient: code } })).ok(),
  );
  const row = (await (await operator.get("/api/inbox")).json()).find(
    (v) => v.patient === code,
  );
  assert.ok(
    (await patient.post("/api/verify", { data: { code: row.code } })).ok(),
  );
  await operator.post("/api/inbox/lock", { data: {} });
  return patient;
};
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const patient = await login("MV-3010");
const visits = async () => {
  const r = await patient.get("/api/me");
  assert.equal(r.status(), 200);
  return (await r.json()).visits.filter((v) => v.state === "confirmed");
};
const page = await browser.newPage({
  storageState: await patient.storageState(),
  viewport: { width: 1366, height: 900 },
  timezoneId: "Asia/Kolkata",
  reducedMotion: "reduce",
});
page.on("pageerror", (e) => errors.push(e.message));
page.setDefaultTimeout(45000);
const by = (s) => page.locator(s);
const stage = (s) =>
  by('.phPanel[data-stage="' + s + '"][aria-busy="false"]').waitFor();
async function press(digits, expect) {
  for (const k of digits) {
    const wait = page.waitForResponse((r) =>
      r.url().endsWith("/api/phone/key"),
    );
    await by('.phPad [data-key="' + k + '"]').click();
    const response = await wait;
    assert.equal(response.status(), 200);
    await stage((await response.json()).stage);
  }
  await stage(expect);
}
const checkWidth = async () =>
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
const capture = async (label) => {
  await page.evaluate(() => document.fonts.ready);
  await checkWidth();
  await page.screenshot({
    path: ".release/phone-" + label + ".png",
    fullPage: true,
  });
};
try {
  await page.goto(root + "/phone");
  await stage("idle");
  await capture("desktop");
  if (process.env.PHONE_AUDIO === "1") {
    const recordings = [];
    for (const k of ["call", "8", "9", "8", "8"]) {
      const wait = page.waitForResponse((r) =>
        r.url().endsWith("/api/phone/speak"),
      );
      if (k === "call") await by(".phAnswer").click();
      else await by('.phPad [data-key="' + k + '"]').click();
      const r = await wait;
      assert.equal(r.status(), 200);
      const wav = await r.body();
      assert.equal(wav.subarray(0, 4).toString(), "RIFF");
      assert.ok(wav.length > 20000);
      recordings.push(wav);
      await by(".phAudio")
        .filter({ hasText: /Speaking|बोल रहे/ })
        .waitFor();
    }
    assert.ok(recordings[1].equals(recordings[2]), "9 repeats the same prompt");
    assert.ok(!recordings[1].equals(recordings[3]), "distinct Hinglish prompt");
    assert.ok(recordings[0].equals(recordings[4]), "English selected again");
    await by(".phAudio").click();
  } else {
    await by(".phAudio").click();
    await by(".phAnswer").click();
  }
  await stage("menu");
  assert.deepEqual(await visits(), []);
  await page.keyboard.press("#");
  await by(".phWarning").waitFor();
  await page.keyboard.press("1");
  await stage("services");
  await press("471", "slots");
  await press("1", "confirm");
  assert.deepEqual(await visits(), []);
  await capture("confirm");
  await press("#", "saved");
  const first = await visits();
  assert.equal(first.length, 1);
  assert.equal(first[0].service, "dental");
  await press("*21", "guide");
  assert.match(await by(".phDetail").innerText(), /Bani Park/);
  await press("**8", "menu");
  assert.equal(await page.locator("html").getAttribute("lang"), "hi-IN");
  await page.setViewportSize({ width: 390, height: 844 });
  await capture("mobile-hi");
  await press("3121", "confirm");
  assert.deepEqual(await visits(), first);
  await checkWidth();
  await press("#", "saved");
  const moved = await visits();
  assert.equal(moved.length, 1);
  assert.notEqual(moved[0].starts, first[0].starts);
  await press("*41", "confirm");
  await by(".phEnd").click();
  await stage("idle");
  assert.deepEqual(await visits(), moved);
  await by(".phCallAction").click();
  await stage("menu");
  await press("8", "menu");
  assert.match(await by(".phKicker").innerText(), /Hinglish/i);
  assert.match(await by(".phList").innerText(), /अपॉइंटमेंट/);
  await press("41#", "saved");
  assert.deepEqual(await visits(), []);
  await press("*0#", "staff");
  await page.keyboard.press("Escape");
  await stage("idle");
  await by(".phBack").click();
  await by(".phoneLink").click();
  await stage("idle");
  assert.deepEqual(errors, []);
  console.log(
    "PASS keypad navigation, consent, persistent appointment lifecycle, staff, Hindi, mobile and dashboard",
  );
} finally {
  await browser.close();
  await patient.dispose();
}
