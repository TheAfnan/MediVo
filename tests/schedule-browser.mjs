import fs from "node:fs";
import path from "node:path";
import { chromium, request } from "playwright";
import AxeBuilder from "@axe-core/playwright";
import assert from "node:assert/strict";
const root = "http://127.0.0.1:3101";
const headers = { origin: root, "x-medivo": "1" };
const result = [],
  errors = [];
const readPin = (name) =>
  fs.readFileSync(".test-browser/" + name + "-pin.txt", "utf8").trim();
const proof = (s) => {
  console.log("PASS", s);
  result.push(s);
};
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
const synthetic = path.resolve("tests/fixtures/appointment0.wav");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + synthetic + "%noloop",
  ],
});
let page, patient;
const screen = async (code) => {
  patient = await login(code);
  const ctx = await browser.newContext({
    storageState: await patient.storageState(),
    permissions: ["microphone"],
    viewport: { width: 1366, height: 935 },
    timezoneId: "Asia/Kolkata",
    reducedMotion: "reduce",
  });
  page = await ctx.newPage();
  page.setDefaultTimeout(80000);
  page.on("pageerror", (e) => errors.push(e.message));
  await page.addInitScript(() => {
    window.sounds = [];
    // CDP omits captured Blob bodies. Observe the real fetch input without
    // replacing the response or modifying the audio sent to the server.
    const send = window.fetch;
    window.fetch = async function (url, options) {
      if (
        window.expectedWav &&
        String(url).includes("/voice/transcribe") &&
        options?.body instanceof Blob
      ) {
        const samples = new Uint8Array(await options.body.arrayBuffer());
        window.preserved =
          samples.length === window.expectedWav.length &&
          samples.every((v, i) => v === window.expectedWav.charCodeAt(i));
        window.expectedWav = null;
      }
      return send.apply(this, arguments);
    };
    const original = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      window.sounds.push(this.buffer.duration);
      return original.apply(this, args);
    };
  });
  await page.goto(root);
  await page.locator(".voiceLaunch").waitFor();
};
const el = (s) => page.locator(s);
const snap = async (name) => {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "evidence/phase4-" + name + ".png" });
};
const turn = async (fn) => {
  const waiting = page.waitForResponse((r) => r.url().endsWith("/voice/turn"), {
    timeout: 95000,
  });
  await fn();
  const r = await waiting;
  assert.equal(r.status(), 200);
  const d = await r.json();
  if (d?.message)
    await el(".answered p").filter({ hasText: d.message }).waitFor();
  return d;
};
const enter = async (text) => {
  await el("#caption").fill(text);
  return turn(() => el(".send").click());
};
const count = async () =>
  (await (await patient.get("/api/me")).json()).visits.filter(
    (v) => v.state === "confirmed",
  );
const loadAudio = async (i) => {
  await page.evaluate(
    (expected) => {
      window.expectedWav = atob(expected);
      window.preserved = false;
    },
    fs
      .readFileSync("tests/fixtures/appointment" + i + ".wav")
      .toString("base64"),
  );
  const r = page.waitForResponse((r) => r.url().includes("/transcribe"), {
    timeout: 120000,
  });
  await el("input[type=file]").setInputFiles(
    "tests/fixtures/appointment" + i + ".wav",
  );
  const uploaded = await r;
  assert.equal(
    await page.evaluate(() => window.preserved),
    true,
    "Preserve 16 kHz PCM input exactly",
  );
  const cap = await uploaded.json();
  console.log("Caption", i, cap);
  await page.waitForFunction(
    (s) => document.querySelector("#caption")?.value === s,
    cap.text,
  );
  return turn(() => el(".send").click());
};
const audit = async (name) => {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  for (const v of violations) {
    console.log("AXE", name, v.id, v.nodes.map((n) => n.target).slice(0, 5));
    errors.push(name + " " + v.id);
  }
  if (!violations.length) proof("Automated accessibility scan on " + name);
};
const width = async (w) => {
  await page.setViewportSize({ width: w, height: w > 700 ? 940 : 843 });
  const measure = await page.evaluate(() =>
    Array.from(
      document.querySelectorAll("html,dialog[open],.scheduleBox,.voiceGrid"),
    ).map((e) => [e.clientWidth, e.scrollWidth]),
  );
  assert.ok(
    measure.every((pair) => pair[0] + 1 >= pair[1]),
    w + " " + JSON.stringify(measure),
  );
};
const mute = async () => {
  if (
    (await el(".voiceActions [aria-pressed]").getAttribute("aria-pressed")) ===
    "true"
  )
    await el(".voiceActions [aria-pressed]").click();
};
const close = async () => el(".voiceActions button").last().click();
try {
  await screen("MV-3010");
  await snap("dashboard");
  await el(".voiceLaunch").click();
  await el(".record:enabled").click();
  await el(".hot").waitFor();
  const response = page.waitForResponse(
    (r) => r.url().includes("/transcribe"),
    { timeout: 120000 },
  );
  await page.waitForTimeout((fs.statSync(synthetic).size - 44) / 32 + 320);
  await el(".record").click();
  const cap = await (await response).json();
  console.log("Recorded", cap);
  await page.waitForFunction(
    () => document.querySelector("#caption")?.value?.length,
  );
  let d = await turn(() => el(".send").click());
  assert.equal(d.fields.intent, "book");
  assert.equal(d.fields.service, "scan");
  assert.equal(d.answer.stage, "offer");
  assert.equal((await count()).length, 0);
  await page.waitForFunction(() => window.sounds.some((n) => n > 1), null, {
    timeout: 90000,
  });
  await mute();
  await snap("booking");
  proof(
    "Virtual microphone, editable English caption, spoken offer and no premature write",
  );
  await audit("booking");
  for (const w of [320, 390, 768, 1024, 1366]) await width(w);
  proof("No horizontal overflow at five widths");
  d = await turn(() => el(".timeChoices button").nth(1).click());
  const chosen = d.answer.slot.starts;
  assert.equal(d.answer.stage, "offer");
  await page.route(
    "**/api/voice/turn",
    async (route) => {
      const original = await route.fetch();
      assert.equal(original.status(), 200);
      await route.abort("failed");
    },
    { times: 1 },
  );
  await el(".approveVisit").click();
  await el(".returnSheet .primary").click()
  await el("#patient").fill("MV-3010");
  await el(".signin .primary").click();
  await el("#code").waitFor();
  const inbox=await request.newContext({baseURL:root,extraHTTPHeaders:headers});
  assert.ok((await inbox.post("/api/inbox/unlock",{data:{pin:readPin("inbox")}})).ok());
  const code=(await(await inbox.get("/api/inbox")).json()).find(v=>v.patient==="MV-3010").code;
  await inbox.post("/api/inbox/lock",{data:{}});await inbox.dispose();
  await el("#code").fill(code);await el(".signin .primary").click()
  await el(".resumeLine").waitFor();
  await el(".scheduleBox.saved").waitFor();
  await mute();
  patient=await request.newContext({baseURL:root,extraHTTPHeaders:headers,storageState:await page.context().storageState()});
  assert.equal((await count())[0].starts, chosen);
  await snap("booked");
  await el(".scheduleBox.saved button").click();
  await el(".visit").waitFor();
  await page.reload();
  await el(".visit").waitFor();
  assert.equal(await el(".visit").count(), 1);
  proof(
    "Lost success response reconciled once with the selected time after reload",
  );
  await el(".visit").click();
  await el(".manageVisit").waitFor();
  await snap("manage");
  await el(".manageVisit button").first().click();
  await el(".scheduleBox.offer").waitFor();
  await mute();
  await el(".declineVisit").click();
  await el(".scheduleBox.declined").waitFor();
  assert.equal((await count())[0].starts, chosen);
  await close();
  proof("Declined reschedule retained the original visit");
  await width(390);
  await el(".portalHeader select").selectOption("hi");
  await el(".voiceLaunch").click();
  await el(".record:enabled").waitFor();
  await mute();
  d = await loadAudio(4);
  assert.equal(d.lang, "hi");
  assert.equal(d.answer.stage, "offer");
  assert.equal(d.answer.old.starts, chosen);
  await el(".scheduleBox").scrollIntoViewIfNeeded();
  await snap("reschedule-hindi");
  await audit("Hindi reschedule");
  d = await loadAudio(10);
  assert.equal(d.answer.action, "rescheduled");
  assert.equal(d.answer.stage, "saved");
  assert.equal((await count())[0].starts, d.answer.slot.starts);
  await close();
  proof("Hindi audio rescheduling, Hindi confirmation, status and mobile view");
  await width(1366);
  await el(".portalHeader select").selectOption("en");
  await el(".voiceLaunch").click();
  await el(".record:enabled").waitFor();
  await mute();
  // The last booking still has an outstanding time check. A separate request
  // is required before cancelling so a repeat-back cannot change the calendar.
  await turn(()=>el(".studio .spread .lightLink").first().click());
  d = await loadAudio(8);
  assert.equal(d.lang, "mix");
  assert.equal(d.fields.intent, "cancel");
  assert.equal(d.answer.stage, "offer");
  await snap("cancellation");
  await audit("cancellation");
  assert.equal((await count()).length, 1);
  d = await loadAudio(11);
  assert.equal(d.answer.action, "cancelled");
  assert.equal(d.answer.stage, "saved");
  await el(".scheduleBox.saved button").click();
  await el(".noVisits").waitFor();
  await el(".switch button").last().click();
  await el(".visit .state.cancelled").waitFor();
  assert.equal(await el(".visit").count(), 2);
  await snap("activity");
  proof("Hinglish cancellation and confirmation, history preserved");
  await el(".newAppt").click();
  await el(".scheduleBox.service").waitFor();
  await mute();
  await el(".visitChoice").last().click();
  await el(".dateShortcuts button").nth(1).click();
  await el(".scheduleBox.offer").waitFor();
  assert.match(await el(".visitTicket").innerText(), /Dental/);
  await el(".differentTime").click();
  await el(".scheduleBox.times").waitFor();
  await snap("time-picker");
  await el(".timeChoices button").last().click();
  await el(".scheduleBox.offer").waitFor();
  await el(".declineVisit").click();
  await el(".scheduleBox.declined").waitFor();
  assert.equal((await count()).length, 0);
  proof("Touch-only booking path, date, time correction and refusal");
  await page.context().close();
  await screen("MV-1042");
  await el(".voiceLaunch").click();
  await el(".record:enabled").waitFor();
  await mute();
  d = await enter(
    "My bus leaves at noon. It takes 15 minutes to reach the bus stop.",
  );
  assert.equal(d.answer.trip.latest, "11:05");
  assert.equal(d.answer.margin, 5);
  await snap("travel");
  await audit("travel");
  await el(".declineVisit").click();
  await el(".scheduleBox.declined").waitFor();
  assert.equal((await count())[1].starts.slice(11, 16), "12:15");
  proof("Travel window, margin and refusal");
} catch (e) {
  console.log("FAIL", e.stack);
  errors.push(e.message);
  if (page) await snap("debug").catch(() => {});
} finally {
  await browser.close();
  console.log({ result, errors });
  fs.writeFileSync(
    "evidence/phase4-browser.json",
    JSON.stringify({ result, errors }, null, 2),
  );
}
assert.deepEqual(errors, []);
