// Optional integration test. Sends ONLY the checked-in synthetic fixtures
// through an installed Chrome's real Web Speech provider. No user microphone.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const base = process.env.PORTAL_URL;
const executablePath = process.env.CHROMIUM_PATH;
if (!base || !executablePath)
  throw new Error(
    "Set PORTAL_URL and CHROMIUM_PATH to a Chrome with a speech provider",
  );
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "medivo-mic-"));
const cases = [
  ["en", "clinic0", "directory", "eye"],
  ["hi", "clinic1", "directory", "eye"],
  ["mix", "clinic2", "directory", "eye"],
  ["en", "in0", "book", "scan"],
  ["hi", "appointment3", "book", "scan"],
  ["mix", "appointment6", "book", "scan"],
];
let failures = 0;
for (const [lang, name, intent, service] of cases) {
  if (process.env.SAMPLES && !process.env.SAMPLES.split(",").includes(name))
    continue;
  const clip = fs.readFileSync("tests/fixtures/" + name + ".wav");
  // Give the native audio service time to open, then let it hear trailing silence.
  const sample = Buffer.concat([
    clip.subarray(0, 44),
    Buffer.alloc(22400),
    clip.subarray(44),
    Buffer.alloc(128000),
  ]);
  sample.writeUInt32LE(sample.length - 8, 4);
  sample.writeUInt32LE(sample.length - 44, 40);
  const fixture = path.join(folder, name + ".wav");
  fs.writeFileSync(fixture, sample);
  const b = await chromium.launch({
    executablePath,
    args: [
      "--use-fake-device-for-media-stream",
      "--use-file-for-fake-audio-capture=" + fixture + "%noloop",
    ],
  });
  try {
    const p = await b.newPage({
      ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
      permissions: ["microphone"],
      viewport: { width: 390, height: 844 },
    });
    p.setDefaultTimeout(30000);
    let uploaded = false;
    p.on("request", (r) => {
      if (r.url().includes("/voice/transcribe")) uploaded = true;
    });
    await p.goto(base, { timeout: 120000 });
    await p.locator(".voiceLaunch").click();
    await p.locator(".record:enabled").waitFor();
    assert.equal(await p.getByLabel("Live dictation").isChecked(), true);
    await p.getByLabel("Speech language").selectOption(lang);
    await p.evaluate(async () => {
      // Observe the actual microphone signal at 1024-frame resolution. Do not
      // substitute transcripts, trigger speech events, or change the recognizer.
      const time = (window.times = {});
      const ctx = new AudioContext();
      await ctx.audioWorklet.addModule("/mic.js");
      const get = navigator.mediaDevices.getUserMedia.bind(
        navigator.mediaDevices,
      );
      navigator.mediaDevices.getUserMedia = async (opts) => {
        const stream = await get(opts);
        window.track = stream.getAudioTracks()[0];
        window.monitor = new AudioWorkletNode(ctx, "medivo-capture", {
          numberOfOutputs: 0,
        });
        monitor.port.onmessage = (e) => {
          if (e.data.some((v) => Math.abs(v) > 0.005))
            time.last = performance.now();
        };
        ctx.createMediaStreamSource(stream).connect(monitor);
        return stream;
      };
      const send = window.fetch.bind(window);
      window.fetch = (url, opts) => {
        if (String(url).endsWith("/voice/turn")) time.sent = performance.now();
        return send(url, opts);
      };
      new MutationObserver(() => {
        if (!time.visible && document.querySelector(".voiceReply.answered p"))
          time.visible = performance.now();
      }).observe(document.body, { childList: true, subtree: true });
      // Exercise the server's audible fallback even when Chrome has a local voice.
      Object.defineProperty(window, "speechSynthesis", { value: undefined });
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (...args) {
        start.apply(this, args);
        if (
          this.context.state === "running" &&
          this.buffer
            ?.getChannelData(0)
            .some((sample) => Math.abs(sample) > 0.001)
        )
          time.audio = performance.now();
      };
      window.wake = () => ctx.resume();
    });
    await p.locator(".record").click();
    await p.evaluate(() => window.wake());
    const result = await p.waitForResponse(
      (r) => r.url().endsWith("/voice/turn"),
      { timeout: 15000 },
    );
    const answer = await result.json();
    await p.waitForFunction(
      () => window.times.audio && window.times.visible,
      null,
      { timeout: 12000 },
    );
    const timings = await p.evaluate(() => ({
      end: window.track.readyState,
      ...window.times,
    }));
    assert.equal(timings.end, "ended");
    assert.ok(timings.last && timings.last < timings.sent);
    const delays = Object.fromEntries(
      ["sent", "visible", "audio"].map((k) => [
        k,
        Math.round(timings[k] - timings.last),
      ]),
    );
    console.log(
      name,
      lang,
      JSON.stringify({
        heard: result.request().postDataJSON().text,
        ...delays,
        intent: answer.fields?.intent,
        service: answer.fields?.service,
      }),
    );
    assert.equal(uploaded, false);
    assert.equal(answer.lang, lang);
    assert.equal(answer.fields.intent, intent);
    assert.equal(answer.fields.service, service);
    if (intent === "book") assert.equal(answer.answer.stage, "offer");
  } catch (e) {
    failures++;
    console.log("CHECK", lang, name, e.message.slice(0, 240));
  } finally {
    await b.close();
    fs.unlinkSync(fixture);
  }
}
fs.rmdirSync(folder);
if (failures) process.exitCode = 1;
