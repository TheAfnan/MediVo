import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  BatteryFull,
  Check,
  ChevronRight,
  Headphones,
  Phone,
  PhoneOff,
  Radio,
  RotateCcw,
  Signal,
  Volume2,
  VolumeX,
} from "lucide-react";
import {
  api,
  Brand,
  Avatar,
  notifyTabs,
  useLocale,
  type Patient,
} from "./shared";
import { requestHeaders } from "./preview";
import "./phone.css";

type Screen = {
  call: string;
  sequence: number;
  lang: "en" | "hi" | "mix";
  stage: string;
  title: string;
  detail: string;
  options: Record<string, string>;
  verified?: boolean;
  practice?: string;
};
const keys = "123456789*0#";
const letters = [
  "",
  "ABC",
  "DEF",
  "GHI",
  "JKL",
  "MNO",
  "PQRS",
  "TUV",
  "WXYZ",
  "",
  " + ",
  "",
];
const stamp = (n: number) =>
  [Math.floor(n / 60), n % 60].map((k) => String(k).padStart(2, "0")).join(":");
const refFor = (s: Screen) => ({ call: s.call, sequence: String(s.sequence) });

function tone(ctx: AudioContext, digit: string) {
  const idx = keys.indexOf(digit);
  if (idx < 0) return;
  const now = ctx.currentTime;
  for (const hz of [
    [697, 770, 852, 941][Math.floor(idx / 3)],
    [1209, 1336, 1477][idx % 3],
  ]) {
    const osc = ctx.createOscillator();
    const amp = ctx.createGain();
    osc.frequency.value = hz;
    amp.gain.setValueAtTime(0, now);
    amp.gain.linearRampToValueAtTime(0.044, now + 0.008);
    amp.gain.linearRampToValueAtTime(0, now + 0.115);
    osc.connect(amp).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.12);
  }
}

export function PhoneSimulator({
  patient,
  expire,
}: {
  patient: Patient;
  expire: () => void;
}) {
  const { t, lang, setLang } = useLocale();
  const [screen, setScreen] = useState<Screen | null>(null);
  const [phoneLang, setPhoneLang] = useState<Screen["lang"]>(lang);
  const [busy, setBusy] = useState(false);
  const [muted, setMuted] = useState(false);
  const [audio, setAudio] = useState<
    "quiet" | "loading" | "playing" | "failed"
  >("quiet");
  const [notice, setNotice] = useState("");
  const [ended, setEnded] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [last, setLast] = useState("");
  const panel = useRef<HTMLElement>(null);
  const current = useRef<Screen | null>(null);
  const context = useRef<AudioContext | null>(null);
  const sound = useRef<AudioBufferSourceNode | null>(null);
  const pending = useRef<AbortController | null>(null);
  const serial = useRef(0);
  const block = useRef(false);
  const soundEnabled = useRef(true);
  const flash = useRef(0);
  const pressRef = useRef<(k: string) => void>(() => {});
  const line = location.pathname === "/line";
  const [entered, setEntered] = useState("");
  const width =
    screen?.stage === "member" ? 4 : screen?.stage === "pin" ? 6 : 0;
  const active = !!screen;
  const atMenu = !screen || screen.stage === "menu";
  const menu =
    screen?.options ??
    (line
      ? {
          "1": "हिन्दी",
          "2": "English",
          "3": "Hinglish",
        }
      : {
          "1": t("Book an appointment", "मुलाकात बुक करें"),
          "2": t("Check appointments", "अपनी मुलाकातें सुनें"),
          "3": t("Reschedule a visit", "समय बदलें"),
          "4": t("Cancel a visit", "मुलाकात रद्द करें"),
          "5": t("Clinic & directions", "क्लिनिक का पता और निर्देश"),
        });
  function unlock() {
    if (!soundEnabled.current) return;
    try {
      context.current ??= new AudioContext();
      void context.current.resume().catch(() => setAudio("failed"));
    } catch {
      setAudio("failed");
    }
  }
  function stop() {
    pending.current?.abort();
    pending.current = null;
    if (sound.current) {
      sound.current.onended = null;
      sound.current.stop();
      sound.current = null;
    }
    setAudio("quiet");
  }
  async function speak(next: Screen) {
    stop();
    if (!soundEnabled.current) return;
    if (!context.current) {
      setAudio("failed");
      return;
    }
    const ctx = context.current;
    const ctrl = new AbortController();
    pending.current = ctrl;
    setAudio("loading");
    const timer = window.setTimeout(() => ctrl.abort(), 45000);
    try {
      const r = await fetch("/api/phone/speak", {
        method: "POST",
        headers: { ...requestHeaders, "Content-Type": "application/json" },
        body: JSON.stringify(refFor(next)),
        cache: "no-store",
        signal: ctrl.signal,
      });
      if (!r.ok) throw new Error("audio");
      const buf = await ctx.decodeAudioData(await r.arrayBuffer());
      if (pending.current !== ctrl || ctrl.signal.aborted) return;
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(ctx.destination);
      sound.current = src;
      src.onended = () => {
        if (sound.current === src) {
          sound.current = null;
          setAudio("quiet");
        }
      };
      src.start();
      setAudio("playing");
    } catch {
      if (pending.current === ctrl) setAudio("failed");
    } finally {
      window.clearTimeout(timer);
    }
  }
  function release(s: Screen) {
    void fetch("/api/phone/end", {
      method: "POST",
      headers: { ...requestHeaders, "Content-Type": "application/json" },
      body: JSON.stringify(refFor(s)),
      keepalive: true,
    }).catch(() => {});
  }
  function hangUp() {
    const s = current.current;
    serial.current++;
    stop();
    current.current = null;
    if (s) release(s);
    setEntered("");
    setScreen(null);
    setNotice("");
    setEnded(true);
    setBusy(false);
    block.current = false;
  }
  function toggle() {
    soundEnabled.current = !soundEnabled.current;
    setMuted(!soundEnabled.current);
    if (soundEnabled.current) {
      unlock();
      if (screen && !busy) void speak(screen);
    } else stop();
  }
  function invalid() {
    setNotice(
      t(
        "That key isn't an option. Please try again.",
        "यह विकल्प नहीं है। दोबारा कोशिश करें।",
      ),
    );
    if (screen) void speak(screen);
  }
  async function press(k: string) {
    if (block.current) return;
    if (k === "end") {
      if (active) hangUp();
      return;
    }
    unlock();
    if (k === "repeat" && screen) {
      if (!soundEnabled.current) toggle();
      else void speak(screen);
      return;
    }
    if (keys.includes(k)) {
      setLast(k);
      window.clearTimeout(flash.current);
      flash.current = window.setTimeout(() => setLast(""), 190);
      if (context.current && soundEnabled.current) tone(context.current, k);
    }
    let digits = "";
    if (width && /^[0-9]$/.test(k)) {
      digits = entered + k;
      stop();
      setNotice("");
      if (digits.length < width) {
        setEntered(digits);
        return;
      }
      setEntered("");
    } else if (width && k === "*" && entered) {
      setEntered(entered.slice(0, -1));
      return;
    }
    if (k === "8" && !active && !line) {
      const l = phoneLang === "en" ? "hi" : phoneLang === "hi" ? "mix" : "en";
      setPhoneLang(l);
      setLang(l === "en" ? "en" : "hi");
      return;
    }
    if (k === "9" && screen && !width) {
      setNotice("");
      if (!soundEnabled.current) toggle();
      else void speak(screen);
      return;
    }
    if (k === "call" && screen) return;
    if (
      !digits &&
      !Object.hasOwn(menu, k) &&
      !(k === "0" && (!line || screen?.verified)) &&
      !(atMenu && (!line || active) && k === "8") &&
      !(active && k === "*") &&
      !(k === "call" || (!active && k === "9"))
    ) {
      invalid();
      return;
    }
    const n = ++serial.current;
    block.current = true;
    setBusy(true);
    stop();
    setNotice("");
    try {
      let next = current.current;
      if (!next) {
        next = await api<Screen>("phone/dial", {
          lang: phoneLang,
          channel: line ? "line" : "simulator",
        });
        if (serial.current !== n) {
          release(next);
          return;
        }
        current.current = next;
        setSeconds(0);
        setEnded(false);
      }
      if (digits) {
        next = await api<Screen>("phone/entry", { ...refFor(next), digits });
      } else if (k !== "call" && k !== "9") {
        next = await api<Screen>("phone/key", { ...refFor(next), digit: k });
      }
      if (serial.current !== n) return;
      current.current = next;
      setScreen(next);
      setPhoneLang(next.lang);
      const locale = next.lang === "en" ? "en" : "hi";
      if (locale !== lang) setLang(locale);
      if (next.stage === "saved") notifyTabs("visits");
      void speak(next);
    } catch (e) {
      if (serial.current !== n) return;
      const error = (e as Error).message;
      if (current.current) release(current.current);
      current.current = null;
      setEntered("");
      setScreen(null);
      setEnded(true);
      if (error === "signed_out") {
        expire();
        return;
      }
      setNotice(
        error === "slow"
          ? t(
              "Please wait a minute before calling again.",
              "एक मिनट बाद फिर कॉल करें।",
            )
          : t(
              "Call interrupted. Check your appointments before retrying.",
              "कॉल रुक गई। दोबारा कोशिश से पहले मुलाकातें जाँचें।",
            ),
      );
    } finally {
      if (serial.current === n) {
        block.current = false;
        setBusy(false);
      }
    }
  }
  pressRef.current = (k) => void press(k);
  useEffect(() => {
    if (!active) return;
    const start = Date.now();
    const timer = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - start) / 1000);
      setSeconds(elapsed);
      if (elapsed >= 600) pressRef.current("end");
    }, 1000);
    return () => window.clearInterval(timer);
  }, [active]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.repeat || e.altKey || e.metaKey || e.ctrlKey) return;
      const k =
        e.key === "Escape"
          ? "end"
          : e.key === "Enter" &&
              !(
                e.target instanceof HTMLButtonElement ||
                e.target instanceof HTMLAnchorElement
              )
            ? "call"
            : e.key;
      if (k !== "call" && k !== "end" && !(k.length === 1 && keys.includes(k)))
        return;
      e.preventDefault();
      pressRef.current(k);
    }
    function hide() {
      if (current.current) hangUp();
    }
    window.addEventListener("keydown", key);
    window.addEventListener("pagehide", hide);
    return () => {
      serial.current++;
      if (current.current) release(current.current);
      window.clearTimeout(flash.current);
      window.removeEventListener("keydown", key);
      window.removeEventListener("pagehide", hide);
      pending.current?.abort();
      void context.current?.close();
    };
  }, []);
  useEffect(() => {
    // Bring captions into view after using the handset below the menu.
    const el = panel.current;
    if (
      el &&
      screen &&
      (muted || audio === "failed") &&
      window.matchMedia("(max-width: 760px)").matches &&
      el.getBoundingClientRect().top < -60
    ) {
      el.scrollIntoView({ block: "start" });
    }
  }, [screen, muted, audio]);
  const title =
    screen?.title ??
    (ended
      ? t("Call ended", "कॉल समाप्त")
      : t("Call Medivo", "मेडिवो को कॉल करें"));
  const detail =
    screen?.detail ??
    (line
      ? t(
          "Try the phone menu. Choose a language to start.",
          "फ़ोन मेनू आज़माएँ। शुरू करने के लिए भाषा चुनें।",
        )
      : t(
          "Press the green call key or choose a number to begin.",
          "हरा कॉल बटन दबाएँ या नीचे कोई विकल्प चुनें।",
        ));
  const voiceStatus =
    audio === "failed"
      ? t("Audio unavailable · press 9 to retry", "आवाज़ उपलब्ध नहीं · 9 दबाएँ")
      : muted
        ? t("Sound off", "आवाज़ बंद")
        : audio === "loading"
          ? t("Preparing audio", "आवाज़ तैयार हो रही है")
          : audio === "playing"
            ? t("Speaking", "बोल रहे हैं")
            : t("Sound on", "आवाज़ चालू");
  const actionLabel = t("Start call", "कॉल करें");
  const endLabel = t("End call", "कॉल बंद करें");
  const status = busy
    ? t("Connecting…", "कृपया रुकें…")
    : active
      ? t("On call", "कॉल जारी")
      : ended
        ? t("Call ended", "कॉल समाप्त")
        : t("Ready to call", "कॉल के लिए तैयार");
  return (
    <div className="phonePage">
      <header className="phoneHeader">
        <div className="phoneWidth">
          <Brand />
          <span className="phDivider" />
          <a href="/?dashboard=1" className="phBack">
            <ArrowLeft size={17} />
            {t("Dashboard", "डैशबोर्ड")}
          </a>
          <span className="phIdentity">
            <Avatar code={patient.code} />
            <span>{patient[lang]}</span>
          </span>
        </div>
      </header>
      <main className="phoneWidth phoneScene">
        <section className="phStage" aria-label={t("Keypad phone", "कीपैड फ़ोन")}>
          <div className="phHalo" aria-hidden="true" />
          <div className="handset">
            <div className="phSpeaker" aria-hidden="true" />
            <div className="phGlass">
              <div className="phLcd">
                <div className="phTop">
                  <Signal size={14} strokeWidth={3} />
                  <span>{active ? stamp(seconds) : "Medivo"}</span>
                  <BatteryFull size={17} />
                </div>
                <div className="phGlyph">
                  {screen?.stage === "saved" ? (
                    <Check size={25} />
                  ) : active ? (
                    <Radio size={24} />
                  ) : (
                    <Phone size={23} />
                  )}
                </div>
                <strong>{active ? title : "Medivo"}</strong>
                <small>{status}</small>
              </div>
              <div className="phWord" aria-hidden="true">
                MEDIVO
              </div>
            </div>
            <div className="phControls">
              <button
                aria-label={actionLabel}
                title={actionLabel}
                className="phAnswer"
                disabled={active || busy}
                onClick={() => press("call")}
              >
                <Phone size={20} fill="currentColor" />
              </button>
              <button
                aria-label={t("Repeat prompt", "फिर से सुनें")}
                title={t("Repeat", "दोहराएँ")}
                disabled={busy}
                onClick={() => press(width ? "repeat" : "9")}
              >
                <RotateCcw size={17} />
              </button>
              <button
                aria-label={endLabel}
                title={endLabel}
                className="phEnd"
                disabled={!active || busy}
                onClick={() => press("end")}
              >
                <PhoneOff size={20} fill="currentColor" />
              </button>
            </div>
            <div className="phPad">
              {Array.from(keys, (k, i) => (
                <button
                  type="button"
                  className={last === k ? "isDown" : ""}
                  key={k}
                  data-key={k}
                  aria-label={k}
                  disabled={busy}
                  onClick={() => press(k)}
                >
                  <b>{k}</b>
                  {letters[i] && <small>{letters[i]}</small>}
                </button>
              ))}
            </div>
            <div className="phMic" aria-hidden="true" />
          </div>
        </section>
        <section
          ref={panel}
          className="phPanel"
          data-stage={screen?.stage ?? "idle"}
          aria-busy={busy}
        >
          <div className="phUtility">
            <span className="phKicker">
              <span className={active ? "phLamp lit" : "phLamp"} />
              {active
                ? t("Connected", "कनेक्टेड")
                : line
                  ? t("Phone line preview", "फ़ोन लाइन का डेमो")
                  : t("Keypad simulator", "कीपैड सिम्युलेटर")}
              {phoneLang === "mix" ? " · Hinglish" : ""}
            </span>
            <button
              type="button"
              className="phAudio"
              onClick={toggle}
              aria-pressed={!muted}
              aria-label={
                muted
                  ? t("Turn sound on", "आवाज़ चालू करें")
                  : t("Mute prompts", "आवाज़ बंद करें")
              }
            >
              {muted ? <VolumeX size={17} /> : <Volume2 size={17} />}
              <span>{voiceStatus}</span>
            </button>
          </div>
          <div aria-live="polite" aria-atomic="true">
            <h1>{title}</h1>
            {detail && <p className="phDetail">{detail}</p>}
            {notice && (
              <p role="alert" className="phWarning">
                {notice}
              </p>
            )}
          </div>
          {width > 0 && (
            <div className="lineEntry">
              <div className="lineHint">
                <span>{t("Practice card", "डेमो कार्ड")}</span>
                <span>
                  {width === 4
                    ? t("Patient ID", "मरीज़ आईडी")
                    : t("Demo PIN", "डेमो पिन")}{" "}
                  <b data-practice="true">
                    {width === 4 ? patient.code.slice(-4) : screen?.practice}
                  </b>
                </span>
              </div>
              <div
                className="lineDigits"
                role="status"
                aria-label={t(
                  entered.length + " digits entered",
                  entered.length + " अंक डाले गए",
                )}
              >
                {Array.from({ length: width }, (_, i) => (
                  <span
                    className={i === entered.length ? "lineNext" : ""}
                    key={i}
                  >
                    {entered[i] ? (width === 6 ? "●" : entered[i]) : " "}
                  </span>
                ))}
              </div>
              <div className="linePad">
                {Array.from(keys, (k) => (
                  <button
                    key={k}
                    disabled={busy || k === "#"}
                    onClick={() => press(k)}
                  >
                    {k === "*" ? "⌫" : k}
                  </button>
                ))}
              </div>
            </div>
          )}
          {active &&
            !width &&
            !Object.keys(menu).length &&
            screen.stage !== "closed" && (
              <button
                disabled={busy}
                className="phReturn"
                onClick={() => press("*")}
              >
                <ArrowLeft size={17} />
                {t("Back", "पीछे जाएँ")}
              </button>
            )}
          <div className="phList">
            {Object.entries(menu).map(([k, label]) => (
              <button
                key={k}
                className={k === "#" ? "phConfirm" : ""}
                data-choice={k}
                disabled={busy}
                onClick={() => press(k)}
              >
                <b>{k}</b>
                <span>{label}</span>
                <ChevronRight size={17} />
              </button>
            ))}
          </div>
          <div className="phShortcuts">
            {line &&
            (!screen || screen.stage === "language") ? null : atMenu ? (
              <button disabled={busy} onClick={() => press("8")}>
                <b>8</b>
                {phoneLang === "en"
                  ? "हिन्दी"
                  : phoneLang === "hi"
                    ? "Hinglish"
                    : "English"}
              </button>
            ) : (
              <button disabled={busy} onClick={() => press("*")}>
                <b>✱</b>
                {t("Back", "पीछे")}
              </button>
            )}
            <button
              disabled={busy}
              onClick={() => press(width ? "repeat" : "9")}
            >
              {!width && <b>9</b>}
              {t("Repeat", "दोहराएँ")}
            </button>
            {(!line || screen?.verified) && (
              <button disabled={busy} onClick={() => press("0")}>
                <b>0</b>
                {t("Staff help", "स्टाफ़")}
              </button>
            )}
          </div>
          <button
            className={"phCallAction" + (active ? " connected" : "")}
            disabled={busy}
            onClick={() => press(active ? "end" : "call")}
          >
            {active ? <PhoneOff size={18} /> : <Phone size={18} />}{" "}
            {busy
              ? t("Please wait…", "कृपया रुकें…")
              : active
                ? endLabel
                : actionLabel}
          </button>
          <p className="phNote">
            <Headphones size={15} />
            {line
              ? t(
                  "Practice call · No phone charges",
                  "डेमो कॉल · कोई फ़ोन शुल्क नहीं",
                )
              : t(
                  "Simulated call · Uses your demo appointments",
                  "डेमो कॉल · डेमो मुलाकातों से जुड़ा है",
                )}
          </p>
        </section>
      </main>
    </div>
  );
}
