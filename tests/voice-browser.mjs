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
const login = async () => {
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
    (await patient.post("/api/code", { data: { patient: "MV-1042" } })).ok(),
  );
  const row = (await (await operator.get("/api/inbox")).json()).find(
    (v) => v.patient === "MV-1042",
  );
  assert.ok(
    (await patient.post("/api/verify", { data: { code: row.code } })).ok(),
  );
  await operator.post("/api/inbox/lock", { data: {} });
  return patient;
};
const patient = await login();
const snap = async (p, name) => {
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: "evidence/" + name + ".png" });
};
const audit = async (p) => {
  const { violations } = await new AxeBuilder({ page: p })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  for (const v of violations)
    errors.push([v.id, v.nodes.map((n) => n.target.join())]);
};
const reset = async () => {
  assert.ok(
    (
      await patient.post("/api/voice/turn", {
        data: { action: "reset", request_id: crypto.randomUUID() },
      })
    ).ok(),
  );
};
const only = process.env.MEDIVO_TEST_LANGUAGE;
if (only && !["en", "hi", "mix"].includes(only))
  throw Error("Unknown language");
const fixtures = ["0", "9", "2"];
const modes = ["en", "hi", "mix"];
const intents = ["book", "history", "reschedule"];
for (const [idx, file] of fixtures.entries()) {
  const lang = modes[idx];
  if (only && only !== lang) continue;
  await reset();
  const wav = path.resolve("tests/fixtures/in" + file + ".wav");
  const duration = (fs.statSync(wav).size - 44) / 32;
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
    args: [
      "--use-fake-device-for-media-stream",
      "--use-file-for-fake-audio-capture=" + wav + "%noloop",
    ],
  });
  let p;
  try {
    const context = await browser.newContext({
      storageState: await patient.storageState(),
      permissions: ["microphone"],
      viewport:
        idx === 1 ? { width: 360, height: 800 } : { width: 1366, height: 910 },
      timezoneId: "Asia/Kolkata",
    });
    p = await context.newPage();
    p.setDefaultTimeout(28000);
    p.on("pageerror", (e) => errors.push(e.message));
    await p.addInitScript(() => {
      const original = AudioBufferSourceNode.prototype.start;
      window.testPlayed = [];
      AudioBufferSourceNode.prototype.start = function (...args) {
        window.testPlayed.push([this.buffer.duration, this.context.state]);
        return original.apply(this, args);
      };
    });
    await p.goto(root);
    await p.locator(".voiceLaunch").waitFor();
    if (idx === 0) await snap(p, "phase2-dashboard");
    if (idx === 1) await p.locator(".portalHeader select").selectOption("hi");
    await p.locator(".voiceLaunch").click();
    await p.locator(".record:enabled").waitFor();
    if (idx === 0) {
      await snap(p, "assistant");
      await audit(p);
    }
    if (idx === 1) {
      await snap(p, "assistant-mobile");
      await audit(p);
    }
    assert.equal(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      true,
    );
    await p.locator(".record").click();
    await p.locator(".hot").waitFor();
    const audioResult = p.waitForResponse(
      (r) => r.url().includes("/transcribe"),
      { timeout: 95000 },
    );
    await p.waitForTimeout(duration + 240);
    await p.locator(".record").click();
    const r = await audioResult;
    const decoded = await r.json();
    console.log("Microphone fixture", lang, r.status(), decoded);
    assert.ok(r.ok());
    const words = p.locator("#caption");
    await p.waitForFunction(
      () => document.querySelector("#caption")?.value?.length > 0,
    );
    assert.equal(await words.inputValue(), decoded.text);
    if (idx === 2) await snap(p, "hinglish-caption");
    const response = p.waitForResponse((r) => r.url().endsWith("/turn"));
    await p.locator(".send").click();
    const turn = await (await response).json();
    console.log("Draft", turn.lang, turn.fields, turn.reply);
    const correct =
      turn.lang === lang &&
      turn.fields.intent === intents[idx] &&
      (idx !== 2 || turn.reply === "noon");
    if (!correct)
      errors.push("Speech " + lang + " missed first-pass intent or language");
    await p.waitForFunction(() => window.testPlayed.length > 0, null, {
      timeout: 50000,
    });
    assert.ok(
      await p.evaluate(
        () =>
          window.testPlayed[0][0] > 0.4 &&
          window.testPlayed[0][1] === "running",
      ),
    );
    if (correct)
      proof(
        lang +
          " virtual microphone, editable transcript, correct intent and nonempty spoken reply",
      );
    if (idx === 0) {
      await p.locator(".playline button").click();
      await p.locator(".voiceActions button[aria-pressed]").click();
      await p.locator(".studio .spread .lightLink").first().click();
      await p.locator(".examples").waitFor();
      await p.locator(".record").click();
      await p.locator(".hot button.lightLink").click();
      await p.locator(".capture:not(.hot)").waitFor();
      proof("Stop playback, mute, reset and cancel recording");
      await context.clearPermissions();
      await context.grantPermissions([]);
      await p.locator(".record").click();
      await p.locator(".assistant [role=alert]").waitFor();
      await words.fill("12 se pehle review chahiye.");
      await p.locator(".send").click();
      await p.locator(".answered").waitFor();
      await snap(p, "clarification");
      assert.equal(
        (await (await patient.get("/api/voice")).json()).reply,
        "noon",
      );
      await words.fill("haan");
      await p.locator(".send").click();
      await p.getByText("12:00 PM", { exact: true }).waitFor();
      await words.fill("tomorrow");
      const nextDate = p.waitForResponse((r) =>
        r.url().endsWith("/voice/turn"),
      );
      await p.locator(".send").click();
      const revised = await (await nextDate).json();
      const tomorrow = new Date(Date.now() + 330 * 60000 + 86400000)
        .toISOString()
        .slice(0, 10);
      assert.equal(revised.fields.date, tomorrow);
      assert.equal(revised.answer.slot.starts.slice(0, 10), tomorrow);
      await p.locator(".scheduleBox.offer .visitTicket").waitFor();
      proof(
        "Microphone denial, typed continuation, noon clarification and date edit",
      );
      await words.fill("Which medicine should I take?");
      await p.locator(".send").click();
      await p.locator(".queueState").waitFor();
      await snap(p, "handoff");
      const s = await browser.newPage();
      await s.goto(root + "/staff");
      await s.locator("#staff-pin").fill(readPin("staff"));
      await s.locator(".mailBox .primary").click();
      await s.locator(".queueRow button").first().waitFor();
      await snap(s, "staff-queue");
      await s.locator(".queueRow button").first().click();
      await p
        .getByText("Acknowledged by demo staff")
        .waitFor({ timeout: 15000 });
      await s.locator(".mailBox .lightLink").first().click();
      await s.locator("#staff-pin").waitFor();
      proof(
        "Clinical stop, staff acknowledgement, patient update and staff lock",
      );
    }
    if (idx === 2) {
      await p.locator(".voiceActions button[aria-pressed]").click();
      await p.locator(".studio .spread .lightLink").first().click();
      await p.locator(".examples").waitFor();
      await p.locator(".studio select").selectOption("hi");
      await p
        .locator("input[type=file]")
        .setInputFiles("tests/fixtures/in9.wav");
      await p.waitForFunction(
        () => document.querySelector("#caption")?.value?.length > 0,
        null,
        { timeout: 95000 },
      );
      await words.fill("मेरी पिछली मुलाकातें दिखाइए।");
      await p.locator(".send").click();
      await p.locator(".linkedVisit").first().waitFor();
      assert.equal((await (await patient.get("/api/voice")).json()).lang, "hi");
      proof("Audio upload, caption editing and Hindi override");
    }
  } catch (e) {
    console.log("TEST ERROR", lang, e.message);
    errors.push(lang + " " + e.message);
    if (p) await snap(p, "debug-" + lang);
  } finally {
    await browser.close();
  }
}
await reset();
await patient.post("/api/logout", { data: {} });
console.log(JSON.stringify({ result, errors }, null, 2));
fs.writeFileSync(
  only ? `evidence/voice-browser-${only}.json` : "evidence/voice-browser.json",
  JSON.stringify({ result, errors }, null, 2),
);
assert.deepEqual(errors, []);
