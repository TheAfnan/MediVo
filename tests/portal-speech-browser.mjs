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
    locale: "en-IN",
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
          window.starts = (window.starts || 0) + 1;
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
  const toggle = p.getByLabel("Live dictation");
  assert.equal(await toggle.isChecked(), true);
  await p.getByLabel("Review before sending").check();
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
  for (const [first, second, chosen] of [
    [
      "Where is the iconic",
      "Where is the eye clinic",
      "Where is the eye clinic",
    ],
    [
      "Remind me 1 hour before my with you",
      "Remind me 1 hour before my review",
      "Remind me 1 hour before my review",
    ],
    [
      "Remind me 1 hour before my with you",
      "Remind me 2 hours before my review",
      "Remind me 1 hour before my with you",
    ],
    ["Book a can at 9", "Book a scan at 9", "Book a scan at 9"],
    ["Book a can at 9", "Book a scan at 10", "Book a can at 9"],
    ["Do not book a can", "Book a scan", "Do not book a can"],
  ]) {
    await p.locator(".record").click();
    await p.locator(".hot").waitFor();
    await p.evaluate(
      ([a, b]) =>
        window.session.onresult({
          results: [
            {
              0: { transcript: a },
              1: { transcript: b },
              length: 2,
              isFinal: true,
            },
          ],
        }),
      [first, second],
    );
    await p.locator("#caption:enabled").waitFor();
    assert.equal(await p.locator("#caption").inputValue(), chosen);
  }
  await p.locator("#caption").fill("Please book an eye scan tomorrow morning");
  await p.locator(".record").click();
  await p.locator(".hot").waitFor();
  await p.locator(".capture button.lightLink").click();
  assert.equal(await p.evaluate(() => window.session.aborted), true);
  await p.locator(".record").click();
  await p.locator(".hot").waitFor();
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
// Only the provider result is injected. Both requests go to the real demo,
// and Web Audio must start a decoded, non-silent buffer in a running context.
async function fast() {
  const p = await open(true);
  assert.equal(await p.getByLabel("Live dictation").isChecked(), true);
  assert.equal(await p.getByLabel("Review before sending").isChecked(), false);
  assert.equal(await p.getByLabel("Speech language").inputValue(), "en");
  let submissions = 0;
  p.on("request", (req) => {
    if (
      req.url().endsWith("/voice/turn") &&
      req.postDataJSON().action === "send"
    )
      submissions++;
  });
  await p.evaluate(() => {
    Object.defineProperty(window, "speechSynthesis", { value: undefined });
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      start.apply(this, args);
      if (
        this.context.state === "running" &&
        this.buffer
          ?.getChannelData(0)
          .some((sample) => Math.abs(sample) > 0.001)
      ) {
        window.mark.audio = Math.round(performance.now() - window.mark.t);
      }
    };
    new MutationObserver(() => {
      if (
        window.mark &&
        !window.mark.text &&
        document.querySelector(".voiceReply.answered p")?.textContent
      ) {
        window.mark.text = Math.round(performance.now() - window.mark.t);
      }
    }).observe(document.body, {
      subtree: true,
      childList: true,
      characterData: true,
    });
  });
  let i = 0;
  for (let run = 0; run < Number(process.env.ROUNDS || 1); run++) {
    for (const [lang, words, consent] of [
      ["en", "Book an eye scan tomorrow morning", "yes confirm"],
      ["hi", "कल सुबह आँखों का स्कैन बुक करें", "हाँ"],
      ["mix", "Kal subah eye scan book kar do", "haan confirm kar do"],
    ]) {
      await p.getByLabel("Speech language").selectOption(lang);
      await p.locator(".record:enabled").click();
      await p.locator(".hot").waitFor();
      await p.evaluate(() =>
        window.session.onresult({
          results: [{ 0: { transcript: "interim" }, isFinal: false }],
        }),
      );
      await p.waitForFunction(
        () => document.querySelector(".callCaption")?.innerText === "interim",
      );
      assert.equal(submissions, i);
      const turn = p.waitForResponse((r) => r.url().endsWith("/voice/turn"));
      const speech = p.waitForResponse((r) => r.url().endsWith("/voice/speak"));
      await p.evaluate((transcript) => {
        window.mark = { t: performance.now() };
        window.session.onresult({
          results: [{ 0: { transcript }, isFinal: true }],
        });
      }, words);
      const result = await turn;
      assert.equal(result.status(), 200);
      assert.equal(result.request().postDataJSON().first_dictation, "true");
      const d = await result.json();
      assert.equal(d.lang, lang);
      assert.equal(d.fields.intent, "book");
      assert.equal(d.fields.service, "scan");
      assert.equal(d.answer.stage, "offer");
      assert.equal((await speech).status(), 200);
      await p.waitForFunction(() => window.mark.audio && window.mark.text);
      const { text, audio } = await p.evaluate(() => window.mark);
      assert.equal(submissions, ++i);
      console.log(
        "PASS final caption → reply (ms)",
        lang,
        JSON.stringify({ text, audio }),
      );
      // Ending a call during speech cannot leave a listener behind.
      await p.locator(".endCall").click();
      await p.getByLabel("Review before sending").check();
      await p.locator(".record:enabled").click();
      await p.locator(".hot").waitFor();
      await p.evaluate(
        (transcript) =>
          window.session.onresult({
            results: [{ 0: { transcript }, isFinal: true }],
          }),
        consent,
      );
      await p.locator("#caption:enabled").waitFor();
      assert.equal(await p.locator("#caption").inputValue(), consent);
      assert.equal(submissions, i);
      await p.getByLabel("Review before sending").uncheck();
      await p.getByRole("button", { name: "New request" }).click();
      await p.locator(".record:enabled").waitFor();
      await p.locator(".voiceReply.answered").waitFor({ state: "detached" });
    }
  }
  await p.getByLabel("Live dictation").uncheck();
  await p.getByRole("button", { name: "Close", exact: true }).click();
  await p.locator(".voiceLaunch").click();
  await p.locator(".record:enabled").waitFor();
  assert.equal(await p.getByLabel("Live dictation").isChecked(), false);
  await p.close();
  console.log(
    "PASS no partial sends, no automatic approval and opt-out persists",
  );
}

async function call(lang, patient = "Riya") {
  const p = await open(true);
  if (patient !== "Meera") {
    await p.getByRole("button", { name: "Close", exact: true }).click();
    await p.locator(".userToggle").click();
    await p.locator(".menu button").click();
    await p.locator(".directProfile").filter({ hasText: patient }).click();
    await p.locator(".voiceLaunch").click();
  }
  p.setDefaultTimeout(20000);
  await p.getByLabel("Speech language").selectOption(lang);
  await p.evaluate(() => {
    window.violations = [];
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      if (!window.session?.aborted)
        window.violations.push("recognizer active during TTS");
      this.playbackRate.value = 9;
      window.playbacks = (window.playbacks || 0) + 1;
      const before = window.starts;
      this.addEventListener("ended", () => {
        if (window.starts !== before)
          window.violations.push("listening before reply ended");
      });
      start.apply(this, args);
    };
  });
  const turns = [];
  p.on("request", (r) => {
    if (r.url().endsWith("/voice/turn")) turns.push(r.postDataJSON());
  });
  await p.locator(".record").click();
  const ready = async () => {
    await p.locator(".callBar.hot").waitFor();
  };
  async function result(transcript, confidence = 0.96, isFinal = true) {
    await ready();
    await p.evaluate(
      ({ transcript, confidence, isFinal }) =>
        window.session.onresult({
          results: [{ 0: { transcript, confidence }, isFinal, length: 1 }],
        }),
      { transcript, confidence, isFinal },
    );
  }
  async function speak(text, stage) {
    await ready();
    const reply = p.waitForResponse((r) => r.url().endsWith("/voice/turn"));
    await result(text);
    const response = await reply;
    assert.equal(response.status(), 200);
    const d = await response.json();
    if (stage)
      assert.equal(
        d?.answer?.stage,
        stage,
        JSON.stringify([text, d?.message, d?.answer?.stage]),
      );
    if (d) assert.equal(d.lang, lang);
    await ready();
    return d;
  }
  async function done(words) {
    await result(words);
    await p.locator(".record:enabled").waitFor();
    const count = await p.evaluate(() => window.starts);
    await p.waitForTimeout(400);
    assert.equal(await p.evaluate(() => window.starts), count);
    assert.deepEqual(await p.evaluate(() => window.violations), []);
    assert.equal(await p.evaluate(() => window.session.aborted), true);
    await p.close();
  }
  await ready();
  return { p, result, speak, ready, turns, done };
}
async function conversation() {
  for (const [lang, book, change, cancel, consent, again, newRequest, bye] of [
    [
      "en",
      "Book an eye scan tomorrow morning",
      "Move my scan to tomorrow afternoon",
      "Cancel my scan",
      "Yes, confirm.",
      "Repeat that",
      "New request",
      "End call",
    ],
    [
      "hi",
      "कल सुबह आँखों का स्कैन बुक करना है",
      "मेरे स्कैन का समय कल दोपहर में बदल दीजिए",
      "मेरा स्कैन रद्द कर दीजिए",
      "हाँ, पुष्टि करें।",
      "दोबारा बोलो",
      "नया सवाल",
      "कॉल बंद करो",
    ],
    [
      "mix",
      "Kal subah eye scan book kar do",
      "Mera scan kal dopahar shift kar do",
      "Mera scan cancel kar do",
      "haan confirm kar do",
      "dobara bolo",
      "naya sawaal",
      "call band karo",
    ],
  ]) {
    const { p, result, speak, ready, turns, done } = await call(lang);
    for (const [text, action] of [
      [book, "confirmed"],
      [change, "rescheduled"],
      [cancel, "cancelled"],
    ]) {
      const d = await speak(text, "offer");
      const n = turns.length;
      if (action === "confirmed") {
        assert.equal(turns[0].first_dictation, "true");
        await result(consent, 1, false);
        assert.equal(await p.locator(".callCaption").innerText(), consent);
        await p.evaluate(() => window.session.onerror({ error: "no-speech" }));
        await ready();
        await result(consent, 0.18);
        await ready();
        await result(again);
        await ready();
        assert.equal(await p.evaluate(() => window.playbacks), 3);
        assert.equal(turns.length, n);
      }
      const saved = await speak(consent, "saved");
      assert.equal(saved.answer.action, action);
      assert.equal(turns.at(-1).task_id, d.task_id);
      assert.equal(turns.at(-1).version, String(d.version));
      assert.equal(turns.at(-1).first_dictation, undefined);
      if (saved.repeat) {
        const time = saved.answer.slot.starts.slice(11, 16);
        const [h, m] = time.split(":");
        const check = await speak(
          (Number(h) % 12 || 12) + ":" + m + (Number(h) < 12 ? " AM" : " PM"),
        );
        assert.equal(turns.at(-1).action, "repeat");
        assert.equal(check.repeat.status, "matched");
      }
    }
    await speak(newRequest);
    assert.equal(turns.at(-1).action, "new");
    assert.equal(
      await p.evaluate(
        () => document.querySelector("dialog").scrollWidth <= innerWidth,
      ),
      true,
    );
    await done(bye);
    console.log(
      "PASS",
      lang,
      "one tap → offer, uncertain & partial consent, silence, replay, book, repeat time, move, cancel, new request, end",
    );
  }
}

async function privateSwap() {
  for (const [lang, request, partner, start, approve, pass, yes] of [
    [
      "en",
      "Swap my review for the morning",
      "Swap my review for a noon slot",
      "start matching",
      "I accept the swap",
      "Give Kavya a pickup pass for my review",
      "yes confirm",
    ],
    [
      "hi",
      "सुबह के लिए मुलाकात की अदला बदली करें",
      "मुलाकात की अदला बदली करें दोपहर बारह बजे",
      "हां पुष्टि करें",
      "हाँ, मैं सहमत हूँ",
      "काव्या को रिव्यू का पिकअप पास दे दो",
      "हां पुष्टि करें",
    ],
    [
      "mix",
      "Mera review subah swap kar do",
      "Mera review lunch time pe swap kar do",
      "haan",
      "haan swap confirm kar do",
      "Kavya ko review ka pickup pass bhejo",
      "haan confirm kar do",
    ],
  ]) {
    const { p, speak, done, ready, turns } = await call(lang, "Meera");
    const changeUser = async (name) => {
      await p.locator(".endCall").click();
      await p.getByRole("button", { name: "Close", exact: true }).click();
      await p.locator(".userToggle").click();
      await p.locator(".menu button").click();
      await p.locator(".directProfile").filter({ hasText: name }).click();
      await p.locator(".voiceLaunch").click();
      await p.getByLabel("Speech language").selectOption(lang);
      await p.locator(".record").click();
      await ready();
    };
    await speak(request, "preferences");
    await speak(start, "waiting");
    await changeUser("Arjun");
    await speak(partner, "preferences");
    const other = await speak(start, "offered");
    await speak(approve, "accepted");
    assert.equal(turns.at(-1).swap_token, other.answer.token);
    await changeUser("Meera");
    const saved = await speak(approve, "verified");
    assert.notEqual(turns.at(-1).swap_token, other.answer.token);
    assert.equal(saved.answer.starts.slice(11, 16), "10:45");
    assert.equal((await speak("10:45 AM")).repeat.status, "matched");
    await speak(pass, "offer");
    const grant = await speak(yes, "active");
    assert.equal(grant.answer.helper, "kavya");
    await done("End call");
    console.log(
      "PASS",
      lang,
      "spoken swap preferences, two independent approvals, time verification and pickup pass",
    );
  }
}

async function safety() {
  const { p, turns, result, ready } = await call("en", "Meera");
  await result("Switch to Hindi");
  await ready();
  assert.equal(await p.evaluate(() => window.session.lang), "hi-IN");
  await result("हिंग्लिश में बोलो");
  await ready();
  assert.equal(await p.getByLabel("Speech language").inputValue(), "mix");
  await result("इंग्लिश में बोलो");
  await ready();
  assert.match(await p.evaluate(() => window.session.lang), /^en-/);
  await p.evaluate(() => {
    window.late = window.session.onresult;
    Object.defineProperty(document, "hidden", {
      value: true,
      configurable: true,
    });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await p.locator(".record:enabled").waitFor();
  assert.equal(await p.evaluate(() => window.session.aborted), true);
  await p.evaluate(() => {
    window.late({ results: [{ 0: { transcript: "yes" }, isFinal: true }] });
    delete document.hidden;
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await p.waitForTimeout(600);
  assert.equal(turns.length, 0);
  assert.equal(await p.locator(".callBar").count(), 0);
  await p.locator(".record").click();
  await ready();
  await p.evaluate(() => window.session.onerror({ error: "not-allowed" }));
  await p.locator(".record:enabled").waitFor();
  await p.waitForTimeout(600);
  assert.equal(await p.locator(".callBar").count(), 0);
  await p.locator(".record").click();
  await ready();
  await result("Pause call");
  await p.getByText("Call interrupted").waitFor();
  assert.equal(turns.length, 0);
  await p.close();
  console.log(
    "PASS language changes, hidden tab, late transcript, permission denial and pause",
  );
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
  await p.getByLabel("Speech language").selectOption("hi");
  const voices = p.getByLabel("Reply voice");
  await voices.waitFor();
  assert.equal(await voices.inputValue(), "medivo");
  await p.locator("#caption").fill("आँखों का विभाग कहाँ है");
  const serverReply = p.waitForResponse((r) => r.url().endsWith("/speak"));
  await p.locator(".send").click();
  assert.equal(
    (await (await serverReply).body()).subarray(0, 4).toString(),
    "RIFF",
  );
  assert.deepEqual(await p.evaluate(() => window.played), []);
  await p.getByRole("button", { name: "New request" }).click();
  await voices.selectOption("device");
  console.log("PASS neural playback by default with local voices installed");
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
  if (await p.getByLabel("Live dictation").count())
    await p.getByLabel("Live dictation").uncheck();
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
  if (!part || part === "call") {
    await conversation();
    await safety();
  }
  if (!part || part === "swap") await privateSwap();
  if (!part || part === "fast") await fast();
  if (!part || part === "provider") await provider();
  if (!part || part === "device") await device();
  if (!part || part === "audio") await audio();
  assert.deepEqual(errors, []);
  console.log("PASS no browser model downloads or script errors");
} finally {
  await browser.close();
}
