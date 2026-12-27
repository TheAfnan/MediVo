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
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const screen = async (code, width) => {
  const patient = await login(code);
  const context = await browser.newContext({
    storageState: await patient.storageState(),
    viewport: { width, height: width < 700 ? 844 : 934 },
    timezoneId: "Asia/Kolkata",
    reducedMotion: "reduce",
  });
  const p = await context.newPage();
  p.setDefaultTimeout(70000);
  p.on("pageerror", (e) => errors.push(e.message));
  const q = (s) => p.locator(s);
  const visible = async (stage) => {
    await q(".swap-" + stage).waitFor();
    await q(".swapBox").scrollIntoViewIfNeeded();
  };
  const mute = async () => {
    const button = q(".voiceActions [aria-pressed]");
    if ((await button.getAttribute("aria-pressed")) === "true")
      await button.click();
  };
  const close = async () => q(".voiceActions button").last().click();
  const open = async (stage = "window") => {
    await q(".swapEntry").click();
    await mute();
    await visible(stage);
  };
  const audit = async (where) => {
    const { violations } = await new AxeBuilder({ page: p })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    for (const v of violations) {
      console.log(
        "AXE",
        where,
        v.id,
        v.nodes.slice(0, 5).map((n) => [n.target, n.failureSummary]),
      );
      errors.push(where + " " + v.id);
    }
    if (!violations.length) proof("Accessibility scan on " + where);
  };
  const snap = async (name) => {
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: "evidence/phase5-" + name + ".png" });
  };
  const enter = async (words) => {
    await q("#caption").fill(words);
    await q(".send").click();
  };
  const file = async (index) => {
    const cap = p.waitForResponse((r) => r.url().includes("transcribe?"), {
      timeout: 130000,
    });
    await q("input[type=file]").setInputFiles(
      "tests/fixtures/swap" + index + ".wav",
    );
    const transcript = await (await cap).json();
    assert.ok(transcript.text);
    await p.waitForFunction(
      (t) => document.querySelector("#caption").value === t,
      transcript.text,
    );
    console.log("Recognized", index, transcript);
    await q(".send").click();
  };
  const resize = async (width) => {
    await p.setViewportSize({ width, height: width < 700 ? 844 : 934 });
    const overflow = await p.evaluate(() =>
      Array.from(
        document.querySelectorAll(
          "html,dialog[open],.swapBox,.voiceGrid,.swapRange,.swapTimes",
        ),
      )
        .filter((v) => v.scrollWidth > v.clientWidth + 1)
        .map((v) => v.className),
    );
    assert.equal(overflow.length, 0, width + " " + JSON.stringify(overflow));
  };
  const data = async () => await (await patient.get("/api/me")).json();
  const times = async () =>
    (await data()).visits
      .filter((v) => v.state === "confirmed")
      .map((v) => v.starts.slice(11, 16));
  await p.goto(root);
  await q(".swapEntry").waitFor();
  return {
    q,
    p,
    patient,
    visible,
    open,
    close,
    enter,
    file,
    mute,
    snap,
    audit,
    resize,
    times,
    data,
  };
};
let a, b;
try {
  a = await screen("MV-1042", 1366);
  b = await screen("MV-2086", 390);
  await b.q(".portalHeader select").selectOption("hi");
  const original = async () => {
    assert.deepEqual(await a.times(), ["09:30", "12:15"]);
    assert.deepEqual(await b.times(), ["10:45"]);
  };
  await original();
  await a.snap("dashboard");
  await a.open();
  await a.snap("window");
  await a.audit("time preferences");
  for (const w of [320, 390, 768, 1024, 1366]) await a.resize(w);
  proof("No overflow in the time-range form at five widths");
  await a.q(".windowPicks button").first().click();
  await a.visible("preferences");
  await a.q(".editSwap").click();
  await a.visible("window");
  await a.q(".swapRange input").first().fill("10:15");
  await a.q(".swapRange input").last().fill("11:05");
  await a.q(".swapRange button").click();
  await a.visible("preferences");
  assert.match(await a.q(".rangeSummary").innerText(), /11:05/);
  await a.q(".swapAction").click();
  await a.visible("waiting");
  await a.snap("searching");
  await a.close();
  await a.q(".swapEntry.waiting").waitFor();
  await b.open();
  await b.q(".windowPicks button").last().click();
  await b.visible("preferences");
  await b.q(".swapAction").click();
  await b.visible("offered");
  await a.q(".swapEntry.offered").waitFor();
  await a.open("offered");
  await original();
  proof(
    "Separate sessions, matching opt-in and dashboard notification with both bookings intact",
  );
  const ownA = await a.q(".swapTicket").innerText();
  const ownB = await b.q(".swapTicket").innerText();
  assert.ok(
    ownA.indexOf("12:15") < ownA.indexOf("10:45") && ownA.includes("12:15"),
  );
  assert.ok(
    ownB.indexOf("10:45") < ownB.indexOf("12:15") && ownB.includes("10:45"),
  );
  assert.doesNotMatch(await a.q("body").innerText(), /Arjun|अर्जुन|MV-2086/);
  assert.doesNotMatch(await b.q("body").innerText(), /Meera|मीरा|MV-1042/);
  await a.snap("offer");
  await b.snap("offer-hindi");
  await a.audit("private offer");
  await b.audit("Hindi mobile offer");
  for (const w of [320, 390, 768, 1024, 1366]) await a.resize(w);
  proof("Opposite private read-backs without peer identity or contact details");
  await a.q(".swapAction").click();
  await a.visible("accepted");
  await a.snap("approved");
  await original();
  await b.q(".declineVisit").click();
  await b.visible("closed");
  await a.visible("closed");
  await original();
  proof("One approval cannot move a visit. Refusal closes both views");
  await a.close();
  await b.close();
  await a.open();
  await a.enter("morning");
  await a.visible("preferences");
  await a.enter("start matching");
  await a.visible("waiting");
  await b.open();
  await b.enter("दोपहर बारह बजे");
  await b.visible("preferences");
  await b.enter("हाँ");
  await b.visible("offered");
  await a.visible("offered");
  await a.file(3);
  await a.visible("accepted");
  await original();
  proof(
    "Recorded approval through the browser and independent status on the other phone",
  );
  await b.file(8);
  await b.visible("verified");
  await a.visible("verified");
  await a.snap("verified");
  await b.snap("verified-hindi");
  await a.audit("confirmed swap");
  assert.deepEqual(await a.times(), ["09:30", "10:45"]);
  assert.deepEqual(await b.times(), ["12:15"]);
  await a.close();
  await b.close();
  await a.p.reload();
  await b.p.reload();
  await a.q(".events .swapped").waitFor();
  await b.q(".events .swapped").waitFor();
  assert.match(await a.q(".visit").last().innerText(), /10:45/);
  assert.match(await b.q(".visit").last().innerText(), /12:15/);
  assert.equal(
    (await a.data()).history.filter((v) => v.event === "swapped").length,
    1,
  );
  assert.equal(
    (await b.data()).history.filter((v) => v.event === "swapped").length,
    1,
  );
  await a.snap("calendar");
  proof(
    "Verified change propagated to both clients and persisted once per calendar after reload",
  );
} catch (e) {
  console.log("Failure", e.stack);
  errors.push(e.message);
  if (a) await a.snap("debug-a").catch(() => {});
  if (b) await b.snap("debug-b").catch(() => {});
} finally {
  await browser.close();
  fs.writeFileSync(
    "evidence/phase5-browser.json",
    JSON.stringify({ result, errors }, null, 2),
  );
  console.log({ result, errors });
}
assert.deepEqual(errors, []);
