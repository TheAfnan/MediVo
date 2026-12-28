/// <reference types="vite/client" />
export const hosted = import.meta.env.MODE === "portal";

// The browser provider is opt-in only. Never silently switch providers, send
// intermediate text, or activate a new recording after permission is denied.
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onstart: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  onresult:
    | ((event: {
        results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }>;
      }) => void)
    | null;
  start(): void;
  abort(): void;
  stop(): void;
}
type Constructor = new () => Recognition;
const api = window as Window & {
  SpeechRecognition?: Constructor;
  webkitSpeechRecognition?: Constructor;
};
const Engine = api.SpeechRecognition ?? api.webkitSpeechRecognition;
export const supportsLive = hosted && !!Engine && window.isSecureContext;
export function liveDictation(
  lang: "en" | "hi" | "mix",
  signal: AbortSignal,
  ready: () => void,
  update: (text: string) => void,
  done: (text: string, error?: string) => void,
) {
  if (!Engine) throw new Error("browser_down");
  const recognition = new Engine();
  recognition.lang = lang === "en" ? "en-IN" : "hi-IN";
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;
  let closed = false;
  let final = "";
  let timeout: number;
  const stop = () => {
    if (closed) return;
    try {
      recognition.stop();
    } catch {
      finish("browser_down");
      return;
    }
    if (!closed) shorten(5000);
  };
  function shorten(delay: number) {
    clearTimeout(timeout);
    timeout = window.setTimeout(() => finish("browser_down"), delay);
  }
  function abort() {
    finish("cancelled");
  }
  function finish(error?: string) {
    if (closed) return;
    closed = true;
    window.clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
    recognition.onstart =
      recognition.onerror =
      recognition.onend =
      recognition.onresult =
        null;
    try {
      recognition.abort();
    } catch {
      /* already released by the browser */
    }
    if (!signal.aborted)
      done(final, error || (!final ? "no_words" : undefined));
  }
  signal.addEventListener("abort", abort, { once: true });
  recognition.onstart = () => {
    clearTimeout(timeout);
    ready();
    timeout = window.setTimeout(stop, 25000);
  };
  recognition.onerror = ({ error }) =>
    finish(
      error === "not-allowed"
        ? "permission"
        : error === "no-speech"
          ? "no_words"
          : "browser_down",
    );
  recognition.onresult = ({ results }) => {
    if (closed) return;
    const list = Array.from(results);
    const text = list
      .map((x) => x[0].transcript.trim())
      .join(" ")
      .trim();
    if (text.length > 400) {
      finish("too_long");
      return;
    }
    update(text);
    if (list.length && list.every((x) => x.isFinal)) {
      final = text;
      finish();
    }
  };
  recognition.onend = () => finish();
  shorten(30000);
  try {
    recognition.start();
  } catch {
    finish("browser_down");
  }
  return stop;
}
