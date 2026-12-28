// Every session-bound request, including audio and pagehide, uses the same cookie jar.
export const embedded = window.top !== window.self;
export const requestHeaders: Record<string, string> = {
  "x-medivo": "1",
  ...(embedded ? { "x-medivo-panel": "1" } : {}),
};

// Chrome can deny localStorage to an embedded app even when it supports
// partitioned cookies. Only lock flags are mirrored. Never persist personal
// details, voice data or session credentials from JS.
type Flag =
  | "mv-voice"
  | "mv-dictation"
  | "mv-language"
  | "mv-signout"
  | "mv-sync"
  | "mv-call";
const memory = new Map<Flag, string>();
function lockFlag(k: Flag) {
  return embedded && (k === "mv-call" || k === "mv-signout");
}
function setFlag(k: Flag, value: string | null) {
  if (value === null) memory.delete(k);
  else memory.set(k, value);
  try {
    if (value === null) localStorage.removeItem(k);
    else localStorage.setItem(k, value);
    return;
  } catch {
    if (!lockFlag(k)) return;
  }
  try {
    document.cookie =
      "__Host-" +
      k +
      "=" +
      (value ?? "") +
      "; Path=/; Secure; SameSite=None; Partitioned; Max-Age=" +
      (value === null ? 0 : 1900);
  } catch {
    /* A fully restricted viewer can still display the sign-in page. */
  }
}
export const portalStorage = {
  getItem(k: Flag) {
    try {
      return localStorage.getItem(k);
    } catch {
      try {
        if (lockFlag(k)) {
          const first = "__Host-" + k + "=";
          const saved = document.cookie
            .split(/;\s*/)
            .find((x) => x.startsWith(first));
          if (saved) return saved.slice(first.length);
        }
      } catch {
        /* use the tab-local flag */
      }
      return memory.get(k) ?? null;
    }
  },
  setItem(k: Flag, value: string) {
    setFlag(k, value);
  },
  removeItem(k: Flag) {
    setFlag(k, null);
  },
};
