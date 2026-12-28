/// <reference types="vite/client" />
export const hosted = import.meta.env.MODE === "portal";

let recognizer: Worker | undefined;
let release: number | undefined;
function stop() {
  recognizer?.terminate();
  recognizer = undefined;
  window.clearTimeout(release);
}
export async function transcribeBrowser(
  wav: Blob,
  mode: string,
  signal: AbortSignal,
  progress: (percentage: number) => void,
) {
  // AudioDesk normalizes both inputs to mono PCM16 WAV at 16 kHz.
  const input = new Int16Array(await wav.arrayBuffer(), 44);
  signal.throwIfAborted();
  const pcm = Float32Array.from(input, (s) => s / 32768);
  const workerPath = "/whisper/dictation.js";
  window.clearTimeout(release);
  const worker = (recognizer ??= new Worker(workerPath, { type: "module" }));
  return new Promise<{
    text: string;
    language: "mix" | "hi" | "en";
    uncertain: boolean;
  }>((resolve, reject) => {
    const clear = () => {
      signal.removeEventListener("abort", abort);
      worker.onerror = worker.onmessage = worker.onmessageerror = null;
      release = window.setTimeout(stop, 90000);
    };
    function abort() {
      clear();
      stop();
      reject(new Error("speech_down"));
    }
    worker.onerror = worker.onmessageerror = abort;
    signal.addEventListener("abort", abort, { once: true });
    worker.onmessage = ({ data }) => {
      if (typeof data.progress === "number") return progress(data.progress);
      clear();
      if (data.error) {
        if (data.error === "speech_down") stop();
        reject(new Error(data.error));
      } else resolve(data);
    };
    worker.postMessage({ pcm, mode }, [pcm.buffer]);
  });
}
