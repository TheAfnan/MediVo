// Run against the standalone public demo build, using the checked-in synthetic
// recordings. Provider events are simulated only in the separate live-mode tests.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import path from "node:path";
import fs from "node:fs";

const base = process.env.PORTAL_URL;
if (!base) throw new Error("Set PORTAL_URL to a test deployment");
const fixture = path.resolve("tests/fixtures/in0.wav");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + fixture + "%noloop",
  ],
});
const errors = [];
async function open(simulate = false) {
  const page = await browser.newPage({
    ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
    permissions: ["microphone"],
    viewport: { width: 390, height: 844 },
  });
  page.setDefaultTimeout(55000);
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("request", (r) => {
    if (/\/whisper\/|\.onnx|\.wasm|\.bin$|transformers\.min/.test(r.url()))
      errors.push("Unexpected model request");
    if (simulate && r.url().includes("/transcribe"))
      errors.push("Unexpected upload during live dictation");
  });
  if (simulate)
    await page.addInitScript(() => {
      window.SpeechRecognition = class {
        start() {
          window.session = this;
          this.onstart();
        }
        abort() {
          this.aborted = true;
        }
        stop() {
          this.onend?.();
        }
      };
    });
  await page.goto(base, { timeout: 120000 });
  await page.locator(".voiceLaunch").click();
  await page.locator(".record:enabled").waitFor();
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  return page;
}
async function provider() {
  const p = await open(true);
  const toggle = p.locator(".liveOption input");
  assert.equal(await toggle.isChecked(), false);
  await toggle.check();
  for (const [mode, words, locale] of [
    ["hi", "कल सुबह आँखों का स्कैन बुक करें", "hi-IN"],
    ["mix", "Kal subah eye scan book kar do", "hi-IN"],
    ["en", "Please book an eye scan tomorrow morning", "en-IN"],
  ]) {
    await p.getByLabel("Speech language").selectOption(mode);
    await p.locator(".record").click();
    await p.locator(".hot").waitFor();
    assert.equal(await p.evaluate(() => window.session.lang), locale);
    await p.evaluate(() =>
      window.session.onresult({
        results: [{ 0: { transcript: "testing" }, isFinal: false }],
      }),
    );
    await p.waitForFunction(
      () => document.querySelector("#caption").value === "testing",
    );
    await p.evaluate(
      (text) =>
        window.session.onresult({
          results: [{ 0: { transcript: text }, isFinal: true }],
        }),
      words,
    );
    await p.locator("#caption:enabled").waitFor();
    assert.equal(await p.locator("#caption").inputValue(), words);
  }
  await p.locator(".record").click();
  await p.locator(".capture button.lightLink").click();
  assert.equal(await p.evaluate(() => window.session.aborted), true);
  await p.locator(".record").click();
  await p.evaluate(() => window.session.onerror({ error: "network" }));
  await p.getByText(/Live dictation is unavailable/).waitFor();
  assert.equal(await toggle.isChecked(), false);
  assert.equal(
    await p.locator("#caption").inputValue(),
    "Please book an eye scan tomorrow morning",
  );
  console.log(
    "PASS simulated provider events for all locales, partial and final results, cancellation, provider failure and draft retention",
  );
  await p.close();
}
async function device() {
  const p = await open(true);
  await p.evaluate(() => {
    window.played = [];
    window.stops = 0;
    window.SpeechSynthesisUtterance = class {
      constructor(text) {
        this.text = text;
      }
    };
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: {
        getVoices: () => [
          { lang: "hi-IN", localService: false },
          { lang: "en-US", localService: true },
          { lang: "en-IN", localService: true },
          { lang: "hi-IN", localService: true },
        ],
        speak: (item) => {
          window.played.push([
            item.voice.lang,
            item.voice.localService,
            item.text,
          ]);
          if (window.voiceFails) item.onerror();
          else item.onstart();
        },
        cancel: () => window.stops++,
      },
    });
  });
  const phrases = [
    ["hi", "आँखों का विभाग कहाँ है", "hi-IN"],
    ["mix", "Eye clinic kaha hai", "hi-IN"],
    ["en", "Where is the eye clinic?", "en-IN"],
  ];
  for (const [index, [lang, text, locale]] of phrases.entries()) {
    await p.getByLabel("Speech language").selectOption(lang);
    await p.locator("#caption").fill(text);
    const turn = p.waitForResponse((r) => r.url().endsWith("/turn"));
    const reply = p.waitForResponse((r) => r.url().endsWith("/speak"));
    const started = Date.now();
    await p.locator(".send").click();
    const answer = await (await turn).json();
    const response = await reply;
    assert.equal(response.status(), 200);
    assert.deepEqual(await response.json(), { message: answer.message });
    await p.waitForFunction((i) => window.played.length > i, index);
    assert.deepEqual(await p.evaluate(() => window.played.at(-1)), [
      locale,
      true,
      answer.message,
    ]);
    console.log(
      "PASS",
      lang,
      "device voice handoff",
      Date.now() - started,
      "ms",
    );
    await p.getByRole("button", { name: "Stop audio" }).click();
    assert.equal(await p.evaluate(() => window.stops), index + 1);
    if (index < phrases.length - 1) {
      await p.getByRole("button", { name: "New request" }).click();
      await p.locator(".record:enabled").waitFor();
    }
  }
  await p.evaluate(() => (window.voiceFails = true));
  const wav = p.waitForResponse(
    (r) =>
      r.url().endsWith("/speak") &&
      r.headers()["content-type"]?.startsWith("audio/wav"),
  );
  await p.locator(".playline button").click();
  assert.equal((await (await wav).body()).subarray(0, 4).toString(), "RIFF");
  console.log("PASS server audio fallback on device voice failure");
  await p.close();
}
async function audio() {
  const p = await open();
  // Always exercise the server audio path even on a developer laptop with installed voices.
  await p.evaluate(() =>
    Object.defineProperty(window, "speechSynthesis", { value: undefined }),
  );
  for (const [file, lang, goal, service] of [
    ["in0", "en", "book", "scan"],
    ["clinic1", "hi", "directory", "eye"],
    ["clinic2", "mix", "directory", "eye"],
  ]) {
    await p.getByLabel("Speech language").selectOption(lang);
    const transcription = p.waitForResponse(
      (r) => r.url().includes("/voice/transcribe?"),
      { timeout: 95000 },
    );
    if (file === "in0") {
      await p.locator(".record").click();
      await p.locator(".hot").waitFor();
      await p.waitForTimeout((fs.statSync(fixture).size - 44) / 32 + 250);
      await p.locator(".record").click();
    } else
      await p
        .locator("input[type=file]")
        .setInputFiles("tests/fixtures/" + file + ".wav");
    const start = Date.now();
    const res = await transcription;
    const data = await res.json();
    console.log(
      "Recognition",
      lang,
      Date.now() - start,
      "ms",
      res.status(),
      data.text || data.error,
    );
    assert.equal(res.status(), 200);
    await p.locator("#caption:enabled").waitFor();
    assert.equal(await p.locator("#caption").inputValue(), data.text);
    const turn = p.waitForResponse((r) => r.url().endsWith("/turn"));
    const reply = p.waitForResponse((r) => r.url().endsWith("/speak"), {
      timeout: 65000,
    });
    await p.locator(".send").click();
    const actual = await (await turn).json();
    const voice = await reply;
    const bytes = await voice.body();
    assert.ok(
      voice.ok() &&
        bytes.length > 4000 &&
        bytes.subarray(0, 4).toString() === "RIFF",
    );
    assert.equal(actual.lang, lang);
    assert.equal(actual.fields.intent, goal);
    assert.equal(actual.fields.service, service);
    console.log("PASS", lang, goal, service, "spoken reply", bytes.length);
    const reset = p.getByRole("button", { name: "New request" });
    if (await reset.count()) {
      await reset.click();
      await p.locator(".record:enabled").waitFor();
    }
  }
}
try {
  const part = process.env.TEST_PART;
  if (!part || part === "provider") await provider();
  if (!part || part === "device") await device();
  if (!part || part === "audio") await audio();
  assert.deepEqual(errors, []);
  console.log("PASS no browser model downloads or script errors");
} finally {
  await browser.close();
}
