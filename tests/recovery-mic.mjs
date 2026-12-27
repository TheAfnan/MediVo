import path from "node:path";
import fs from "node:fs";
import { chromium, request } from "playwright";
import assert from "node:assert/strict";
const root = "http://127.0.0.1:3101";
const headers = { origin: root, "x-medivo": "1" };
const readPin = (name) =>
  fs.readFileSync(".test-browser/" + name + "-pin.txt", "utf8").trim();
const login = async (code, previous) => {
  const operator = await request.newContext({
    baseURL: root,
    extraHTTPHeaders: headers,
  });
  const patient =
    previous ??
    (await request.newContext({
      baseURL: root,
      extraHTTPHeaders: headers,
    }));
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

const measurements = [];
const id = "MV-2086";
const patient = await login(id);
const initial = (await (await patient.get("/api/me")).json()).visits;
const visit = initial.find(
  (v) => v.state === "confirmed" && v.service === "review",
);
assert.equal(visit.starts.slice(11, 16), "10:45");
async function unchanged() {
  const live = await patient.get("/api/me");
  assert.equal(live.status(), 200);
  assert.deepEqual((await live.json()).visits, initial);
}
async function post(endpoint, data = {}) {
  const r = await patient.post("/api/voice/" + endpoint, { data });
  assert.equal(r.status(), 200);
  return r.json();
}
const opened = await post("turn", {
  text: "मेरी दोबारा जाँच के समय की पुष्टि करें",
  request_id: crypto.randomUUID(),
});
assert.equal(opened.repeat.status, "ask");
assert.equal(opened.lang, "hi");
await post("disconnect");
assert.equal((await patient.get("/api/me")).status(), 401);
await login(id, patient);
const fromReturn = await post("recover");
assert.equal(fromReturn.task_id, opened.task_id);
assert.equal(fromReturn.repeat.id, opened.repeat.id);
assert.equal(fromReturn.lang, "hi");

async function capture(language, before, expected) {
  const clip = language === "hi" ? "repeat-hi-full" : "repeat-mix-matched";
  const p = patient;
  const file = path.resolve("tests/fixtures/" + clip + ".wav");
  const duration = (fs.statSync(file).size - 44) / 32;
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
    args: [
      "--use-fake-device-for-media-stream",
      "--use-file-for-fake-audio-capture=" + file + "%noloop",
    ],
  });
  try {
    const ctx = await browser.newContext({
      storageState: await p.storageState(),
      permissions: ["microphone"],
      viewport: { width: language === "en" ? 1366 : 390, height: 900 },
      timezoneId: "Asia/Kolkata",
    });
    const page = await ctx.newPage();
    page.setDefaultTimeout(110000);
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));
    await page.addInitScript(() => {
      const start = AudioBufferSourceNode.prototype.start;
      window.testPlayback = [];
      AudioBufferSourceNode.prototype.start = function (...args) {
        window.testPlayback.push([this.buffer.duration, this.context.state]);
        return start.apply(this, args);
      };
    });
    const q = (selector) => page.locator(selector);
    await page.goto(root);
    await q(".voiceLaunch").click();
    await q('[data-state="' + before + '"]').waitFor();
    await q(".studio select").selectOption(language);
    await q(".record:enabled").click();
    await q(".hot").waitFor();
    const result = page.waitForResponse((r) => r.url().includes("/transcribe"));
    await page.waitForTimeout(duration + 420);
    await q(".record").click();
    const caption = await (await result).json();
    console.log(language, "decoded", caption);
    assert.ok(caption.text);
    await page.waitForFunction(
      (t) => document.querySelector("#caption")?.value === t,
      caption.text,
    );
    await unchanged();
    const reply = page.waitForResponse((r) => r.url().endsWith("/turn"));
    await q(".send").click();
    const turn = await (await reply).json();
    console.log(
      language,
      "reply",
      turn.lang,
      turn.answer?.stage,
      turn.repeat?.status,
    );
    assert.equal(turn.lang, language);

    assert.equal(turn.repeat.status, expected);
    await q('[data-state="' + expected + '"]').waitFor();
    await page.waitForFunction(() =>
      window.testPlayback.some(([n, state]) => n > 1 && state === "running"),
    );
    const [seconds] = await page.evaluate(() => window.testPlayback.at(-1));
    assert.deepEqual(errors, []);
    await unchanged();
    measurements.push({
      language,
      clip,
      caption: caption.text,
      flagged: caption.uncertain,
      stage: turn.repeat.status,
      spoken_seconds: +seconds.toFixed(1),
    });
    await q(".timePanel button").click();
    await q(".assistant").waitFor({ state: "detached" });
  } finally {
    await browser.close();
  }
}
await capture("hi", "ask", "correct");
await capture("mix", "correct", "matched");
await unchanged();
await patient.dispose();
fs.writeFileSync(
  "evidence/phase6-microphone.json",
  JSON.stringify(
    {
      source:
        "Selected synthetic recordings through Chromium virtual microphone after fresh sign-in. No caption editing.",
      measurements,
    },
    null,
    2,
  ),
);
console.log("PASS Hindi correction and Hinglish match with unchanged booking");
