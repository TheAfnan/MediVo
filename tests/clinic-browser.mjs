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
const fixtures = [0, 4, 5];
const modes = ["en", "hi", "mix"];
for (const [idx, file] of fixtures.entries()) {
  const lang = modes[idx];
  await reset();
  const wav = path.resolve("tests/fixtures/clinic" + file + ".wav");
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
        idx === 1 ? { width: 390, height: 844 } : { width: 1366, height: 930 },
      timezoneId: "Asia/Kolkata",
      reducedMotion: "reduce",
    });
    p = await context.newPage();
    p.setDefaultTimeout(65000);
    p.on("pageerror", (e) => errors.push(e.message));
    await p.addInitScript(() => {
      const original = AudioBufferSourceNode.prototype.start;
      window.speech = [];
      AudioBufferSourceNode.prototype.start = function (...args) {
        window.speech.push([this.buffer.duration, this.context.state]);
        return original.apply(this, args);
      };
    });
    await p.goto(root, { timeout: 80000 });
    if (idx === 1) await p.locator(".portalHeader select").selectOption("hi");
    await p.locator(".voiceLaunch").click();
    await p.locator(".record:enabled").waitFor();
    const next = async (fn) => {
      const pending = p.waitForResponse((r) => r.url().endsWith("/voice/turn"));
      await fn();
      const response = await pending;
      assert.ok(response.ok(), "turn failed " + response.status());
      const answer = await response.json();
      if (answer)
        await p
          .locator(".answered p")
          .filter({ hasText: answer.message })
          .waitFor();
      else await p.locator(".examples").waitFor();
      return answer;
    };
    const type = async (words) => {
      await p.locator("#caption").fill(words);
      return next(() => p.locator(".send").click());
    };
    const newTask = () =>
      next(() => p.locator(".studio .spread .lightLink").first().click());
    await p.locator(".record").click();
    await p.locator(".hot").waitFor();
    const resp = p.waitForResponse((r) => r.url().includes("/transcribe"), {
      timeout: 105000,
    });
    await p.waitForTimeout(duration + 260);
    await p.locator(".record").click();
    const cap = await (await resp).json();
    console.log("Microphone", lang, cap);
    await p.waitForFunction(
      () => document.querySelector("#caption")?.value?.length > 0,
    );
    assert.equal(await p.locator("#caption").inputValue(), cap.text);
    const result = await next(() => p.locator(".send").click());
    console.log("Answer", result.lang, result.message);
    assert.equal(result.lang, lang);
    assert.equal(result.answer?.kind, idx === 0 ? "listing" : "guide");
    if (idx === 0) {
      assert.equal(result.fields.service, "eye");
      assert.ok(result.answer.rows.length > 0);
      assert.ok(
        result.answer.rows.every(
          (row) => row.clinic[0] === "Jaipur Eye Clinic",
        ),
      );
      assert.match(result.message, /Malviya Nagar/);
    } else {
      assert.equal(result.answer.guide.service, "scan");
      assert.equal(result.answer.guide.desk, 2);
      assert.equal(result.answer.visits.length, 1);
    }
    await p.waitForFunction(() => window.speech.length > 0, null, {
      timeout: 65000,
    });
    assert.ok(
      await p.evaluate(
        () => window.speech[0][0] > 1 && window.speech[0][1] === "running",
      ),
    );
    proof(
      lang +
        " virtual microphone, automatic routing, displayed answer and spoken playback",
    );
    await p.locator(".voiceActions button[aria-pressed]").click();
    if (idx === 1) await p.locator(".clinicResult").scrollIntoViewIfNeeded();
    await snap(p, ["directory", "guide-hindi-mobile", "guide-hinglish"][idx]);
    if (idx === 1) {
      for (const width of [320, 390, 600, 765, 1024]) {
        await p.setViewportSize({ width, height: 844 });
        assert.equal(
          await p
            .locator(".assistant")
            .evaluate((d) => d.scrollWidth <= d.clientWidth + 1),
          true,
          "overflow at " + width,
        );
      }
      proof("Hindi visit guide fits phone and tablet widths");
    }
    if (idx === 0) {
      await audit(p);
      const doctors = await type("Dr. Patel");
      assert.equal(doctors.answer.kind, "choose_doctor");
      await snap(p, "choose-doctor");
      const found = await next(() =>
        p
          .locator(".clinicResult")
          .getByRole("button", { name: /Nisha Patel/ })
          .first()
          .click(),
      );
      assert.equal(found.fields.provider, "A");
      const guide = await next(() => p.locator(".getGuide").click());
      assert.equal(guide.answer.guide.service, "review");
      assert.ok(guide.message.includes("booking slip"));
      await p.locator(".linkedVisit").getByText(/12:15/).waitFor();
      await snap(p, "visit-guide");
      await audit(p);
      proof(
        "Disambiguation, provider choice, correct guide revision and patient visit",
      );
      await p.getByRole("button", { name: "View steps" }).click();
      await p.locator(".eventGroup").first().waitFor();
      await snap(p, "steps");
      const trace = await patient.get(
        "/api/voice/tasks/" + guide.task_id + "/trace",
      );
      const rows = await trace.json();
      assert.equal(rows.length, 4);
      fs.writeFileSync(
        "evidence/clinic-trace.json",
        JSON.stringify(rows, null, 2),
      );
      await p.getByRole("button", { name: "Back to conversation" }).click();
      await newTask();
      await type("12 se pehle review chahiye");
      // Reload the dashboard after a normal close. Refreshing a live call
      // deliberately locks the patient session (covered by recovery-browser).
      await p.keyboard.press("Escape");
      await p.locator(".assistant").waitFor({ state: "detached" });
      await p.reload({ timeout: 75000 });
      await p.locator(".voiceLaunch").click();
      await p.getByRole("button", { name: "Recent requests" }).click();
      await p
        .locator(".taskChoice")
        .filter({ hasText: "Visit guide" })
        .first()
        .waitFor();
      await snap(p, "recent-requests");
      const resumed = await next(() =>
        p
          .locator(".taskChoice")
          .filter({ hasText: "Visit guide" })
          .first()
          .click(),
      );
      assert.equal(resumed.task_id, guide.task_id);
      proof(
        "Redacted step viewer and resuming an independent request after refresh",
      );
      await newTask();
      await p.locator(".voiceActions button[aria-pressed=true]").click();
      await next(() => p.getByRole("button", { name: "Ask staff" }).click());
      const s = await browser.newPage();
      s.setDefaultTimeout(55000);
      await s.goto(root + "/staff");
      await s.locator("#staff-pin").fill(readPin("staff"));
      await s.locator(".mailBox .primary").click();
      await s
        .getByRole("button", { name: "Claim", exact: true })
        .first()
        .click();
      await p.getByText("Under staff review", { exact: true }).waitFor();
      await s
        .getByRole("button", { name: "Resolve", exact: true })
        .first()
        .click();
      await p.getByText("Review completed", { exact: true }).waitFor();
      await snap(s, "worklist");
      await s.locator(".mailBox .lightLink").first().click();
      await s.locator("#staff-pin").waitFor();
      proof("Staff claim and resolution reach the patient without refresh");
    }
    await p.keyboard.press("Escape");
    await p.locator(".assistant").waitFor({ state: "detached" });
  } catch (e) {
    console.log("FAIL", lang, e.message);
    errors.push(lang + " " + e.message);
    if (p) await snap(p, "debug-clinic-" + lang);
  } finally {
    await browser.close();
  }
}
await reset();
await patient.post("/api/logout", { data: {} });
console.log({ result, errors });
fs.writeFileSync(
  "evidence/clinic-browser.json",
  JSON.stringify({ result, errors }, null, 2),
);
assert.deepEqual(errors, []);
