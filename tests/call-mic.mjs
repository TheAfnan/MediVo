// End-to-end hands-free speech test. Synthetic WAVs replace only the input
// microphone. Chrome performs recognition. No recognition events are faked.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const base = process.env.PORTAL_URL,
  executablePath = process.env.CHROMIUM_PATH;
if (!base || !executablePath)
  throw Error("Set PORTAL_URL and CHROMIUM_PATH (Chrome 135+)");
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "medivo-call-"));
const fixture = path.join(folder, "turn.wav");
const b = await chromium.launch({
  executablePath,
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + fixture + "%noloop",
  ],
});
const cities = process.env.TEST_PART === "cities";
const opd = cities || process.env.TEST_PART === "opd";
const matches = {
  en: [/GMCH Sector 32, Chandigarh/, /60 min before/],
  hi: [/AIIMS Rishikesh/, /90 min before/],
  mix: [/Institute of Ayurveda, Goa/, /150 min before/],
};
let failures = 0;
for (const lang of ["en", "hi", "mix"]) {
  const p = await b.newPage({
    permissions: ["microphone"],
    ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
    locale: "en-IN",
    viewport: { width: 390, height: 844 },
  });
  try {
    const turns = [];
    let visitDay;
    let uploads = 0;
    p.on("pageerror", (e) => {
      console.log(e.message);
      failures++;
    });
    p.on("request", (r) => {
      if (r.url().includes("/transcribe")) uploads++;
    });
    p.on("response", async (r) => {
      if (!r.url().endsWith("/voice/turn")) return;
      const body = await r.json();
      if (cities && body.answer?.date) visitDay = body.answer.date;
      turns.push([
        r.request().postDataJSON().text,
        opd ? body.answer?.plan?.status : body.answer?.stage,
        body.lang,
      ]);
      console.log(lang, turns.at(-1));
      // Select the next synthetic utterance only after seeing the actual
      // question. With two visits, Medivo may need a spoken choice.
    });
    await p.goto(base, { timeout: 90000 });
    await p.locator(".voiceLaunch").click();
    await p.getByLabel("Speech language").selectOption(lang);
    await p.exposeFunction("provideClip", () => {
      const stage = turns.at(-1)?.[1];
      const complete = opd ? turns.length >= 2 : stage === "scheduled";
      const file =
        cities && !turns.length
          ? "city-" + lang
          : opd
            ? "opd-" + lang + (turns.length ? "-arrive" : "-find")
            : !turns.length
              ? "follow-" + lang + "-reminder"
              : stage === "pick"
                ? "call-second-" + (lang === "en" ? "en" : "hi")
                : "follow-" + lang + "-yes";
      const clip = fs.readFileSync("tests/fixtures/" + file + ".wav");
      const data = Buffer.concat([
        clip.subarray(0, 44),
        Buffer.alloc(22400),
        complete ? Buffer.alloc(0) : clip.subarray(44),
        Buffer.alloc(128000),
      ]);
      data.writeUInt32LE(data.length - 8, 4);
      data.writeUInt32LE(data.length - 44, 40);
      fs.writeFileSync(fixture, data);
      return complete;
    });
    await p.evaluate(() => {
      const play = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (...args) {
        this.playbackRate.value = 4;
        return play.apply(this, args);
      };
      window.inputs = [];
      const get = navigator.mediaDevices.getUserMedia.bind(
        navigator.mediaDevices,
      );
      navigator.mediaDevices.getUserMedia = async (opts) => {
        const complete = await window.provideClip();
        const stream = await get(opts);
        window.inputs.push(stream.getAudioTracks()[0]);
        window.complete = complete;
        return stream;
      };
    });
    await p.locator(".record").click();
    await p.waitForFunction(
      () =>
        (window.inputs.length >= 3 && window.complete) ||
        window.inputs.length >= 5 ||
        document.querySelector(".studio .error"),
      null,
      { timeout: opd ? 100000 : 55000 },
    );
    assert.equal(await p.locator(".studio .error").count(), 0);
    if (opd) {
      if (cities)
        assert.ok(visitDay && new Date(visitDay + "T00:00Z").getUTCDay() === 6);
      const summer =
        cities &&
        lang === "en" &&
        visitDay.slice(5) >= "05-15" &&
        visitDay.slice(5) <= "07-14";
      assert.deepEqual(
        turns.map((x) => x.slice(1)),
        [
          ["weekly", lang],
          [summer ? "late" : "within", lang],
        ],
      );
      assert.match(
        await p.locator(".hospitalPanel h3").innerText(),
        cities ? matches[lang][0] : /Guru Nanak/,
      );
      assert.match(
        await p.locator(".arrivalReport").innerText(),
        summer
          ? /At closing time/
          : cities
            ? matches[lang][1]
            : /60 min before/,
      );
    } else
      assert.deepEqual(
        turns.map((x) => x.slice(1)),
        [
          ...(turns[0]?.[1] === "pick" ? [["pick", lang]] : []),
          ["offer", lang],
          ["scheduled", lang],
        ],
      );
    assert.equal(uploads, 0);
    await p.locator(".endCall").click();
    assert.ok(
      await p.evaluate(() =>
        window.inputs.every((t) => t.readyState === "ended"),
      ),
    );
    console.log(
      "PASS",
      lang,
      opd
        ? "One tap, real recognition, hospital found, arrival checked, tracks released"
        : "one tap, real recognition, spoken replies, reminder scheduled, tracks released",
    );
  } catch (e) {
    failures++;
    console.log(
      lang,
      e.message.slice(0, 300),
      (
        await p
          .locator(".studio")
          .innerText()
          .catch(() => "")
      ).slice(0, 330),
    );
  } finally {
    await p.close();
  }
}
await b.close();
fs.rmSync(folder, { recursive: true, force: true });
assert.equal(failures, 0);
