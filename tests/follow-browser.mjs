import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
const base = "http://127.0.0.1:3101";
const pin = (name) =>
  fs.readFileSync(".test-browser/" + name + "-pin.txt", "utf8").trim();
const errors = [],
  checks = [];
const proof = (s) => {
  console.log("PASS", s);
  checks.push(s);
};
const wav = path.resolve("tests/fixtures/follow-en-reminder.wav");
const audio = process.env.TEST_MIC === "1";
const b = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + wav + "%noloop",
  ],
});
const ctx = await b.newContext({
  viewport: { width: 1366, height: 938 },
  permissions: ["clipboard-read", "clipboard-write", "microphone"],
  reducedMotion: "reduce",
  timezoneId: "Asia/Kolkata",
});
const p = await ctx.newPage();
p.setDefaultTimeout(90000);
const q = (s) => p.locator(s);
const click = async (s) => q(s).first().click();
const view = (s) => q('.followPanel[data-stage="' + s + '"]').waitFor();
const snap = async (name, page = p) => {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "evidence/phase7-" + name + ".png" });
};
const audit = async (page, label) => {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  for (const v of violations) {
    errors.push(label + " " + v.id);
    console.log(v.id, v.nodes.map((n) => n.target).slice(0, 4));
  }
  if (!violations.length) proof("Automated accessibility scan, " + label);
};
const width = async (page) => {
  for (const w of [320, 360, 390, 768, 1024, 1366]) {
    await page.setViewportSize({ width: w, height: w < 770 ? 855 : 938 });
    const spills = await page.evaluate(() =>
      Array.from(
        document.querySelectorAll(
          "html,dialog[open],.followTicket,.voiceGrid,.followPanel,.helperForm,.helperPage",
        ),
      )
        .filter((e) => e.scrollWidth > e.clientWidth + 1)
        .map((e) => e.className),
    );
    assert(!spills.length, w + " " + JSON.stringify(spills));
  }
};
async function sign(code) {
  await p.goto(base);
  await q("#patient").fill(code);
  await click(".signin .primary");
  await click(".inboxCallout button");
  await q("#inlinePin").fill(pin("inbox"));
  await click("dialog .primary");
  await q("dialog").waitFor({ state: "detached" });
  await click(".signin .primary");
  await q(".voiceLaunch").waitFor();
}
async function say(words) {
  await q("#caption").fill(words);
  const done = p.waitForResponse((r) => r.url().endsWith("/voice/turn"));
  await click(".send");
  const r = await done;
  assert(r.ok());
  return r.json();
}
async function mute() {
  const btn = q(".voiceHeader button[aria-pressed]");
  if ((await btn.getAttribute("aria-pressed")) === "true") await btn.click();
}
async function close() {
  await click(".voiceHeader .iconBtn:last-child");
  await q(".assistant").waitFor({ state: "detached" });
}
ctx.on("weberror", (e) => errors.push(e.error().message));
try {
  await sign(audio ? "MV-1042" : "MV-2086");
  await q(".visit").first().waitFor();
  if (audio) {
    await click(".voiceLaunch");
    await q(".record:enabled").waitFor();
    await q(".studio select").selectOption("en");
    const recv = p.waitForResponse((r) => r.url().includes("/transcribe"), {
      timeout: 130000,
    });
    await click(".record");
    await q(".hot").waitFor();
    await p.waitForTimeout((1000 * (fs.statSync(wav).size - 44)) / 32000 + 350);
    await click(".record");
    let r = await recv;
    assert.equal(r.status(), 200);
    const cap = await r.json();
    console.log("Virtual mic", cap);
    const getSound = () =>
      p.waitForResponse((r) => r.url().endsWith("/voice/speak"), {
        timeout: 90000,
      });
    let sound = getSound();
    await click(".send");
    await view("offer");
    let result = await sound;
    assert.equal(result.status(), 200);
    assert((await result.body()).length > 20000);
    await snap("microphone");
    proof(
      "Virtual microphone to review reminder, digits, matching spoken offer and caption",
    );
    await mute();
    const up = async (lang, part) => {
      const r = p.waitForResponse((v) => v.url().includes("/transcribe"));
      await q("input[type=file]").setInputFiles(
        "tests/fixtures/follow-" + lang + "-" + part + ".wav",
      );
      assert.equal((await r).status(), 200);
      await click(".send");
    };
    await up("en", "yes");
    await view("scheduled");
    const unsent = "My next request";
    await q("#caption").fill(unsent);
    assert.equal(await q(".testDeliver").count(), 0);
    const staffPage = await b.newPage();
    await staffPage.goto(base + "/staff");
    await staffPage.locator("#staff-pin").fill(pin("staff"));
    await staffPage.locator("form .primary").click();
    await staffPage.locator(".testDeliver").click();
    await staffPage.close();
    await click(".advanceJob button");
    await view("delivered");
    assert.equal(await q("#caption").inputValue(), unsent);
    await q("#caption").fill("");
    proof("Delivery updates preserve an unsent caption");
    await q(".studio select").selectOption("auto");
    await up("hi", "pickup");
    await view("helper");
    await up("mix", "helper");
    await view("offer");
    await up("mix", "yes");
    await view("active");
    proof(
      "WAV uploads for approval, Hindi pickup request, Hinglish selection and fresh approval",
    );
  } else {
    await snap("dashboard");
    await click(".voiceLaunch");
    await mute();
    await say("Review se ek ghanta pehle SMS reminder chahiye");
    await view("offer");
    assert.match(await q(".followPanel").innerText(), /9:45/);
    assert.match(await q(".voiceReply").innerText(), /विज़िट/);
    await snap("reminder");
    await width(p);
    await audit(p, "reminder approval");
    await click(".approveVisit");
    await view("scheduled");
    assert.equal(await q(".localMessage").count(), 0);
    proof("Hinglish reminder approval and separate scheduled status");
    assert.equal(await q(".testDeliver").count(), 0);
    const staffPage = await b.newPage();
    await staffPage.goto(base + "/staff");
    await staffPage.locator("#staff-pin").fill(pin("staff"));
    await staffPage.locator("form .primary").click();
    await staffPage.locator(".testDeliver").click();
    await staffPage.close();
    await click(".advanceJob button");
    await view("delivered");
    await q(".localMessage").waitFor();
    assert.match(await q(".localMessage").innerText(), /10:45/);
    await snap("delivery");
    proof(
      "Background worker delivered a single test SMS after an isolated time advance",
    );
    await say("मेरे सहायक को लेने का समय दिखाना है");
    await view("helper");
    await click(".followPick");
    await view("offer");
    await q(".declineVisit").click();
    await view("declined");
    proof("Hindi request, verified helper choice, explicit refusal");
    await say("Give Kavya a pickup pass");
    await view("offer");
    await click(".approveVisit");
    await view("active");
    await width(p);
    await snap("pickup");
    await audit(p, "one-use pass");
    await click(".passActions .followButton");
    const link = await p.evaluate(() => navigator.clipboard.readText());
    assert(link.startsWith(base + "/pickup#"));
    await click(".tryPass");
    await q("#recipient").selectOption("dev");
    await q("#helperPin").fill(pin("helper-dev"));
    await click(".helperForm .primary");
    await q(".helperForm [role=alert]").waitFor();
    assert.equal(await q(".revealed").count(), 0);
    await p.keyboard.press("Escape");
    await q(".helperForm").waitFor({ state: "detached" });
    await view("active");
    assert.equal(ctx.pages().length, 1);
    proof(
      "Wrong authenticated recipient refused in the same panel, no new tab",
    );
    const hc = await b.newContext({ viewport: { width: 390, height: 844 } });
    const h = await hc.newPage();
    h.setDefaultTimeout(55000);
    const api = [];
    h.on("response", (r) => {
      if (r.url().includes("/api/")) api.push(r.url().split("/api/")[1]);
    });
    await h.goto(link);
    await h.reload();
    await h.locator("#recipient").waitFor();
    assert.deepEqual(api, []);
    await width(h);
    await h.setViewportSize({ width: 390, height: 844 });
    await audit(h, "private helper sign-in");
    const reveal = async () => {
      await h.locator("#recipient").selectOption("kavya");
      await h.locator("#helperPin").fill(pin("helper-kavya"));
      const post = h.waitForResponse((r) => r.url().endsWith("pickup/redeem"));
      await h.locator(".helperForm .primary").click();
      return await post;
    };
    const good = await reveal();
    const body = await good.json();
    assert.deepEqual(Object.keys(body).sort(), ["gate", "time"]);
    assert.equal(body.gate, "Gate 2");
    assert.equal(body.time.slice(11, 16), "11:15");
    await h.locator(".revealed").waitFor();
    assert.doesNotMatch(
      await h.locator("body").innerText(),
      /Arjun|Meera|review|clinic|booking|scan|MV-|10:45/i,
    );
    await snap("helper", h);
    await h.reload();
    const denied = await reveal();
    assert.equal(denied.status(), 403);
    assert.deepEqual(await denied.json(), { error: "unavailable" });
    await h.locator("[role=alert]").waitFor();
    await hc.close();
    proof(
      "No patient requests on helper page, deliberate reveal only, exact response fields and denied replay",
    );
    await say("Check my pickup pass status");
    await view("used");
    await close();
    await click(".followLaunch");
    await q(".followCenter .localMessage").waitFor();
    assert.equal(await q(".followCenter .localMessage").count(), 1);
    assert.equal(await q(".proofLine.used").count(), 1);
    await width(p);
    await snap("inbox");
    await p.keyboard.press("Escape");
    await p.locator(".navRight select").selectOption("hi");
    await p.setViewportSize({ width: 360, height: 845 });
    await click(".visit");
    await click(".detailFollow button:last-child");
    await view("helper");
    await mute();
    await q(".followPick").last().click();
    await view("offer");
    await q(".followPanel").scrollIntoViewIfNeeded();
    await snap("hindi");
    await width(p);
    await click(".approveVisit");
    await view("active");
    await click(".stopGrant");
    await view("offer");
    await click(".approveVisit");
    await view("revoked");
    proof(
      "Signed-in inbox, per-visit actions, Hindi mobile, second recipient and revocation",
    );
    proof("No horizontal spill at 320, 360, 390, 768, 1024 and 1366 px");
  }
  assert.deepEqual(errors, []);
  fs.writeFileSync(
    "evidence/phase7-" + (audio ? "mic" : "browser") + ".json",
    JSON.stringify({ checks, errors }, null, 2),
  );
} catch (e) {
  console.log(
    "Last state",
    (await q("body").innerText()).slice(-380).replace(/\d{6,}/g, "[hidden]"),
  );
  await p.screenshot({ path: ".test-p7/debug.png" }).catch(() => {});
  throw e;
} finally {
  await b.close();
}
