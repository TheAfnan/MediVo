/// <reference types="vite/client" />
export const hosted = import.meta.env.MODE === "portal";

// The microphone is user-initiated. Never silently switch providers, send
// intermediate text, or activate a new recording after permission is denied.
type Alternative = { transcript: string; confidence?: number };
interface Result extends ArrayLike<Alternative> {
  isFinal: boolean;
}
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onstart: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  onresult: ((event: { results: ArrayLike<Result> }) => void) | null;
  start(track?: MediaStreamTrack): void;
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
// Only prefer a clinic term when the provider actually returned it and
// every other word is identical. Never rewrite a date, a decision or a name.
function bestWords(result: Result, english: boolean) {
  const first = result[0];
  if (!english || !result.isFinal || !(result.length > 1))
    return first.transcript.trim();
  const normalize = (text: string) =>
    text
      .trim()
      .toLowerCase()
      .replace(/[.?!]+$/, "")
      .replace(/\s+/g, " ");
  const base = normalize(first.transcript);
  const location = /\b(where|find|directions|location)\b/.test(base);
  const booking =
    /\b(book|schedule|appointment|reschedule|bring|prepare)\b/.test(base);
  const reminder = /\b(?:remind|reminder)\b/.test(base);
  // Only a provider-supplied alternative for a hospital search may resolve
  // "an eye test" vs "night test". Leave scheduling and time requests alone.
  if (
    !booking &&
    !reminder &&
    /\bhospitals?\b/.test(base) &&
    /\bnight test\b/.test(base) &&
    !/\b(?:tonight|overnight|late|midnight|evening|after|before|at|pm|am|cancel|confirm|open)\b/.test(
      base,
    )
  ) {
    const alternative = Array.from(result)
      .slice(1)
      .find((option) => {
        const other = normalize(option.transcript);
        return (
          /\b(?:an )?eye test\b/.test(other) &&
          other.replace(/\b(?:an )?eye test\b/, "night test") === base &&
          (option.confidence ?? 0) >= (first.confidence ?? 0) - 0.12
        );
      });
    if (alternative) return alternative.transcript.trim();
  }
  const comparable = (text: string) => {
    if (reminder) text = text.replace(/\bmy with you\b/g, "my review");
    if (location)
      text = text.replace(/\b(?:i clinic|iconic|eyeclinic)\b/g, "eye clinic");
    if (booking) text = text.replace(/\bcan\b/g, "scan");
    return text;
  };
  const term = /\b(?:eye clinic|scan|review)\b/;
  if (!term.test(base) && (location || booking || reminder)) {
    for (const option of Array.from(result).slice(1)) {
      const other = normalize(option.transcript);
      if (
        term.test(other) &&
        comparable(other) === comparable(base) &&
        (option.confidence ?? 0) >= (first.confidence ?? 0) - 0.12
      )
        return option.transcript.trim();
    }
  }
  return first.transcript.trim();
}

export function liveDictation(
  lang: "en" | "hi" | "mix",
  signal: AbortSignal,
  ready: () => void,
  update: (text: string) => void,
  done: (text: string, error?: string, unsure?: boolean) => void,
) {
  if (!Engine) throw new Error("browser_down");
  const recognition = new Engine();
  const english = /^en-(IN|US|GB|AU|CA)$/i.test(navigator.language)
    ? navigator.language
    : "en-IN";
  recognition.lang = lang === "en" ? english : "hi-IN";
  // Hindi recognition can split the loanword "आई" from "टेस्ट".
  // Still end on the first complete utterance, including all decisions.
  recognition.continuous = lang !== "en";
  recognition.interimResults = true;
  recognition.maxAlternatives = lang === "en" ? 5 : 1;
  let closed = false;
  let stopping = false;
  let stream: MediaStream | undefined;
  let final = "";
  let unsure = false;
  let timeout: number;
  let continuation: number | undefined;
  const stop = () => {
    if (closed || stopping) return;
    stopping = true;
    try {
      recognition.stop();
    } catch {
      finish("browser_down");
      return;
    }
    if (!closed) shorten(2400);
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
    window.clearTimeout(continuation);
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
    stream?.getTracks().forEach((t) => t.stop());
    if (!signal.aborted)
      done(final, error || (!final ? "no_words" : undefined), unsure);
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
      .map((x) => bestWords(x, lang === "en"))
      .join(" ")
      .trim();
    if (text.length > 400) {
      finish("too_long");
      return;
    }
    update(text);
    if (list.length > 1 && continuation !== undefined) {
      clearTimeout(continuation);
      continuation = undefined;
      final = "";
    }
    if (list.length && list.every((x) => x.isFinal)) {
      // Some engines always report 0 or omit confidence. A genuinely
      // low score on a decision should cause a read-back instead.
      unsure = list.some((x) => {
        const score = x[0]?.confidence;
        return score != null && score > 0 && score < 0.55;
      });
      final = text;
      if (
        recognition.continuous &&
        list.length === 1 &&
        /(?:लखन[ऊौ]|lucknow)\s+(?:में|मे|mein|me)\s+(?:आई|आइ|eye)[।?.!]*$/i.test(
          text,
        )
      ) {
        clearTimeout(continuation);
        continuation = window.setTimeout(() => finish(), 2500);
        return;
      }
      finish();
    }
  };
  recognition.onend = () => finish();
  // Chrome desktop 135+ supports recognition on an explicit audio track.
  // Open a single track and release it even if permission arrives after Cancel.
  // Other implementations use their own microphone via start().
  const chrome = Number(navigator.userAgent.match(/Chrome\/(\d+)/)?.[1] || 0);
  const useTrack =
    chrome >= 135 &&
    !/Android/.test(navigator.userAgent) &&
    !!navigator.mediaDevices?.getUserMedia;
  async function start() {
    try {
      if (useTrack) {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            channelCount: 1,
            noiseSuppression: false,
            autoGainControl: false,
            echoCancellation: false,
          },
        });
        if (closed || signal.aborted) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
      }
      shorten(10000);
      if (stream) recognition.start(stream.getAudioTracks()[0]);
      else recognition.start();
    } catch (error) {
      finish(
        error instanceof DOMException &&
          ["NotAllowedError", "NotFoundError", "NotReadableError"].includes(
            error.name,
          )
          ? "permission"
          : "browser_down",
      );
    }
  }
  shorten(30000);
  void start();
  return stop;
}
