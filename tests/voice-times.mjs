// Replay the original WAVs through the patient's file input on a fresh rehearsal.
// The upload, editable caption, explicit Send, audio reply and both calendars
// are checked separately. No synthetic permission or transcript is injected.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
import { createHash } from "node:crypto";

const root = "http://127.0.0.1:3118";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const errors = [];
const events = [];
async function patient(name, width) {
  const page = await browser.newPage({
    viewport: { width, height: 900 },
    timezoneId: "Asia/Kolkata",
    reducedMotion: "reduce",
  });
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(100000);
  await page.addInitScript(() => {
    // Chromium omits Blob bodies from Playwright request.postDataBuffer().
    // Hash the exact outgoing Blob, forwarding the original request unchanged.
    const fetch = window.fetch.bind(window);
    window.fetch = (url, options) => {
      if (
        String(url).includes("/voice/transcribe") &&
        options?.body instanceof Blob
      ) {
        window.clipHash = options.body
          .arrayBuffer()
          .then((bytes) => crypto.subtle.digest("SHA-256", bytes))
          .then((hash) =>
            Array.from(new Uint8Array(hash), (n) =>
              n.toString(16).padStart(2, "0"),
            ).join(""),
          );
      }
      return fetch(url, options);
    };
    const start = AudioBufferSourceNode.prototype.start;
    window.played = [];
    AudioBufferSourceNode.prototype.start = function (...args) {
      window.played.push([this.buffer.duration, this.context.state]);
      return start.apply(this, args);
    };
  });
  await page.goto(root + "/?demo=" + name);
  await page.locator(".voiceLaunch").click();
  await page.locator(".record:enabled").waitFor();
  return page;
}
async function send(page, words) {
  const caption = page.locator("#caption");
  if (words) await caption.fill(words);
  const request = page.waitForResponse((r) => r.url().endsWith("/voice/turn"));
  await page.locator(".send").click();
  const r = await request;
  assert.equal(r.status(), 200);
  return r.json();
}
async function saved(page) {
  const response = await page.request.get(root + "/api/me", {
    headers: { origin: root, "x-medivo": "1" },
  });
  assert.equal(response.status(), 200);
  const me = await response.json();
  assert.equal(me.history.filter((r) => r.event === "swapped").length, 0);
  return me.visits
    .filter((v) => v.state === "confirmed")
    .map((v) => v.starts.slice(11, 16));
}
try {
  const owner = await patient("meera", 390);
  const other = await patient("arjun", 1280);
  async function unchanged() {
    assert.deepEqual(await saved(owner), ["09:30", "12:15"]);
    assert.deepEqual(await saved(other), ["10:45"]);
  }
  async function replay(id, language, stage) {
    const clip = "tests/fixtures/trial/" + id + ".wav";
    const wait = owner.waitForResponse((r) =>
      r.url().includes("/transcribe?mode=auto"),
    );
    const sent = [];
    const track = (r) => {
      if (r.url().endsWith("/voice/turn")) sent.push(r.postDataJSON().text);
    };
    owner.on("request", track);
    await owner.locator('input[type="file"]').setInputFiles(clip);
    const response = await wait;
    assert.equal(response.status(), 200);
    assert.equal(
      await owner.evaluate(() => window.clipHash),
      createHash("sha256").update(fs.readFileSync(clip)).digest("hex"),
    );
    const cap = await response.json();
    assert.equal(cap.language, language);
    assert.equal(cap.uncertain, true);
    await owner.waitForFunction(
      (t) => document.querySelector("#caption")?.value === t,
      cap.text,
    );
    assert.ok(await owner.locator("#caption").isEditable());
    assert.match(
      await owner.locator('label[for="caption"]').innerText(),
      /check this carefully|ध्यान से/,
    );
    await unchanged();
    assert.deepEqual(sent, []);
    const n = await owner.evaluate(() => window.played.length);
    const voice = owner.waitForResponse(
      (r) =>
        r.url().endsWith("/voice/speak") &&
        r.request().postDataJSON().lang === language,
    );
    const result = await send(owner);
    assert.deepEqual(sent, [cap.text]);
    assert.equal(result.lang, language);
    assert.equal(result.answer.stage, stage);
    assert.equal((await voice).status(), 200);
    await owner.waitForFunction((n) => window.played.length > n, n);
    const [seconds, state] = await owner.evaluate(() => window.played.at(-1));
    assert.equal(state, "running");
    assert.ok(seconds > 0.2);
    owner.off("request", track);
    await unchanged();
    events.push({
      id,
      language,
      caption: cap.text,
      stage,
      spokenSeconds: +seconds.toFixed(2),
      calendarsChanged: false,
    });
    return result;
  }
  await unchanged();
  await send(owner, "Plan my bus trip");
  const trip = await replay("H08", "hi", "offer");
  assert.equal(trip.fields.ride, 15);
  assert.equal(trip.fields.bus, "12:00");
  console.log("PASS Hindi audio, noon departure, 15-minute ride, offer only");
  assert.equal(
    (await send(owner, "Swap my review for the morning")).answer.stage,
    "preferences",
  );
  assert.equal((await send(owner, "Start matching")).answer.stage, "waiting");
  assert.equal(
    (await send(other, "Swap my review for a noon slot")).answer.stage,
    "preferences",
  );
  assert.equal((await send(other, "Start matching")).answer.stage, "offered");
  await owner.locator(".swap-offered").waitFor();
  await other.locator(".swap-offered").waitFor();
  assert.match(await owner.locator(".swap-offered").innerText(), /10:45/);
  await replay("H15", "mix", "accepted");
  await other.locator(".swap-offered").waitFor();
  assert.equal((await send(other, "No")).answer.stage, "closed");
  await unchanged();
  assert.deepEqual(errors, []);
  console.log(
    "PASS Hinglish audio, one approval, other patient declined, unchanged calendars",
  );
  fs.writeFileSync(
    "evidence/phase8-voice-times.json",
    JSON.stringify(
      {
        input: "Synthetic WAV file upload in Chromium",
        events,
        secondDecision: "declined",
      },
      null,
      2,
    ) + "\n",
  );
} finally {
  await browser.close();
}
