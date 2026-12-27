import path from "node:path";
import fs from "node:fs";
import { chromium, request } from "playwright";
import assert from "node:assert/strict";
const root = "http://127.0.0.1:3101";
const headers = { origin: root, "x-medivo": "1" };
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
const measurements = [];
const a = await login("MV-1042"),
  b = await login("MV-2086");
const oldTimes = [["09:30", "12:15"], ["10:45"]],
  newTimes = [["09:30", "10:45"], ["12:15"]];
async function times() {
  return Promise.all(
    [a, b].map(async (p) =>
      (await (await p.get("/api/me")).json()).visits
        .filter((v) => v.state === "confirmed")
        .map((v) => v.starts.slice(11, 16)),
    ),
  );
}
async function join(p, text, yes, expected) {
  async function turn(data) {
    const r = await p.post("/api/voice/turn", {
      data: { request_id: crypto.randomUUID(), ...data },
    });
    assert.ok(r.ok(), r.status().toString());
    return r.json();
  }
  const draft = await turn({ text });
  assert.equal(draft.answer.stage, "preferences");
  const next = await turn({
    text: yes,
    task_id: draft.task_id,
    version: draft.version,
  });
  assert.equal(next.answer.stage, expected);
}
async function testMic(p, fixture, language, expected, attempt = 1) {
  const clip = fixture === "appointment9" ? fixture : "swap" + fixture;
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
    await q(".swap-offered").waitFor();
    await q(".record:enabled").click();
    await q(".hot").waitFor();
    const result = page.waitForResponse((r) => r.url().includes("/transcribe"));
    await page.waitForTimeout(duration + 760);
    await q(".record").click();
    const caption = await (await result).json();
    console.log(language, "decoded", caption);
    assert.ok(caption.text);
    await page.waitForFunction(
      (t) => document.querySelector("#caption")?.value === t,
      caption.text,
    );
    assert.deepEqual(await times(), oldTimes);
    const reply = page.waitForResponse((r) => r.url().endsWith("/turn"));
    await q(".send").click();
    const turn = await (await reply).json();
    console.log(language, "reply", turn.lang, turn.answer?.stage);
    assert.equal(turn.lang, language);
    // A clipped or unclear answer must never count as consent. A retry opens
    // the same offer, feeds the mic again and sends the new caption explicitly.
    if (turn.answer.stage === "offered" && attempt < 3) {
      assert.deepEqual(await times(), oldTimes);
      assert.deepEqual(errors, []);
      measurements.push({
        language,
        fixture,
        caption: caption.text,
        flagged: caption.uncertain,
        stage: "offered",
        retry: true,
      });
      await browser.close();
      // Try a separately spoken “Yes, confirm” after an unrecognized Hinglish reply.
      // The session must continue to respond in Hinglish. Never edit a caption in this test.
      const retryFile = language === "mix" ? "appointment9" : fixture;
      return await testMic(p, retryFile, language, expected, attempt + 1);
    }
    assert.equal(turn.answer.stage, expected);
    await q(".swap-" + expected).waitFor();
    await page.waitForFunction(() => window.testPlayback.length > 0);
    const [seconds, state] = await page.evaluate(() =>
      window.testPlayback.at(-1),
    );
    assert.ok(seconds > 1 && state === "running");
    const saved = await times();
    assert.deepEqual(saved, expected === "verified" ? newTimes : oldTimes);
    assert.deepEqual(errors, []);
    measurements.push({
      language,
      fixture,
      caption: caption.text,
      flagged: caption.uncertain,
      stage: expected,
      spoken_seconds: +seconds.toFixed(1),
      review_starts: saved.map((x) => x.at(-1)),
    });
    console.log("PASS", language, expected, seconds);
  } finally {
    await browser.close();
  }
}
try {
  await join(a, "सुबह के लिए मुलाकात की अदला बदली करें", "हाँ", "waiting");
  await join(b, "Swap my review for lunchtime", "Start matching", "offered");
  await testMic(a, 9, "hi", "closed");
  assert.equal(
    (await (await b.get("/api/voice")).json()).answer.stage,
    "closed",
  );
  await join(a, "Swap my review for the morning", "Start matching", "waiting");
  await join(b, "Mera review lunch time pe swap kar do", "haan", "offered");
  await testMic(a, 3, "en", "accepted");
  await testMic(b, 13, "mix", "verified");
  assert.equal(
    (await (await a.get("/api/voice")).json()).answer.stage,
    "verified",
  );
  fs.writeFileSync(
    "evidence/phase5-mic.json",
    JSON.stringify(
      {
        scope:
          "Chromium virtual microphone with synthetic recordings on two isolated test sessions. Requests and search opt-ins via API. Decisions recorded in browser.",
        measurements,
      },
      null,
      2,
    ),
  );
} finally {
  await a.dispose();
  await b.dispose();
}
