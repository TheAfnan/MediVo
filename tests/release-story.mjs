// Real DOM and services, separate browser contexts. One fixed synthetic mic input.
// Other turns use the assistant's editable text field or its decision buttons.
import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
const root = "http://127.0.0.1:3118",
  mode = process.argv[2] || "success";
assert(["success", "refusal", "delay", "repeat"].includes(mode));
const pin = (name) =>
  fs.readFileSync(".rehearsal/" + name + "-pin.txt", "utf8").trim();
const audio = path.resolve("tests/fixtures/in7.wav");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + audio + "%noloop",
  ],
});
const report = { mode, turns: [], checks: [], errors: [] };
const proof = (msg) => {
  report.checks.push(msg);
  console.log("PASS", msg);
};
async function screen(route, width = 1366) {
  const context = await browser.newContext({
    permissions: ["microphone"],
    viewport: { width, height: width < 500 ? 844 : 960 },
    timezoneId: "Asia/Kolkata",
    reducedMotion: "reduce",
  });
  const p = await context.newPage();
  p.setDefaultTimeout(95000);
  p.on("pageerror", (err) => report.errors.push(err.message));
  await p.goto(root + route);
  return p;
}
const headers = { "x-medivo": "1", origin: root };
async function get(p, s) {
  const response = await p.request.get(root + "/api/" + s, { headers });
  assert.equal(response.status(), 200);
  return response.json();
}
const snap = async (p, id) => {
  await p.evaluate(() => document.fonts.ready);
  assert(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await p.screenshot({
    path: "evidence/phase8-" + id + ".png",
    fullPage: true,
  });
};
const press = (p, s) => p.locator(s).first().click();
async function mute(p) {
  const sound = p.locator(".voiceActions [aria-pressed]");
  if ((await sound.getAttribute("aria-pressed")) === "true")
    await sound.click();
}
async function say(p, s) {
  if (s) await p.locator("#caption").fill(s);
  const wait = p.waitForResponse((r) => r.url().endsWith("/voice/turn"));
  await press(p, ".send");
  const response = await wait;
  assert.equal(response.status(), 200);
  const d = await response.json();
  report.turns.push([s || "mic", d.reply, d.answer?.stage, d.repeat?.status]);
  console.log("Turn", report.turns.at(-1));
  return d;
}
async function schedule(p, expected) {
  const m = await get(p, "me");
  assert.deepEqual(
    m.visits
      .filter((v) => v.state === "confirmed")
      .map((v) => v.starts.slice(11, 16)),
    expected,
  );
  return m.history.filter((r) => r.event === "swapped").length;
}
const stage = (p, s) => p.locator(s).first().waitFor();
let a, b, desk;
try {
  desk = await screen("/staff", 880);
  await desk.locator("#staff-pin").fill(pin("staff"));
  await desk.locator("form .primary").press("Enter");
  await stage(desk, "#scenario");
  a = await screen("/?demo=meera");
  b = await screen("/?demo=arjun", 390);
  await stage(b, ".voiceLaunch");
  await stage(a, ".voiceLaunch");
  await snap(a, "dashboard");
  const original = async () => {
    assert.equal(await schedule(a, ["09:30", "12:15"]), 0);
    assert.equal(await schedule(b, ["10:45"]), 0);
  };
  await original();
  const change = async (v) => {
    const ack = desk.waitForResponse((r) => r.url().endsWith("/scenario/" + v));
    await desk.locator("#scenario").selectOption(v);
    assert.equal((await ack).status(), 200);
    await desk.waitForFunction(
      (v) => document.querySelector("#scenario")?.value === v,
      v,
    );
  };
  if (mode === "delay") await change("delay");
  await press(a, ".voiceLaunch");
  await stage(a, ".record:enabled");
  let d;
  if (mode === "success") {
    const mic = a.waitForResponse((r) => r.url().includes("/transcribe"), {
      timeout: 150000,
    });
    await press(a, ".record");
    await stage(a, ".hot");
    await a.waitForTimeout((fs.statSync(audio).size - 44) / 32 + 420);
    await press(a, ".record");
    const cap = await (await mic).json();
    assert(cap.text);
    report.caption = cap.text;
    const audioReply = a.waitForResponse(
      (r) => r.url().endsWith("/voice/speak"),
      { timeout: 130000 },
    );
    d = await say(a);
    const voice = await audioReply;
    assert.equal(voice.status(), 200);
    assert((await voice.body()).length > 5000);
    await mute(a);
    if (d.reply !== "ride" || d.fields.bus !== "12:00") {
      report.captionEdited = true;
      d = await say(a, "Can I catch the noon bus after my scan and review?");
    }
    assert.equal(d.reply, "ride");
    d = await say(a, "15 minutes");
    proof("Synthetic Hinglish microphone turn and spoken follow-up");
  } else {
    await mute(a);
    if (mode === "repeat") {
      await a.route(
        "**/api/voice/turn",
        async (route) => {
          const response = await route.fetch();
          await a.waitForTimeout(1400);
          assert(await a.locator(".send").isDisabled());
          await route.fulfill({ response });
          proof("A delayed reply keeps the send control disabled");
        },
        { times: 1 },
      );
    }
    d = await say(
      a,
      "My bus leaves at noon. It takes 15 minutes to reach the bus stop.",
    );
  }
  if (mode === "delay") {
    assert.equal(d.answer.stage, "blocked");
    assert.equal(d.answer.trip.delay, 30);
    await original();
    await stage(desk, ".queueRow");
    assert((await get(desk, "staff")).some((x) => x.reason === "travel"));
    await snap(a, "delay");
    await snap(desk, "desk");
    proof(
      "30 minute delay blocked the trip. Staff see travel reason and both original calendars remain",
    );
  } else {
    assert.equal(d.answer.slot.starts.slice(11, 16), "11:00");
    assert.equal(d.answer.margin, 5);
    await stage(a, ".scheduleBox.offer");
    assert.match(await a.locator(".lateTrip").innerText(), /1:00/);
    await snap(a, "bus");
    await change("lose");
    await press(a, ".approveVisit");
    await stage(a, ".busSwap");
    await original();
    await press(a, ".busSwap");
    await stage(a, ".swap-preferences");
    assert.equal((await say(a, "Start matching")).answer.stage, "waiting");
    await press(b, ".voiceLaunch");
    await mute(b);
    assert.equal(
      (await say(b, "Swap my review for a noon slot")).answer.stage,
      "preferences",
    );
    assert.equal((await say(b, "Start matching")).answer.stage, "offered");
    await stage(a, ".swap-offered");
    await stage(b, ".swap-offered");
    for (const [p, person, time] of [
      [a, /Arjun|MV-2086/, /10:45/],
      [b, /Meera|MV-1042/, /12:15/],
    ]) {
      assert.doesNotMatch(await p.locator("body").innerText(), person);
      assert.match(await p.locator(".swap-offered").innerText(), time);
    }
    await snap(b, "second");
    await press(b, ".swapAction");
    await stage(b, ".swap-accepted");
    await original();
    proof(
      "Lost 11 AM vacancy, private offers and unchanged calendars after one approval",
    );
    if (mode === "refusal") {
      await press(a, ".declineVisit");
      await stage(a, ".swap-closed");
      await stage(b, ".swap-closed");
      await original();
      await snap(a, "decline");
      proof("Refusal closes both offers without an exchange");
    } else {
      await a.route(
        "**/api/voice/turn",
        async (route) => {
          const response = await route.fetch({ timeout: 100000 });
          assert.equal((await response.json()).answer.stage, "verified");
          await route.abort("failed");
        },
        { times: 1 },
      );
      await press(a, ".swapAction");
      await stage(a, ".returnSheet");
      assert.doesNotMatch(
        await a.locator("body").innerText(),
        /10:45|12:15|Meera/,
      );
      await press(a, ".returnSheet .primary");
      await a.locator("#patient").fill("MV-1042");
      await press(a, ".signin .primary");
      await press(a, ".inboxCallout button");
      await a.locator("#inlinePin").fill(pin("inbox"));
      await press(a, "dialog .primary");
      await a.locator("#inlinePin").waitFor({ state: "detached" });
      await press(a, ".signin .primary");
      await stage(a, '[data-state="ask"]');
      await mute(a);
      assert.equal((await say(a, "12:15 PM")).repeat.status, "correct");
      assert.equal(
        (await say(a, "subah paune gyarah")).repeat.status,
        "matched",
      );
      await stage(a, '[data-state="matched"]');
      await press(a, ".timePanel button");
      await stage(a, ".routeSlip");
      assert.match(await a.locator(".routeSlip").innerText(), /11:30/);
      const saved = async () => {
        assert.equal(await schedule(a, ["09:30", "10:45"]), 1);
        assert.equal(await schedule(b, ["12:15"]), 1);
      };
      await saved();
      await snap(a, "arrival");
      const violations = (
        await new AxeBuilder({ page: a })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze()
      ).violations;
      assert.deepEqual(
        violations.map((v) => v.id),
        [],
      );
      await a.setViewportSize({ width: 375, height: 835 });
      await a.locator(".portalHeader select").selectOption("hi");
      await snap(a, "arrival-hi");
      await a.locator(".portalHeader select").selectOption("en");
      await a.setViewportSize({ width: 1366, height: 960 });
      proof(
        "Discarded commit response, verified again, corrected time without a second write and read 11:30 estimate",
      );
      await press(a, ".voiceLaunch");
      await mute(a);
      assert.equal(
        (await say(a, "Give Kavya a pickup pass for my review")).answer.stage,
        "offer",
      );
      await press(a, ".approveVisit");
      await stage(a, ".tryPass");
      const redeem = async () => {
        await press(a, ".tryPass");
        await a.locator("#recipient").selectOption("kavya");
        await a.locator("#helperPin").fill(pin("helper-kavya"));
        const wait = a.waitForResponse((r) =>
          r.url().endsWith("/pickup/redeem"),
        );
        await press(a, ".helperForm .primary");
        return await wait;
      };
      const good = await redeem();
      const response = await good.json();
      assert.deepEqual(Object.keys(response).sort(), ["gate", "time"]);
      assert.equal(response.time.slice(11, 16), "11:15");
      await stage(a, ".revealed");
      await snap(a, "pass");
      const helper = await screen(
        "/pickup#" +
          (await get(a, "follow")).find((x) => x.topic === "pickup").id,
        390,
      );
      await helper.locator("#recipient").selectOption("kavya");
      await helper.locator("#helperPin").fill(pin("helper-kavya"));
      const replay = helper.waitForResponse((r) =>
        r.url().endsWith("/pickup/redeem"),
      );
      await press(helper, ".helperForm .primary");
      assert.equal((await replay).status(), 403);
      await a.keyboard.press("Escape");
      await a.locator(".revealed").waitFor({ state: "detached" });
      proof("Only Gate 2 and 11:15 returned once. Second redemption refused");
      assert.equal(
        (await say(a, "Remind me an hour before my review")).answer.stage,
        "offer",
      );
      await press(a, ".approveVisit");
      await stage(a, '.followPanel[data-stage="scheduled"]');
      await stage(desk, ".testDeliver");
      await snap(desk, "delivery-desk");
      await press(desk, ".testDeliver");
      await stage(a, ".localMessage");
      assert.match(await a.locator(".localMessage").innerText(), /10:45/);
      const sms = (await get(a, "follow")).filter(
        (j) => j.stage === "delivered",
      );
      assert.equal(sms.length, 1);
      assert.equal(sms[0].due.slice(11, 16), "09:45");
      await saved();
      await snap(a, "sms");
      proof(
        "One scheduled 09:45 test message delivered for 10:45, both histories checked",
      );
    }
  }
  assert.deepEqual(report.errors, []);
  report.pass = true;
} catch (e) {
  report.pass = false;
  console.log(e.stack);
  for (const [p, n] of [
    [a, "a"],
    [b, "b"],
    [desk, "desk"],
  ])
    if (p)
      await p
        .screenshot({ path: ".release/error-" + n + ".png" })
        .catch(() => {});
  process.exitCode = 1;
} finally {
  fs.writeFileSync(
    "evidence/phase8-story-" + mode + ".json",
    JSON.stringify(report, null, 2),
  );
  await browser.close();
}
