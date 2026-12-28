import { env, pipeline } from "./transformers.min.js";
// This dedicated worker only fetches versioned, self-hosted static assets.
// Microphone samples and uploaded clips never leave the browser.
env.allowRemoteModels = false;
env.allowLocalModels = true;
env.localModelPath = "/whisper/";
env.useBrowserCache = true;
env.backends.onnx.wasm.wasmPaths = new URL("./", self.location.href).href;
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.proxy = false;
let model;
const loaded = new Map();
function progress(e) {
  if (e.status !== "progress") return;
  loaded.set(e.file, e.loaded);
  const bytes = Array.from(loaded.values()).reduce((n, k) => n + k, 0);
  self.postMessage({ progress: Math.min(99, Math.floor(bytes / 2520000)) });
}
// Transformers.js otherwise defaults multilingual Whisper to English.
// Let the model score its supported language tokens, then force transcription
// (never translation) with timestamps disabled. IDs are from generation_config.
function autoLanguage(ids, scores) {
  const n = ids[0].length;
  if (n <= 3) {
    const row = scores.data;
    const token =
      n === 1
        ? row[50259] > row[50276]
          ? 50259
          : 50276
        : n === 2
          ? 50359
          : 50363;
    row.fill(-Infinity);
    row[token] = 0;
  }
  return scores;
}
self.onmessage = async ({ data: { pcm, mode } }) => {
  try {
    let power = 0,
      peak = 0;
    for (const x of pcm) {
      power += x * x;
      peak = Math.max(Math.abs(x), peak);
    }
    if (!pcm.length || peak < 0.008 || Math.sqrt(power / pcm.length) < 0.0015) {
      self.postMessage({ error: "silence" });
      return;
    }
    model ??= await pipeline(
      "automatic-speech-recognition",
      "onnx-community/whisper-small",
      {
        device: "wasm",
        dtype: "q8",
        progress_callback: progress,
      },
    );
    self.postMessage({ progress: 100 });
    const result = await model(pcm, {
      ...(mode === "auto"
        ? { decoder_input_ids: [50258], logits_processor: [autoLanguage] }
        : { language: mode === "en" ? "english" : "hindi" }),
      task: "transcribe",
      max_new_tokens: Math.min(200, 25 + Math.ceil(pcm.length / 1600)),
      return_timestamps: false,
      num_beams: 1,
      do_sample: false,
    });
    // Normalize common phonetic spellings of clinic terms in the editable
    // draft only. Leave numbers, dates, names and consent untouched.
    const text = result.text
      .trim()
      .replace(/(आ[ईइ] )ट्लिनिक/g, "$1क्लिनिक")
      .replace(/(?:श्|स्)केन(?=\s|$)/g, "स्कैन")
      .replace(/रवीव(?= चाह)/g, "रिव्यू")
      .replace(/चाहीे/g, "चाहिए")
      .replace(/विबाग/g, "विभाग")
      .replace(/मुला कात/g, "मुलाकात");
    if (
      !/[a-zA-Z0-9अ-ह]/.test(text) ||
      /[\u0600-\u06ff]/.test(text) ||
      text.length > 400 ||
      /(.{5,}?)\1{3}/.test(text)
    ) {
      self.postMessage({ error: "unclear_audio" });
      return;
    }
    self.postMessage({
      text,
      language:
        mode === "auto"
          ? /[अ-ह]/.test(text)
            ? /[A-Za-z]|आई क्लिनिक|रिव्यू|बुकिंग|स्कैन|शिफ्ट/.test(text)
              ? "mix"
              : "hi"
            : "en"
          : mode,
      uncertain: true,
    });
  } catch (e) {
    self.postMessage({ error: "speech_down" });
  }
};
