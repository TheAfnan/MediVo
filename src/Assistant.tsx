import { nearAudio } from "./nearAudio";
import {
  NearPanel,
  nearbySpeech,
  shareForRoute,
  type VoiceDrive,
} from "./MapCare";
import { useCare } from "./CareKit";
import {
  HospitalPanel,
  portalDestination,
  type HospitalAnswer,
  type OpdInput,
} from "./Hospitals";
import { callControl, type CallLanguage } from "./call";
import { hosted, liveDictation, supportsLive } from "./dictation";
import { FollowPanel, type FollowAnswer } from "./Follow";
import { requestHeaders, portalStorage } from "./preview";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import {
  PhoneOff,
  ShieldCheck as Restored,
  Mic,
  Square,
  Volume2,
  VolumeX,
  Paperclip,
  RotateCcw,
  X,
  ChevronDown,
  ShieldCheck,
  Headphones,
  Headset,
  NotebookPen,
  History,
  Route,
  ArrowDown,
  Languages,
} from "lucide-react";
import { TimeCheck, type Repeat, type AnswerTime } from "./TimeCheck";
import { Swap, type SwapAnswer } from "./Swap";
import { Schedule, type ScheduleAnswer, type Start } from "./Schedule";
import { api, useLocale, Busy, useError, notifyTabs } from "./shared";
import { AudioDesk, limit, localVoice, soundRequest } from "./voiceAudio";
import "./assistant.css";
import { Clinic, Activity, type Answer } from "./Clinic";
import "./clinic.css";

type Mode = "auto" | "hi" | "mix" | "en";
type Status =
  "idle" | "permission" | "recording" | "listening" | "sending" | "loading";
type RecordValue =
  string | number | { hour: number; minute: number; key: string };
type Turn = {
  lang: Mode;
  fields: Record<string, RecordValue>;
  message: string;
  reply: string;
  misses: number;
  task_id: string;
  version: number;
  answer?:
    | HospitalAnswer
    | Answer
    | ScheduleAnswer
    | SwapAnswer
    | AnswerTime
    | FollowAnswer;
  repeat?: Repeat;
  queue?: string;
};
type Ui = (en: string, hi: string) => string;
const names = { auto: "Auto", hi: "हिन्दी", en: "English", mix: "Hinglish" };

function Draft({
  turn,
  fill,
}: {
  turn: Turn | null;
  fill: (v: string) => void;
}) {
  const { t, date } = useLocale();
  const labels: Record<string, string> = {
    provider: t("Doctor", "डॉक्टर"),
    intent: t("Request", "अनुरोध"),
    service: t("Service", "सेवा"),
    time: t("Time", "समय"),
    deadline: t("Before", "इससे पहले"),
    date: t("Date", "तारीख़"),
    bus: t("Bus leaves", "बस का समय"),
    ride: t("Travel time", "यात्रा का समय"),
    lead: t("Remind me", "याद दिलाएँ"),
    pending: t("Confirm time", "समय की पुष्टि"),
    period: t("Preference", "पसंद"),
  };
  const values: Record<string, string> = {
    dental: t("Dental check-up", "दाँतों की जाँच"),
    book: t("New appointment", "नई अपॉइंटमेंट"),
    cancel: t("Cancel visit", "मुलाकात रद्द करें"),
    reschedule: t("Reschedule visit", "समय बदलना"),
    directory: t("Clinic search", "क्लिनिक की खोज"),
    prep: t("Visit instructions", "मुलाकात की तैयारी"),
    trip: t("Travel planning", "यात्रा की योजना"),
    reminder: t("Reminder", "रिमाइंडर"),
    status: t("Appointment status", "अपॉइंटमेंट की स्थिति"),
    history: t("Visit history", "पिछली मुलाकातें"),
    scan: t("Eye scan", "आँखों का स्कैन"),
    review: t("Eye review", "आँखों की दोबारा जाँच"),
    eye: t("Eye care", "आँखों की देखभाल"),
    consult: t("Consultation", "परामर्श"),
    am: t("Morning", "सुबह"),
    pm: t("Afternoon / evening", "दोपहर या शाम"),
  };
  function display(key: string, value: RecordValue) {
    if (typeof value === "object")
      return (
        String(value.hour) + ":" + String(value.minute).padStart(2, "0") + " ?"
      );
    if (key === "date")
      return date(value + "T00:00:00+05:30", {
        day: "numeric",
        month: "long",
        year: "numeric",
      });
    if (typeof value === "number")
      return (
        value +
        t(" min", " मिनट") +
        (key === "lead" ? t(" before", " पहले") : "")
      );
    if (/^\d\d:\d\d$/.test(value)) {
      const hh = Number(value.slice(0, 2));
      return (hh % 12 || 12) + value.slice(2) + (hh < 12 ? " AM" : " PM");
    }
    return values[value] || value;
  }
  const fields = Object.entries(turn?.fields || {});
  if (turn?.queue)
    return (
      <aside className="notes">
        <div className="noteHead">
          <Headset />
          {t("Staff review", "स्टाफ़ समीक्षा")}
        </div>
        <p className="queueState">
          {turn.queue === "claimed"
            ? t("Under staff review", "स्टाफ़ समीक्षा कर रहा है")
            : turn.queue === "resolved"
              ? t("Review completed", "समीक्षा पूरी हुई")
              : turn.queue === "waiting"
                ? t("Waiting for acknowledgement", "स्वीकृति का इंतज़ार")
                : t("Acknowledged by demo staff", "डेमो स्टाफ़ ने देख लिया")}
        </p>
        <p>
          {t(
            "Staff see your demo ID, the reason and, if clarification failed, your last request type. No clinician monitors this demo.",
            "स्टाफ़ को आपकी डेमो आईडी, कारण और बात अस्पष्ट रहने पर पिछले अनुरोध का प्रकार दिखता है। कोई डॉक्टर यह डेमो नहीं देख रहा है।",
          )}
        </p>
        <p>
          {t(
            "Starting a new request keeps this case in the staff queue.",
            "नया अनुरोध शुरू करने पर भी यह मामला बना रहेगा।",
          )}
        </p>
      </aside>
    );
  if (!fields.length)
    return (
      <aside className="notes examples">
        <div className="slice" aria-hidden="true" />
        <h2>{t("Try saying", "ऐसे बोलकर देखें")}</h2>
        {[
          "Book an eye scan tomorrow morning.",
          "मेरे स्कैन का समय कल दोपहर में बदल दीजिए।",
          "Mera eye scan cancel kar do.",
          "Remind me one hour before my review.",
          "मेरे सहायक को लेने का समय दिखाना है।",
        ].map((text, i) => (
          <button
            key={i}
            lang={i === 1 || i === 4 ? "hi" : "en-IN"}
            onClick={() => fill(text)}
          >
            <small>
              {["English", "हिन्दी", "Hinglish", "English", "हिन्दी"][i]}
            </small>
            {text}
          </button>
        ))}
      </aside>
    );
  return (
    <aside className="notes">
      <div className="noteHead">
        <NotebookPen />
        {t("Your draft", "आपका मसौदा")}
      </div>
      <dl>
        {fields.map(([k, v]) => (
          <div key={k}>
            <dt>{labels[k]}</dt>
            <dd>{display(k, v)}</dd>
          </div>
        ))}
      </dl>
      <p>
        {t(
          "Say or type your corrections. Only a confirmed offer changes your appointment.",
          "बोलकर या लिखकर सुधारें। आपकी पुष्टि के बाद ही बुकिंग बदलेगी।",
        )}
      </p>
    </aside>
  );
}

function errorText(code: string, t: Ui) {
  const messages: Record<string, string> = {
    changed: t(
      "This request changed. Reopen the assistant to see the latest details.",
      "अनुरोध बदल गया है। नई जानकारी के लिए सहायक फिर खोलें।",
    ),
    not_found: t(
      "This request expired. Start a new one.",
      "अनुरोध का समय समाप्त हुआ। नया शुरू करें।",
    ),
    permission: t(
      "Microphone unavailable. Allow access in your browser, choose Audio file, or type below.",
      "माइक्रोफ़ोन उपलब्ध नहीं है। ब्राउज़र में अनुमति दें, ऑडियो फ़ाइल चुनें या नीचे लिखें।",
    ),
    browser_down: t(
      "Live dictation is unavailable. Tap the mic again to use Medivo.",
      "लाइव डिक्टेशन उपलब्ध नहीं है। मेडिवो के लिए माइक दोबारा दबाएँ।",
    ),
    call_silent: t(
      "Call ended after a quiet minute. Tap the mic to continue.",
      "एक मिनट तक आवाज़ नहीं आई। फिर से बात करने के लिए माइक दबाएँ।",
    ),
    no_words: t(
      "I couldn't hear the words clearly. Please try again.",
      "शब्द साफ़ नहीं सुनाई दिए। फिर कोशिश करें।",
    ),
    speaker_down: t(
      "Audio playback is unavailable. You can still read the reply.",
      "ऑडियो उपलब्ध नहीं है। आप जवाब पढ़ सकते हैं।",
    ),
    speech_down: t(
      "Speech recognition is unavailable. Type instead or try again.",
      "आवाज़ पहचानने में समस्या है। लिखें या फिर बोलें।",
    ),
    busy: t(
      "The recognizer is busy. Try again shortly or type below.",
      "अभी आवाज़ पहचानने में देरी है। फिर बोलें या नीचे लिखें।",
    ),
    too_long: t(
      "Use a recording under 25 seconds and 6 MB.",
      "25 सेकंड और 6 एमबी से छोटी रिकॉर्डिंग चुनें।",
    ),
    invalid_audio: t(
      "This recording could not be read. Try a WAV or MP3 file.",
      "रिकॉर्डिंग नहीं पढ़ी जा सकी। WAV या MP3 फ़ाइल चुनें।",
    ),
  };
  return messages[code];
}

export function Assistant({
  pause,
  recovered,
  name,
  start,
  refresh,
  close,
  expire,
}: {
  pause: () => void;
  recovered: boolean;
  name: string;
  start?: Start;
  refresh: () => Promise<void>;
  close: () => void;
  expire: () => void;
}) {
  const { t, lang } = useLocale(),
    message = useError();
  const { save: saveHospital, geo } = useCare();
  const [phase, setPhase] = useState<Status>("loading");
  const [panel, setPanel] = useState<"talk" | "tasks" | "trace">("talk");
  const [live, setLive] = useState(
    () => supportsLive && portalStorage.getItem("mv-dictation") !== "off",
  );
  const [review, setReview] = useState(
    () => portalStorage.getItem("mv-dictation") === "review",
  );
  function preferLive(enabled: boolean, reviewFirst = review) {
    setLive(enabled);
    setReview(reviewFirst);
    portalStorage.setItem(
      "mv-dictation",
      !enabled ? "off" : reviewFirst ? "review" : "live",
    );
  }
  const [partial, setPartial] = useState("");
  const stopLive = useRef<(() => void) | null>(null);
  const [mode, setMode] = useState<Mode>("auto");
  // A call is never persisted or started from a route, timer or recovered task.
  const [inCall, setInCall] = useState(false);
  const call = useRef<{ quietSince: number } | null>(null);
  const [quiet, setQuiet] = useState(false);
  const [unclear, setUnclear] = useState(false);
  const [draft, setDraft] = useState<Turn | null>(null);
  const [entry, setEntry] = useState("");
  const liveLanguage = mode === "auto" ? lang : mode;
  const selectedLanguage = live ? liveLanguage : mode;
  const [last, setLast] = useState("");
  const [caption, setCaption] = useState<{
    language: Mode;
    uncertain: boolean;
  } | null>(null);
  const [error, setError] = useState("");
  const [listen, setListen] = useState(true);
  const canCall = live && listen && !review && !entry.trim();
  const [deviceVoice, setDeviceVoice] = useState(
    () => hosted && portalStorage.getItem("mv-voice") === "device",
  );
  const [hasDeviceVoice, setHasDeviceVoice] = useState(false);
  const replyLanguage =
    draft?.lang ?? (selectedLanguage === "auto" ? lang : selectedLanguage);
  useEffect(() => {
    if (!hosted || !window.speechSynthesis) return;
    const synth = window.speechSynthesis;
    const refreshVoices = () => setHasDeviceVoice(!!localVoice(replyLanguage));
    refreshVoices();
    synth.addEventListener?.("voiceschanged", refreshVoices);
    return () => synth.removeEventListener?.("voiceschanged", refreshVoices);
  }, [replyLanguage]);
  const shouldSpeak = useRef(true);
  const [playing, setPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [levels, setLevels] = useState<number[]>(Array(25).fill(0));
  const box = useRef<HTMLTextAreaElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const root = useRef<HTMLDialogElement>(null);
  const [desk] = useState(() => new AudioDesk());
  const serial = useRef(0),
    track = useRef(0),
    alive = useRef(true);
  const inputRequest = useRef<AbortController | null>(null),
    voiceRequest = useRef<AbortController | null>(null);
  const voiceDrive = useRef<VoiceDrive | null>(null);
  const lastAttempt = useRef<{ key: string; id: string } | null>(null);
  const hospitals =
    draft?.answer?.kind === "hospitals"
      ? (draft.answer as HospitalAnswer)
      : undefined;
  const schedule =
    draft?.answer?.kind === "schedule"
      ? (draft.answer as ScheduleAnswer)
      : undefined;
  const swap =
    draft?.answer?.kind === "swap" ? (draft.answer as SwapAnswer) : undefined;
  const follow =
    draft?.answer?.kind === "follow"
      ? (draft.answer as FollowAnswer)
      : undefined;
  const repeat = draft?.repeat;
  const checking =
    repeat && !["matched", "resolved", "review"].includes(repeat.status);
  const decision =
    hospitals?.tool === "save_check" ||
    hospitals?.stage === "portal" ||
    schedule?.stage === "offer" ||
    follow?.stage === "offer" ||
    (swap && ["offered", "preferences"].includes(swap.stage));
  const manual =
    draft?.answer?.kind === "time" ? (draft.answer as AnswerTime) : undefined;
  const visit =
    manual?.visit ||
    schedule?.slot ||
    (swap?.old && swap.starts
      ? { ...swap.old, starts: swap.starts }
      : undefined);
  const disconnect = () => {
    if (!alive.current) return;
    cancel();
    pause();
  };
  const changedVisit = (d: Turn | null) =>
    d?.answer?.kind === "swap" && (d.answer as SwapAnswer).stage === "verified";
  const locked =
    (!!draft?.queue && !(schedule?.stage === "blocked" && schedule.trip)) ||
    schedule?.stage === "pending" ||
    repeat?.status === "review";
  // Background receipt checks must not overwrite dictated text, another task or a newer turn.
  async function updateReceipt() {
    if (!draft || !follow) return;
    const n = serial.current;
    try {
      const latest = await api<Turn | null>("voice");
      if (
        !alive.current ||
        n !== serial.current ||
        !latest ||
        latest.task_id !== draft.task_id ||
        latest.version !== draft.version ||
        latest.answer?.kind !== "follow"
      )
        return;
      if ((latest.answer as FollowAnswer).stage !== follow.stage) stop();
      setDraft(latest);
    } catch (e) {
      if (alive.current && n === serial.current) report(e);
    }
  }
  const sync = async () => {
    try {
      const d = await api<Turn | null>("voice");
      if (!alive.current) return;
      setDraft(d);
      setLast("");
      setEntry("");
      setCaption(null);
      setError("");
      if (
        changedVisit(d) ||
        (d?.answer?.kind === "schedule" &&
          (d.answer as ScheduleAnswer).stage === "saved")
      ) {
        void refresh();
        notifyTabs("visits");
      }
    } catch (e) {
      report(e);
    }
  };
  const recording = phase === "recording";
  const idle = phase === "idle";
  const waiting = phase === "sending" || phase === "loading";
  function report(e: unknown) {
    const key = (e as Error).message;
    if (!alive.current) return;
    leaveCall();
    if (key === "network" || e instanceof TypeError) disconnect();
    else if (key === "signed_out") expire();
    else setError(key);
  }
  function stop() {
    track.current++;
    voiceRequest.current?.abort();
    desk.stopSound();
    setPlaying(false);
  }
  function leaveCall() {
    call.current = null;
    setInCall(false);
    setUnclear(false);
    setQuiet(false);
  }
  function endCall() {
    // A submitted change must still return its receipt. Ending the call
    // suppresses subsequent speech, never retries or undoes a transaction.
    if (phase === "sending") {
      leaveCall();
      stop();
    } else cancel();
  }
  function cancel() {
    leaveCall();
    ++serial.current;
    inputRequest.current?.abort();
    stopLive.current = null;
    setPartial("");
    desk.finish();
    stop();
    setPhase("idle");
  }
  useEffect(() => {
    alive.current = true;
    // An opaque flag only. A return always clears this patient session before accessing any data.
    portalStorage.setItem("mv-call", "active");
    const hideCall = () => {
      if (!alive.current) return;
      cancel();
      portalStorage.setItem("mv-call", "pause");
      void fetch("/api/voice/disconnect", {
        method: "POST",
        keepalive: true,
        headers: { ...requestHeaders, "content-type": "application/json" },
        body: "{}",
      }).catch(() => {});
    };
    window.addEventListener("pagehide", hideCall);
    const lost = () => {
      if (alive.current) cancel();
    };
    window.addEventListener("offline", lost);
    const el = root.current!;
    el.showModal();
    const initial = start
      ? api<Turn>("voice/turn", {
          action: "begin",
          text: start.intent,
          ...(start.facility ? { facility_id: start.facility } : {}),
          mode: lang,
          request_id: crypto.randomUUID(),
          ...(start.visit ? { visit_id: start.visit } : {}),
        })
      : api<Turn | null>("voice");
    initial
      .then((v) => {
        if (alive.current) {
          setDraft(v);
          if (
            (start || recovered) &&
            v &&
            shouldSpeak.current &&
            start?.intent !== "hospitals"
          )
            void play(v);
        }
      })
      .catch(report)
      .finally(() => {
        if (alive.current) setPhase("idle");
      });
    const hide = () => {
      if (document.hidden) {
        if (call.current) leaveCall();
        if (desk.recording || stopLive.current) cancel();
        stop();
      }
    };
    document.addEventListener("visibilitychange", hide);
    return () => {
      alive.current = false;
      call.current = null;
      window.removeEventListener("pagehide", hideCall);
      window.removeEventListener("offline", lost);
      serial.current++;
      track.current++;
      inputRequest.current?.abort();
      voiceRequest.current?.abort();
      desk.dispose();
      el.close();
      document.removeEventListener("visibilitychange", hide);
    };
  }, []);
  useEffect(() => {
    if (
      !draft?.queue ||
      draft.queue === "resolved" ||
      (["clinical", "emergency"].includes(draft.reply) &&
        draft.queue === "acknowledged")
    )
      return;
    const id = window.setInterval(() => {
      api<Turn | null>("voice")
        .then((v) => {
          if (v?.queue)
            setDraft((prev) =>
              prev?.task_id === v.task_id && prev?.queue !== v.queue ? v : prev,
            );
        })
        .catch(report);
    }, 3500);
    return () => clearInterval(id);
  }, [draft?.queue, draft?.task_id]);
  useEffect(() => {
    if (!recording) return;
    const from = performance.now();
    const id = window.setInterval(() => {
      const seconds = Math.floor((performance.now() - from) / 1000);
      setElapsed(seconds);
      if (seconds >= limit) finish();
    }, 200);
    return () => clearInterval(id);
  }, [recording]);
  useEffect(() => {
    if (
      !(idle || (recording && inCall)) ||
      entry.trim() ||
      panel !== "talk" ||
      !swap ||
      !["waiting", "offered", "accepted", "review"].includes(swap.stage)
    )
      return;
    let current = true,
      timer = 0;
    const poll = async () => {
      const expected = serial.current;
      try {
        const d = await api<Turn | null>("voice");
        if (!current || !alive.current || expected !== serial.current) return;
        if (d?.task_id !== draft?.task_id || d?.answer?.kind !== "swap") {
          if (call.current) endCall();
          stop();
          setDraft(d);
          setLast("");
          return;
        }
        const next = d.answer as SwapAnswer;
        if (
          next.stage !== swap.stage ||
          next.token !== swap.token ||
          d.version !== draft?.version
        ) {
          // The partner may respond while we are listening. Drop even a
          // partial "yes" and read the new offer before listening again.
          if (call.current && stopLive.current) {
            ++serial.current;
            inputRequest.current?.abort();
            stopLive.current = null;
            setPartial("");
            setPhase("idle");
          }
          stop();
          setDraft(d);
          setLast("");
          if (next.stage === "verified" || next.stage === "closed") {
            void refresh();
            notifyTabs("visits");
          }
          if (listen && !document.hidden) void play(d);
          return;
        }
      } catch (e) {
        if (current && (e as Error).message === "network") {
          disconnect();
          return;
        }
        if (current && (e as Error).message === "signed_out") {
          expire();
          return;
        }
      }
      if (current) timer = window.setTimeout(poll, 3000);
    };
    timer = window.setTimeout(poll, 2500);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [
    draft?.task_id,
    draft?.version,
    swap?.stage,
    swap?.token,
    listen,
    idle,
    inCall,
    recording,
    entry,
    panel,
  ]);
  async function play(v: Turn, locationState = geo.state) {
    stop();
    const n = track.current;
    const ctrl = new AbortController();
    voiceRequest.current = ctrl;
    setPlaying(true);
    const timeout = setTimeout(() => ctrl.abort(), 45000);
    try {
      await desk.unlock();
      if (
        v.answer?.kind === "hospitals" &&
        (v.answer as HospitalAnswer).stage === "near_me"
      ) {
        const voice = localVoice(v.lang);
        if (voice && n === track.current) {
          const ok = await desk.readText(
            voice,
            nearbySpeech(locationState, v.answer as HospitalAnswer, v.lang),
          );
          if (n !== track.current) return;
          if (ok) {
            setPlaying(false);
            return;
          }
        }
        try {
          const clips = await nearAudio(
            await desk.unlock(),
            locationState,
            v.answer as HospitalAnswer,
            v.lang,
            ctrl.signal,
          );
          if (n !== track.current || ctrl.signal.aborted) return;
          await desk.play(
            clips,
            () => setPlaying(false),
            () => n === track.current,
          );
          return;
        } catch {
          if (n !== track.current || ctrl.signal.aborted) return;
          // Use the standard server prompt if MP3 decoding is unavailable.
        }
      }
      const request = (local = false) =>
        soundRequest(
          "speak",
          {
            reply: v.reply,
            ...(v.answer?.kind === "swap"
              ? {
                  swap_stage: (v.answer as SwapAnswer).stage,
                  swap_token: (v.answer as SwapAnswer).token,
                }
              : {}),
            lang: v.lang,
            task_id: v.task_id,
            version: v.version,
          },
          ctrl.signal,
          local,
        );
      const voice = deviceVoice && localVoice(v.lang);
      let r = await request(!!voice);
      if (
        voice &&
        r.headers.get("content-type")?.includes("application/json")
      ) {
        const { message } = await r.json();
        if (n !== track.current || ctrl.signal.aborted) return;
        const spoken = await desk.readText(voice, message);
        if (n !== track.current) return;
        if (spoken) {
          setPlaying(false);
          return;
        }
        // Revalidate the task if device speech could not start.
        r = await request();
      }
      const data = await r.arrayBuffer();
      if (n !== track.current) return;
      await desk.play(
        data,
        () => setPlaying(false),
        () => n === track.current,
      );
    } catch (e) {
      if (n === track.current) {
        leaveCall();
        setPlaying(false);
        if (e instanceof TypeError || (e as Error).message === "network")
          disconnect();
        else if ((e as Error).message === "signed_out") expire();
        else
          setError(
            (e as Error).message === "changed" ? "changed" : "speaker_down",
          );
      }
    } finally {
      clearTimeout(timeout);
    }
  }
  function show(page: "talk" | "tasks" | "trace") {
    stop();
    setPanel(page);
    root.current?.scrollTo(0, 0);
  }
  async function send(
    action = "send",
    words = entry,
    resumeId?: string,
    button = false,
    spoken?: CallLanguage,
    opd?: OpdInput,
  ) {
    if (action === "send" && !words.trim()) return;
    if (checking && !button && (action === "send" || action === "miss"))
      action = "repeat";
    stop();
    setError("");
    setPhase("sending");
    const n = ++serial.current;
    if (listen) desk.unlock().catch(() => {});
    // This explicit map control stays in the browser. A restored turn,
    // a partial transcript or a standard request for directions cannot route.
    if (
      action === "send" &&
      !button &&
      !resumeId &&
      !document.hidden &&
      (!spoken || call.current) &&
      hospitals?.stage === "near_me" &&
      geo.state.status === "ready" &&
      voiceDrive.current &&
      shareForRoute(words)
    ) {
      setLast(words.trim());
      setEntry("");
      setCaption(null);
      root.current
        ?.querySelector(".geoVoice .geoDetail")
        ?.scrollIntoView({ block: "start" });
      try {
        await voiceDrive.current();
      } finally {
        if (n === serial.current) setPhase("idle");
      }
      return;
    }
    const firstDictation = !!spoken && !draft && action === "send";
    const modeChoice = spoken
      ? spoken
      : button && mode === "auto" && draft
        ? draft.lang
        : action === "staff" && mode === "auto"
          ? lang
          : mode;
    const key = JSON.stringify([
      action,
      words,
      resumeId,
      draft?.task_id,
      draft?.version,
      swap?.token,
      swap?.stage,
      modeChoice,
      firstDictation,
      opd,
    ]);
    if (lastAttempt.current?.key !== key)
      lastAttempt.current = { key, id: crypto.randomUUID() };
    const requestId = lastAttempt.current.id;
    try {
      const result = await api<Turn | null>("voice/turn", {
        text:
          action === "send" || action === "repeat" || action === "hospital"
            ? words.trim()
            : "",
        ...opd,
        ...(action === "repeat" && repeat
          ? { check_id: repeat.id, attempt: String(repeat.attempts) }
          : {}),
        ...(resumeId
          ? { task_id: resumeId }
          : draft
            ? { task_id: draft.task_id, version: String(draft.version) }
            : {}),
        ...(action === "send" && swap?.token ? { swap_token: swap.token } : {}),
        ...(firstDictation ? { first_dictation: "true" } : {}),
        mode: modeChoice,
        action,
        request_id: requestId,
      });
      if (n !== serial.current) return;
      setPanel("talk");
      root.current?.scrollTo(0, 0);
      lastAttempt.current = null;
      setDraft(result);
      let locationState = geo.state;
      if (
        action === "send" &&
        !resumeId &&
        !document.hidden &&
        (!spoken || call.current) &&
        result?.answer?.kind === "hospitals" &&
        (result.answer as HospitalAnswer).stage === "near_me"
      ) {
        const a = result.answer as HospitalAnswer;
        if (
          !a.follow &&
          (locationState.status !== "ready" ||
            Date.now() - locationState.data.at > 60000)
        ) {
          locationState = await geo.locate();
          if (n !== serial.current) return;
        }
        if (!document.hidden && window.innerWidth <= 760) {
          requestAnimationFrame(() =>
            root.current
              ?.querySelector(".geoVoice")
              ?.scrollIntoView({ block: "start" }),
          );
        }
      }
      // Replaying or restoring a task must not re-save a removed bookmark.
      if (
        action === "send" &&
        !resumeId &&
        result?.answer?.kind === "hospitals"
      ) {
        const answer = result.answer as HospitalAnswer;
        if (
          answer.tool === "save" &&
          answer.ids.length === 1 &&
          answer.catalog.some((f) => f.id === answer.ids[0])
        )
          saveHospital(answer.ids[0], true);
      }
      // Only navigate on a fresh instruction for the route we just offered.
      // Restore, sync, replay and background tabs must never open a site.
      if (
        action === "send" &&
        !resumeId &&
        !document.hidden &&
        (!spoken || call.current) &&
        hospitals?.stage === "portal" &&
        result?.answer?.kind === "hospitals"
      ) {
        const next = result.answer as HospitalAnswer;
        const destination = portalDestination(next);
        if (
          next.stage === "handoff" &&
          next.ids[0] === hospitals.ids[0] &&
          destination &&
          destination === portalDestination(hospitals)
        ) {
          cancel();
          window.location.assign(destination);
          return;
        }
      }
      if (
        result?.repeat ||
        changedVisit(result) ||
        (result?.answer?.kind === "schedule" &&
          (result.answer as ScheduleAnswer).stage === "saved")
      ) {
        void refresh();
        notifyTabs("visits");
      }
      if (
        (result?.answer?.kind === "schedule" ||
          result?.answer?.kind === "swap" ||
          result?.answer?.kind === "follow") &&
        window.innerWidth <= 760 &&
        button
      )
        requestAnimationFrame(() =>
          root.current
            ?.querySelector(".scheduleBox")
            ?.scrollIntoView({ block: "start" }),
        );
      setLast(
        !result?.queue && (action === "send" || action === "repeat") && !button
          ? words.trim()
          : "",
      );
      setEntry("");
      setCaption(null);
      if (
        result &&
        action !== "hospital" &&
        shouldSpeak.current &&
        !resumeId &&
        !document.hidden &&
        (!spoken || call.current)
      )
        void play(result, locationState);
    } catch (e) {
      if (n === serial.current) {
        leaveCall();
        setPanel("talk");
        if ((e as Error).message === "network") disconnect();
        else if ((e as Error).message === "changed") {
          await sync();
          setError("changed");
        } else report(e);
      }
    } finally {
      if (n === serial.current) setPhase("idle");
    }
  }
  async function decode(wav: Blob) {
    const n = ++serial.current;
    setPhase("listening");
    const ctrl = new AbortController();
    inputRequest.current = ctrl;
    const timeout = setTimeout(() => ctrl.abort(), 90000);
    try {
      const data = await (
        await soundRequest("transcribe?mode=" + mode, wav, ctrl.signal)
      ).json();
      if (n !== serial.current) return;
      setCaption(data);
      setEntry(data.text);
      setPhase("idle");
    } catch (e) {
      if (n !== serial.current) return;
      const reason = (e as Error).message;
      if (hosted && ["silence", "unclear_audio"].includes(reason)) {
        setError("no_words");
        setPhase("idle");
      } else if (["silence", "unclear_audio"].includes(reason))
        await send("miss");
      else {
        report(e);
        setPhase("idle");
      }
    } finally {
      clearTimeout(timeout);
    }
  }
  function finish() {
    if (stopLive.current) {
      setPhase("listening");
      stopLive.current();
      return;
    }
    const chunk = desk.finish(true);
    if (chunk) void decode(chunk);
  }
  // Each spoken reply owns the speaker until Web Audio (or device TTS)
  // actually ends. A short gap clears the echo tail before the next turn.
  const listenAgain = useEffectEvent(() => {
    if (
      !call.current ||
      !alive.current ||
      document.hidden ||
      !idle ||
      playing ||
      locked ||
      panel !== "talk" ||
      stopLive.current
    )
      return;
    void begin();
  });
  useEffect(() => {
    if (!inCall) return;
    if (locked || error || !listen || panel !== "talk") {
      leaveCall();
      return;
    }
    if (!idle || playing) return;
    const timer = window.setTimeout(listenAgain, quiet ? 500 : 220);
    return () => clearTimeout(timer);
  }, [inCall, idle, playing, locked, error, listen, panel, quiet, mode]);

  function startMic() {
    if (canCall && idle && !document.hidden) {
      call.current = { quietSince: 0 };
      setInCall(true);
      setError("");
      // Never take a reply to an existing decision without first reading
      // the specific current offer. This also covers a resumed task.
      if (draft && (decision || checking)) {
        if (!playing) void play(draft);
        return;
      }
    }
    void begin();
  }

  function onWords(words: string, language: CallLanguage, unsure: boolean) {
    const session = call.current;
    if (!session || document.hidden) {
      cancel();
      return;
    }
    session.quietSince = 0;
    setQuiet(false);
    setUnclear(false);
    const control = callControl(words);
    if (control === "end") {
      endCall();
      return;
    }
    if (control === "pause") {
      disconnect();
      return;
    }
    if (
      control === "again" ||
      (unsure && (decision || checking || shareForRoute(words)))
    ) {
      setPhase("idle");
      setUnclear(unsure && control !== "again");
      if (draft) void play(draft);
      return;
    }
    if (control === "new") {
      if (draft) void send("new", "", undefined, false, language);
      else setPhase("idle");
      return;
    }
    if (control) {
      setMode(control);
      setPhase("idle");
      return;
    }
    // The patient's final words always go through the same versioned API
    // as Send. Never infer confirmation from a pause or a partial result.
    void send("send", words, undefined, false, language);
  }

  async function begin() {
    if (recording) {
      finish();
      return;
    }
    stop();
    setError("");
    setPhase("permission");
    setElapsed(0);
    setLevels(Array(25).fill(0));
    const n = ++serial.current;
    try {
      if (live) {
        if (listen) desk.unlock().catch(() => {});
        const ctrl = new AbortController();
        inputRequest.current = ctrl;
        let ended = false;
        const finishLive = liveDictation(
          liveLanguage,
          ctrl.signal,
          () => {
            if (call.current && !call.current.quietSince)
              call.current.quietSince = Date.now();
            setPhase("recording");
          },
          setPartial,
          (text, reason, unsure) => {
            ended = true;
            if (n !== serial.current || !alive.current) return;
            setPartial("");
            stopLive.current = null;
            if (call.current && reason === "no_words") {
              const since = (call.current.quietSince ||= Date.now());
              if (Date.now() - since < 60000) {
                setQuiet(true);
                setPhase("idle");
                return;
              }
              reason = "call_silent";
            }
            if (reason) {
              leaveCall();
              setError(reason);
              if (reason === "browser_down") setLive(false);
            } else if (call.current) {
              onWords(text, liveLanguage, !!unsure);
              return;
            } else {
              setCaption({ language: liveLanguage, uncertain: true });
              setEntry(text);
            }
            setPhase("idle");
          },
        );
        if (!ended) stopLive.current = finishLive;
        return;
      }
      await desk.record((v) => {
        setLevels((p) => [...p.slice(1), Math.min(1, Math.sqrt(v) * 2.5)]);
      }, finish);
      if (n === serial.current) setPhase("recording");
    } catch {
      if (n === serial.current) {
        leaveCall();
        desk.finish();
        setError("permission");
        setPhase("idle");
      }
    }
  }
  async function readFile(f: File) {
    const n = ++serial.current;
    stop();
    setError("");
    setPhase("listening");
    try {
      const wav = await desk.upload(f);
      if (n === serial.current) await decode(wav);
    } catch (e) {
      if (n === serial.current) {
        report(e);
        setPhase("idle");
      }
    }
  }
  // Guidance follows the speech selection even when the dashboard is English.
  const say = (en: string, hi: string, mix: string) =>
    liveLanguage === "hi" ? hi : liveLanguage === "mix" ? mix : en;
  const callHint = playing
    ? say(
        "Your mic will reopen after the reply.",
        "जवाब के बाद माइक अपने आप खुलेगा।",
        "Jawab ke baad mic khud on hoga.",
      )
    : unclear
      ? say(
          "I didn't catch that. Please say it again.",
          "साफ़ सुनाई नहीं दिया। फिर से बोलें।",
          "Saaf sunai nahi diya. Phir se boliye.",
        )
      : quiet
        ? say(
            "Still here. Speak when ready.",
            "जब चाहें, बोलें।",
            "Jab ready ho, boliye.",
          )
        : checking
          ? say(
              "Say the time with AM or PM.",
              "सुबह या दोपहर बताकर समय बोलें।",
              "AM ya PM ke saath time boliye.",
            )
          : decision
            ? say(
                "Say “Yes, confirm” or “No”.",
                "“हाँ, पुष्टि करें” या “नहीं” बोलें।",
                "“Haan, confirm kar do” ya “Nahi” boliye.",
              )
            : say(
                "Say “Repeat”, “New request” or “End call”.",
                "“दोबारा बोलो”, “नया सवाल” या “कॉल बंद करो” बोलें।",
                "“Dobara bolo”, “Naya sawaal” ya “Call band karo” boliye.",
              );
  const micLabel =
    canCall && idle
      ? t("Start hands-free call", "हैंड्स-फ़्री कॉल शुरू करें")
      : recording
        ? t("Stop recording", "रिकॉर्डिंग रोकें")
        : t("Start recording", "रिकॉर्डिंग शुरू करें");
  const intro = t("What can I help you with?", "आपको किस काम में मदद चाहिए?");
  return (
    <dialog
      ref={root}
      className="assistant"
      aria-labelledby="assistantTitle"
      onCancel={(e) => {
        e.preventDefault();
        if (panel === "talk") close();
        else show("talk");
      }}
    >
      <header className="voiceHeader">
        <div className="voiceTitle">
          <img src="/medivo.webp" alt="" width="34" />
          <h2 id="assistantTitle">{t("Talk to Medivo", "मेडिवो से बात करें")}</h2>
        </div>
        <div className="voiceActions">
          <button
            className="pauseCall"
            title={t("Pause and sign out", "कॉल रोकें और साइन आउट करें")}
            aria-label={t("Pause call", "कॉल रोकें")}
            onClick={disconnect}
          >
            <PhoneOff />
            <span>{t("Pause call", "कॉल रोकें")}</span>
          </button>
          <button
            className="iconBtn"
            aria-label={t("Spoken replies", "बोलकर जवाब")}
            title={t("Spoken replies", "बोलकर जवाब")}
            disabled={inCall}
            aria-pressed={listen}
            onClick={() => {
              if (listen) stop();
              else desk.unlock().catch(() => {});
              shouldSpeak.current = !listen;
              setListen(!listen);
            }}
          >
            {listen ? <Volume2 /> : <VolumeX />}
          </button>
          <button
            className="iconBtn"
            onClick={close}
            aria-label={t("Close", "बंद करें")}
          >
            <X />
          </button>
        </div>
      </header>
      {panel !== "talk" ? (
        <Activity
          task={panel === "trace" ? draft?.task_id : undefined}
          expire={expire}
          back={() => show("talk")}
          resume={(id) => {
            if (idle) void send("resume", "", id);
          }}
        />
      ) : (
        <div
          className={
            "voiceGrid" +
            (hospitals ? " finderGrid" : "") +
            (hospitals && !inCall && start?.intent === "hospitals"
              ? " finderFirst"
              : "")
          }
        >
          <section className={inCall ? "studio onCall" : "studio"}>
            {recovered && draft && (
              <div className="resumeLine">
                <Restored size={18} />
                {t(
                  "Identity verified · Call resumed",
                  "पहचान सत्यापित · कॉल फिर शुरू हुई",
                )}
              </div>
            )}
            <div className="spread speechOptions">
              <label className="language">
                <Languages size={17} />
                {names[selectedLanguage]}
                <ChevronDown size={15} />
                <select
                  aria-label={t("Speech language", "बोलने की भाषा")}
                  value={selectedLanguage}
                  disabled={!idle || inCall}
                  onChange={(e) => {
                    setMode(e.target.value as Mode);
                    if (e.target.value === "auto" && supportsLive)
                      preferLive(false);
                  }}
                >
                  {Object.entries(names).map(([v, n]) => (
                    <option key={v} value={v}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
              {hosted && hasDeviceVoice && (
                <label className="language">
                  <Volume2 size={16} />
                  {deviceVoice
                    ? t("Device voice", "डिवाइस की आवाज़")
                    : t("Medivo voice", "मेडिवो की आवाज़")}
                  <ChevronDown size={15} />
                  <select
                    aria-label={t("Reply voice", "जवाब की आवाज़")}
                    value={deviceVoice ? "device" : "medivo"}
                    disabled={!idle || inCall}
                    onChange={(e) => {
                      stop();
                      const choice = e.target.value;
                      portalStorage.setItem("mv-voice", choice);
                      setDeviceVoice(choice === "device");
                    }}
                  >
                    <option value="medivo">
                      {t("Medivo voice", "मेडिवो की आवाज़")}
                    </option>
                    <option value="device">
                      {t("Device voice", "डिवाइस की आवाज़")}
                    </option>
                  </select>
                </label>
              )}
              {draft && (
                <button
                  className="lightLink"
                  disabled={!idle || inCall}
                  onClick={() => send("new")}
                >
                  <RotateCcw size={15} />
                  {t("New request", "नया अनुरोध")}
                </button>
              )}
            </div>
            {last && (
              <p className="utterance" dir="auto">
                {last}
              </p>
            )}
            <div
              className={"voiceReply " + (draft ? "answered" : "")}
              role="status"
              aria-live="polite"
            >
              {phase === "loading" ? (
                <Busy />
              ) : draft ? (
                <>
                  <div className="playline">
                    <strong>Medivo · {names[draft.lang]}</strong>
                    <button
                      disabled={!idle || inCall}
                      onClick={() => (playing ? stop() : play(draft))}
                    >
                      {playing ? (
                        <Square size={14} />
                      ) : (
                        <Headphones size={15} />
                      )}{" "}
                      {playing
                        ? t("Stop audio", "आवाज़ रोकें")
                        : t("Play reply", "जवाब सुनें")}
                    </button>
                  </div>
                  <p lang={draft.lang === "en" ? "en" : "hi"}>
                    {hospitals?.stage === "near_me"
                      ? nearbySpeech(geo.state, hospitals, draft.lang)
                      : draft.message}
                  </p>
                </>
              ) : (
                <>
                  <h3>{intro}</h3>
                  <p>
                    {t(
                      "Speak in Hindi, English or Hinglish.",
                      "हिन्दी, अंग्रेज़ी या हिंग्लिश में बोलें।",
                    )}
                  </p>
                </>
              )}
            </div>
            {!inCall && (schedule || swap || manual || follow) && (
              <button
                className="jumpSchedule"
                onClick={() =>
                  root.current
                    ?.querySelector(".scheduleBox")
                    ?.scrollIntoView({ block: "start" })
                }
              >
                {schedule?.stage === "offer" ||
                follow?.stage === "offer" ||
                swap?.stage === "offered"
                  ? t("Review and confirm", "जाँचें और पुष्टि करें")
                  : t("View details", "विवरण देखें")}
                <ArrowDown size={16} />
              </button>
            )}
            {inCall && (
              <section
                className={"callBar" + (recording ? " hot" : "")}
                aria-label={t("Hands-free call", "हैंड्स-फ़्री कॉल")}
              >
                <div className="callStatus" role="status">
                  <strong>
                    <span className="callWave" aria-hidden="true">
                      <i />
                      <i />
                      <i />
                      <i />
                      <i />
                    </span>
                    {playing
                      ? t("Medivo is speaking", "मेडिवो बोल रहा है")
                      : recording
                        ? t("Listening…", "सुन रहे हैं…")
                        : waiting
                          ? t("One moment…", "एक क्षण…")
                          : t("Getting ready…", "तैयार हो रहे हैं…")}
                  </strong>
                  <span>{callHint}</span>
                </div>
                <button className="endCall" onClick={endCall}>
                  <PhoneOff size={21} /> {t("End call", "कॉल बंद करें")}
                </button>
                {partial && (
                  <p dir="auto" className="callCaption">
                    {partial}
                  </p>
                )}
              </section>
            )}
            {!locked && !inCall && (
              <>
                <div
                  className={
                    "capture " +
                    (recording ? "hot" : canCall && idle ? "startCall" : "")
                  }
                >
                  <button
                    type="button"
                    aria-label={micLabel}
                    className="record"
                    disabled={!(idle || recording)}
                    onClick={startMic}
                  >
                    {recording ? (
                      <Square fill="currentColor" size={23} />
                    ) : !idle ? (
                      <Busy />
                    ) : (
                      <Mic size={30} />
                    )}
                  </button>
                  <div className="recMeta" role="status">
                    {recording ? (
                      <>
                        {live ? (
                          <strong>{t("Listening…", "सुन रहे हैं…")}</strong>
                        ) : (
                          <div className="levels" aria-hidden="true">
                            {levels.map((v, i) => (
                              <i key={i} style={{ height: 4 + v * 26 }} />
                            ))}
                          </div>
                        )}
                        <span>
                          {t("Recording", "रिकॉर्डिंग")} · 0:
                          {String(elapsed).padStart(2, "0")} / 0:25
                        </span>
                      </>
                    ) : phase === "listening" ? (
                      t("Transcribing…", "लिख रहे हैं…")
                    ) : phase === "permission" ? (
                      t("Waiting for microphone…", "माइक्रोफ़ोन की अनुमति दें…")
                    ) : waiting ? (
                      t("One moment…", "एक क्षण…")
                    ) : (
                      <>
                        <strong>
                          {canCall
                            ? t("Start hands-free call", "हैंड्स-फ़्री कॉल शुरू करें")
                            : caption
                              ? t("Record again", "फिर से बोलें")
                              : t("Tap to speak", "बोलने के लिए दबाएँ")}
                        </strong>
                        <span>
                          {hosted
                            ? live
                              ? canCall
                                ? t(
                                    "Tap once. Speak and confirm by voice.",
                                    "एक बार दबाएँ। बोलकर सवाल और पुष्टि करें।",
                                  )
                                : t(
                                    "Review your words, then tap Send",
                                    "शब्द जाँचें और भेजें दबाएँ",
                                  )
                              : t(
                                  "Medivo processes audio without saving it.",
                                  "मेडिवो ऑडियो को बिना सेव किए समझता है।",
                                )
                            : t(
                                "Stop to review your words",
                                "रोककर अपने शब्द जाँचें",
                              )}
                        </span>
                      </>
                    )}
                  </div>
                  {!idle && !waiting && (
                    <button className="lightLink" onClick={cancel}>
                      {t("Cancel", "रद्द करें")}
                    </button>
                  )}
                </div>
                {supportsLive && (
                  <div className="liveSettings">
                    <label className="liveOption">
                      <input
                        type="checkbox"
                        checked={live}
                        disabled={!idle || inCall}
                        onChange={(e) => preferLive(e.target.checked)}
                      />
                      <span>
                        <strong>{t("Live dictation", "लाइव डिक्टेशन")}</strong>
                        <small>
                          {t(
                            "Your browser may send audio to its speech provider.",
                            "ब्राउज़र ऑडियो अपनी स्पीच सेवा को भेज सकता है।",
                          )}
                        </small>
                      </span>
                    </label>
                    {live && (
                      <label className="liveOption">
                        <input
                          type="checkbox"
                          checked={review}
                          disabled={!idle || inCall}
                          onChange={(e) => preferLive(true, e.target.checked)}
                        />
                        {t("Review before sending", "भेजने से पहले जाँचें")}
                      </label>
                    )}
                  </div>
                )}
                <form
                  className="composer"
                  onSubmit={(e) => {
                    e.preventDefault();
                    send();
                  }}
                >
                  <label htmlFor="caption">
                    {caption
                      ? (caption.uncertain
                          ? t("Please check this carefully", "कृपया ध्यान से जाँचें")
                          : t("Review your words", "अपने शब्द जाँचें")) +
                        " · " +
                        names[caption.language]
                      : checking
                        ? t("Or type the time", "या समय लिखें")
                        : t("Or type a message", "या लिखकर भेजें")}
                  </label>
                  <div className="editor">
                    <textarea
                      id="caption"
                      value={partial || entry}
                      ref={box}
                      maxLength={400}
                      disabled={!idle || inCall}
                      rows={2}
                      placeholder={
                        checking
                          ? t(
                              "Hour, minutes and AM or PM",
                              "घंटे, मिनट और सुबह या दोपहर",
                            )
                          : t("Type your request…", "अपना अनुरोध लिखें…")
                      }
                      onChange={(e) => {
                        setEntry(e.target.value);
                        setError("");
                      }}
                      onKeyDown={(e) => {
                        if (
                          e.key === "Enter" &&
                          !e.shiftKey &&
                          !e.nativeEvent.isComposing
                        ) {
                          e.preventDefault();
                          send();
                        }
                      }}
                    />
                    <div className="spread">
                      <button
                        type="button"
                        disabled={!idle || inCall}
                        className="attach"
                        title={t(
                          "Upload audio up to 25 seconds",
                          "25 सेकंड की ऑडियो फ़ाइल चुनें",
                        )}
                        onClick={() => file.current?.click()}
                      >
                        <Paperclip size={16} />
                        {t("Audio file", "ऑडियो फ़ाइल")}
                      </button>
                      <input
                        hidden
                        type="file"
                        accept="audio/*"
                        ref={file}
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) readFile(f);
                          e.target.value = "";
                        }}
                      />
                      <button
                        className="send"
                        disabled={!idle || !entry.trim()}
                      >
                        {t("Send", "भेजें")}
                      </button>
                    </div>
                  </div>
                </form>
              </>
            )}
            {error && (
              <p className="error" role="alert">
                {errorText(error, t) || message(error)}
              </p>
            )}
            {!locked && !inCall && (
              <div className="voiceFoot">
                <ShieldCheck size={17} />
                <span>{t("Audio isn’t saved", "ऑडियो सेव नहीं होता")}</span>
                <button
                  className="lightLink"
                  onClick={() => send("staff")}
                  disabled={!idle || inCall}
                >
                  {t("Ask staff", "स्टाफ़ से पूछें")}
                </button>
              </div>
            )}
            <nav className="requestNav">
              <button disabled={!idle || inCall} onClick={() => show("tasks")}>
                <History size={16} />
                {t("Recent requests", "हाल के अनुरोध")}
              </button>
              {draft && (
                <button
                  disabled={!idle || inCall}
                  onClick={() => show("trace")}
                >
                  <Route size={16} />
                  {t("View steps", "चरण देखें")}
                </button>
              )}
              {draft?.answer && (
                <button
                  className="toResult"
                  onClick={() =>
                    root.current
                      ?.querySelector(".clinicResult")
                      ?.scrollIntoView({ block: "start" })
                  }
                >
                  <ArrowDown size={16} />
                  {t("Details", "विवरण")}
                </button>
              )}
            </nav>
          </section>
          {hospitals?.stage === "near_me" ? (
            <NearPanel
              key={draft!.task_id + ":" + draft!.version}
              voiceDrive={voiceDrive}
              voice={hospitals}
              initial={hospitals}
              leave={cancel}
              show={(id) => {
                cancel();
                void send("hospital", id, undefined, true, undefined, {
                  opd_date: "",
                  opd_time: "",
                });
              }}
            />
          ) : hospitals ? (
            <HospitalPanel
              key={draft!.task_id + ":" + draft!.version}
              answer={hospitals}
              leave={cancel}
              disabled={!idle || inCall}
              submit={(key, form) =>
                void send("hospital", key, undefined, true, undefined, form)
              }
              mic={() => {
                startMic();
                requestAnimationFrame(() =>
                  root.current
                    ?.querySelector(".studio")
                    ?.scrollIntoView({ block: "start" }),
                );
              }}
            />
          ) : follow ? (
            <FollowPanel
              a={follow}
              disabled={!idle || inCall}
              ask={(words) => void send("send", words, undefined, true)}
              refresh={() => void updateReceipt()}
              close={close}
            />
          ) : repeat || manual ? (
            <TimeCheck
              items={manual?.items}
              choose={(n) => void send("send", "option " + n, undefined, true)}
              check={repeat}
              visit={visit as import("./shared").Visit | undefined}
              stage={
                swap?.stage || schedule?.stage || manual?.stage || "current"
              }
              trip={
                schedule?.trip
                  ? { ...schedule.trip, margin: schedule.margin }
                  : swap?.travel
                    ? { ...swap.travel, margin: swap.margin }
                    : undefined
              }
              close={close}
            />
          ) : swap ? (
            <Swap
              a={swap}
              disabled={!idle || inCall}
              ask={(text) => void send("send", text, undefined, true)}
              close={close}
              refresh={() => void sync()}
            />
          ) : schedule ? (
            <Schedule
              a={schedule}
              deadline={
                typeof draft?.fields.deadline === "string"
                  ? draft.fields.deadline
                  : undefined
              }
              name={name}
              disabled={!idle || inCall}
              ask={(text) => void send("send", text, undefined, true)}
              close={close}
              refresh={() => void sync()}
            />
          ) : draft?.answer ? (
            <Clinic
              answer={draft.answer as Answer}
              mode={draft.lang}
              disabled={!idle || inCall}
              ask={(text) => void send("send", text)}
            />
          ) : (
            <Draft
              turn={draft}
              fill={(v) => {
                if (idle && !locked && !inCall) {
                  setEntry(v);
                  setCaption(null);
                  setError("");
                  box.current?.focus();
                }
              }}
            />
          )}
        </div>
      )}
    </dialog>
  );
}
