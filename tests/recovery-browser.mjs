import path from "node:path";
import fs from "node:fs";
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
const primary = "MV-1042";
const m = await login(primary),
  b = await login("MV-2086");
const wav = path.resolve("tests/fixtures/repeat-en-matched.wav");
const contextArgs = {
  storageState: await m.storageState(),
  permissions: ["microphone"],
  viewport: { width: 1366, height: 934 },
  timezoneId: "Asia/Kolkata",
  reducedMotion: "reduce",
};
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + wav + "%noloop",
  ],
});
const ctx = await browser.newContext(contextArgs);
const page = await ctx.newPage();
page.setDefaultTimeout(85000);
page.on("pageerror", (err) => errors.push(err.message));
page.on("requestfailed", (r) =>
  console.log(
    "request",
    r.url().split("/api/").at(-1).slice(0, 32),
    r.failure()?.errorText,
  ),
);
const q = (s) => page.locator(s);
const apiGet = async (p) => {
  const r = await ctx.request.get(root + "/api/" + p, { headers });
  assert.equal(r.status(), 200);
  return r.json();
};
const snap = async (n) => {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "evidence/phase6-" + n + ".png" });
};
const audit = async (name) => {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  for (const v of violations) {
    console.log(
      "AXE",
      name,
      v.id,
      v.nodes.slice(0, 3).map((n) => [n.target, n.failureSummary]),
    );
    errors.push(name + " " + v.id);
  }
  if (!violations.length) proof("Accessibility scan on " + name);
};
const width = async (w) => {
  await page.setViewportSize({ width: w, height: w < 700 ? 850 : 934 });
  const list = await page.evaluate(() =>
    Array.from(
      document.querySelectorAll(
        "html,dialog[open],.timePanel,.voiceGrid,.timeStamp,.voiceHeader,.returnSheet",
      ),
    )
      .filter((v) => v.scrollWidth > v.clientWidth + 1)
      .map((v) => v.className),
  );
  assert(!list.length, w + " " + JSON.stringify(list));
};
const submit = async (words) => {
  const wait = page.waitForResponse((r) => r.url().endsWith("/voice/turn"));
  await q("#caption").fill(words);
  await q(".send").click();
  const r = await wait;
  assert.equal(r.status(), 200);
  return r.json();
};
const ok = async (state) => {
  await q('[data-state="' + state + '"]').waitFor();
  await q(".timePanel").scrollIntoViewIfNeeded();
};
const mute = async () => {
  const btn = q(".voiceActions [aria-pressed]");
  if ((await btn.getAttribute("aria-pressed")) === "true") await btn.click();
};
const enter = async (fail = false) => {
  await q("#patient").fill(primary);
  await q(".signin .primary").click();
  await q("#code").waitFor();
  const inbox = await request.newContext({
    baseURL: root,
    extraHTTPHeaders: headers,
  });
  assert.ok(
    (
      await inbox.post("/api/inbox/unlock", { data: { pin: readPin("inbox") } })
    ).ok(),
  );
  const code = (await (await inbox.get("/api/inbox")).json()).find(
    (v) => v.patient === primary,
  ).code;
  await inbox.post("/api/inbox/lock", { data: {} });
  await inbox.dispose();
  if (fail) {
    const sounds = await page.evaluate(() => window.testSounds.length);
    await q("#code").fill(code === "000000" ? "111111" : "000000");
    await q(".signin .primary").click();
    await q('#code[aria-invalid="true"]').waitFor();
    assert.doesNotMatch(
      await q("body").innerText(),
      /Meera|10:45|12:15|Arjun|Room 5/,
    );
    assert.equal(
      (await ctx.request.get(root + "/api/me", { headers })).status(),
      401,
    );
    assert.equal(await page.evaluate(() => window.testSounds.length), sounds);
    proof("Incorrect return code reveals no schedule and starts no speech");
  }
  await q("#code").fill(code);
  await q(".signin .primary").click();
  await q(".resumeLine").waitFor();
};
const peer = async (text, last) => {
  const r = await b.post("/api/voice/turn", {
    data: {
      text,
      request_id: crypto.randomUUID(),
      ...(last
        ? {
            task_id: last.task_id,
            version: last.version,
            swap_token: last.answer.token,
          }
        : {}),
    },
  });
  assert.equal(r.status(), 200);
  return r.json();
};
const checkSchedules = async () => {
  const me = await apiGet("me"),
    other = await (await b.get("/api/me")).json();
  for (const [p, at] of [
    [me, "10:45"],
    [other, "12:15"],
  ]) {
    const reviews = p.visits.filter(
      (v) => v.state === "confirmed" && v.service === "review",
    );
    assert.equal(reviews.length, 1);
    assert.equal(reviews[0].starts.slice(11, 16), at);
    assert.equal(p.history.filter((v) => v.event === "swapped").length, 1);
  }
  return me;
};
await page.addInitScript(() => {
  const start = AudioBufferSourceNode.prototype.start;
  window.testSounds = [];
  AudioBufferSourceNode.prototype.start = function (...args) {
    window.testSounds.push([this.buffer.duration, this.context.state]);
    return start.apply(this, args);
  };
  const media = navigator.mediaDevices.getUserMedia.bind(
    navigator.mediaDevices,
  );
  navigator.mediaDevices.getUserMedia = async (...args) => {
    const s = await media(...args);
    window.lastTrack = s.getAudioTracks()[0];
    return s;
  };
});
try {
  await page.goto(root);
  await q(".voiceLaunch").click();
  await mute();
  assert.equal(
    (await submit("Swap my review for the morning")).answer.stage,
    "preferences",
  );
  assert.equal((await submit("Start matching")).answer.stage, "waiting");
  const pref = await peer("Swap my review for lunchtime");
  const offer = await peer("Start matching", pref);
  assert.equal(
    (await peer("I accept the swap", offer)).answer.stage,
    "accepted",
  );
  await q(".swap-offered").waitFor();
  await page.route(
    "**/api/voice/turn",
    async (route) => {
      const saved = await route.fetch({ timeout: 80000 });
      assert.equal((await saved.json()).answer.stage, "verified");
      console.log(
        "Committed. Discarding the response before it reaches the UI",
      );
      await route.abort("failed");
    },
    { times: 1 },
  );
  await q(".swapAction").click();
  await q(".returnSheet").waitFor();
  assert.doesNotMatch(await q("body").innerText(), /Meera|10:45|12:15|Room 5/);
  await snap("locked");
  await audit("interrupted call");
  await width(320);
  await width(1366);
  await q(".returnSheet .primary").click();
  await q("#patient").waitFor();
  await snap("signin");
  await enter(true);
  await ok("ask");
  assert.match(await q(".timeStamp").innerText(), /10:45/);
  assert.doesNotMatch(await q("body").innerText(), /Arjun|MV-2086/);
  await checkSchedules();
  await page.waitForFunction(
    () => window.testSounds.some(([n, state]) => n > 1 && state === "running"),
    null,
    { timeout: 105000 },
  );
  await snap("resumed");
  proof(
    "Dropped response after commit, signed back in, verified exactly one exchange and heard the current visit",
  );
  await audit("recovered appointment");
  await mute();
  for (const w of [320, 360, 390, 768, 1024, 1366]) await width(w);
  proof("Time card and recording controls fit six screen widths");
  await q(".studio select").selectOption("hi");
  const wrong = await submit("सवा बारह");
  assert.equal(wrong.lang, "hi");
  assert.equal(wrong.repeat.errors, 1);
  await ok("correct");
  await snap("correction");
  await checkSchedules();
  proof("Old Hindi time corrected without editing either appointment");
  await q(".studio select").selectOption("en");
  await q(".record:enabled").click();
  await q(".hot").waitFor();
  const recog = page.waitForResponse((r) => r.url().includes("/transcribe"), {
    timeout: 140000,
  });
  await page.waitForTimeout((fs.statSync(wav).size - 44) / 32 + 450);
  await q(".record").click();
  const cap = await (await recog).json();
  console.log("Mic", cap);
  await page.waitForFunction(
    (s) => document.querySelector("#caption")?.value === s,
    cap.text,
  );
  await q(".send").click();
  await ok("matched");
  await snap("matched");
  assert((await q(".timePanel .approveVisit").boundingBox()).height < 65);
  proof("Confirmed time card has a compact return button");
  const evidence = await apiGet("voice");
  assert.equal(evidence.repeat.attempts, 2);
  proof(
    "Virtual microphone captured the correct time, editable caption submitted and saved",
  );
  await q(".timePanel button").click();
  await q(".historyTime").first().waitFor();
  await checkSchedules();
  await q(".portalHeader select").selectOption("hi");
  await width(390);
  await q(".visit").first().click();
  await q(".checkLink").click();
  await ok("ask");
  await mute();
  await q(".record:enabled").click();
  await q(".hot").waitFor();
  await ctx.setOffline(true);
  await q(".returnSheet").waitFor();
  await page.waitForFunction(() => window.lastTrack?.readyState === "ended");
  assert.doesNotMatch(await q("body").innerText(), /मीरा|9:30|10:45/);
  await ctx.setOffline(false);
  await q(".returnSheet .primary").click();
  await enter();
  await ok("ask");
  await mute();
  await snap("hindi-mobile");
  proof(
    "Network loss stopped the live mic, hid patient data and resumed the right visit after reauthentication",
  );
  await audit("Hindi mobile time check");
  await submit("दोपहर सवा बारह");
  await ok("correct");
  await submit("सुबह दस बजे");
  await ok("review");
  await snap("staff");
  assert.equal(await q(".record").count(), 0);
  await checkSchedules();
  proof(
    "Two mismatches routed the call to staff with both appointments intact",
  );
  await q(".timePanel button").click();
  await width(1366);
  await q(".historyTime").first().waitFor();
  await snap("history");
  await q(".voiceLaunch").click();
  await mute();
  await q(".pauseCall").click();
  await q(".returnSheet").waitFor();
  await q(".returnSheet .primary").click();
  await enter();
  await ok("review");
  await checkSchedules();
  proof(
    "Pause call and fresh sign-in restored the pending review without another booking",
  );
  const worker = await browser.newContext({
    viewport: { width: 1024, height: 770 },
    timezoneId: "Asia/Kolkata",
  });
  const queue = await worker.newPage();
  queue.setDefaultTimeout(65000);
  await queue.goto(root + "/staff");
  await queue.locator("#staff-pin").fill(readPin("staff"));
  await queue.locator("form .primary").click();
  const row = queue.locator(".queueRow");
  await row.waitFor();
  assert.equal(await row.count(), 1);
  assert.match(await row.innerText(), /9:30/);
  await queue.screenshot({ path: "evidence/phase6-queue.png" });
  await row.getByRole("button", { name: "Claim" }).click();
  await row.getByRole("button", { name: "Resolve" }).click();
  await row.locator(".state").waitFor();
  const afterReview = await checkSchedules();
  assert.deepEqual(
    Object.values(afterReview.checks)
      .map((v) => v.status)
      .sort(),
    ["matched", "resolved"],
  );
  await worker.close();
  proof(
    "Staff saw one 9:30 case and resolved it independently of the confirmed 10:45 visit",
  );
  const local = await page.evaluate(() =>
    JSON.stringify([localStorage, sessionStorage]),
  );
  assert.doesNotMatch(local, /10:45|Meera|MV-1042|Arjun|पौने|सवा/);
  proof(
    "No transcript, appointment, patient name or ID stored in browser storage",
  );
} catch (e) {
  console.log("Failure", e.stack);
  errors.push(e.message);
  await snap("debug").catch(() => {});
} finally {
  await browser.close();
  await m.dispose();
  await b.dispose();
  fs.writeFileSync(
    "evidence/phase6-browser.json",
    JSON.stringify({ result, errors }, null, 2),
  );
}
assert.deepEqual(errors, []);
