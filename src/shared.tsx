import { hosted } from "./dictation";
import { requestHeaders, portalStorage } from "./preview";
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useId,
  useState,
  type ReactNode,
} from "react";
import {
  ChevronDown,
  Globe2,
  ShieldCheck,
  X,
  LoaderCircle,
} from "lucide-react";

type Language = "en" | "hi";
export const Locale = createContext<{
  lang: Language;
  setLang: (l: Language) => void;
}>({ lang: "en", setLang: () => {} });
export function useLocale() {
  const { lang, setLang } = useContext(Locale);
  const t = (en: string, hi: string) => (lang === "en" ? en : hi);
  const date = (value: string, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(lang + "-IN", {
      timeZone: "Asia/Kolkata",
      ...options,
    }).format(new Date(value));
  const day = (x: string) =>
    date(x, {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  const time = (x: string) =>
    date(x, { hour: "numeric", minute: "2-digit", hour12: true }).toUpperCase();
  return { lang, t, setLang, date, day, time };
}
export type Visit = {
  id: string;
  starts: string;
  service: "scan" | "review" | "consult" | "dental";
  clinician: "A" | "B" | "C" | "D" | "scan";
  room: number;
  duration: number;
  state: "confirmed" | "completed" | "cancelled" | "rescheduled";
};
export type Patient = { code: string; en: string; hi: string };
export type Account = {
  checks?: Record<string, import("./TimeCheck").CheckInfo>;
  patient: Patient;
  expires: string;
  visits: Visit[];
  history: { visit: string; event: string; happened: string }[];
};
export type Letter = { patient: string; expires: string; code: string };
export async function api<T = unknown>(
  path: string,
  body?: Record<string, string>,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  let response;
  try {
    response = await fetch("/api/" + path, {
      method: body ? "POST" : "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: {
        ...requestHeaders,
        ...extraHeaders,
        ...(body ? { "content-type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(hosted ? 60000 : 10000),
    });
  } catch {
    throw new Error("network");
  }
  if (!response.ok) {
    const reason = await response.json().catch(() => ({}));
    throw new Error(reason.error || "network");
  }
  return response.json();
}
type PreviewDemo = {
  direct: boolean;
  autoMeera?: boolean;
  rehearsal?: boolean;
  publicDemo?: boolean;
  signedIn?: boolean;
};
export async function previewDemo(): Promise<PreviewDemo> {
  // The same private server may be viewed through a forwarded local port.
  // Only the server knows which demo modes are enabled.
  const demo = await api<PreviewDemo>("demo");
  // The optional second profile is available only on the hosted origin.
  if (
    !demo.publicDemo &&
    !demo.rehearsal &&
    !window.location.hostname.endsWith("--preview.chatgpt.site")
  )
    demo.direct = false;
  return demo;
}
const tabHeader = "x-medivo-demo-tab";
export function clearDemoTab() {
  delete requestHeaders[tabHeader];
}
export async function startDemoTab() {
  // Private Meera preview only. An embedded browser may block session cookies.
  // Keep this scoped session in memory and never put it in a URL or storage.
  const { tab } = await api<{ tab: string }>(
    "demo/start",
    { patient: "MV-1042" },
    { [tabHeader]: "new" },
  );
  if (!tab) throw new Error("unavailable");
  requestHeaders[tabHeader] = tab;
}
export function useError() {
  const { t } = useLocale();
  const errors: Record<string, string> = {
    restricted: t(
      "This case cannot be changed. Refresh the queue.",
      "मामला नहीं बदला जा सकता। सूची फिर लोड करें।",
    ),
    invalid: t("Check the format and try again.", "सही फ़ॉर्मेट में दोबारा भरें।"),
    unknown: t(
      "We couldn’t find that ID. Try a demo profile below.",
      "यह आईडी नहीं मिली। नीचे से एक डेमो प्रोफ़ाइल चुनें।",
    ),
    wrong: t(
      "That code doesn’t match. Check your inbox and try again.",
      "कोड मेल नहीं खाता। इनबॉक्स देखकर फिर कोशिश करें।",
    ),
    expired: t(
      "This code is no longer valid. Request a new one.",
      "यह कोड अब मान्य नहीं है। नया कोड मँगाएँ।",
    ),
    slow: t(
      "Too many attempts. Please try again in a few minutes.",
      "बहुत बार कोशिश की गई। कुछ मिनट बाद फिर कोशिश करें।",
    ),
    locked: t(
      "Incorrect operator PIN. Try again.",
      "ऑपरेटर पिन गलत है। फिर कोशिश करें।",
    ),
    format: t(
      "Enter a patient ID such as MV-1042.",
      "मरीज़ आईडी दर्ज करें, जैसे MV-1042।",
    ),
    digits: t("Enter all six digits.", "सभी छह अंक भरें।"),
    pin: t(
      "Enter the eight-digit operator PIN.",
      "आठ अंकों का ऑपरेटर पिन दर्ज करें।",
    ),
  };
  return (key: string) =>
    errors[key] ||
    t(
      "Unable to connect. Please try again.",
      "कनेक्शन उपलब्ध नहीं है। फिर कोशिश करें।",
    );
}
export function Brand() {
  return (
    <div className="brand">
      <img src="/medivo.webp" width="43" height="43" alt="" />
      Medivo
    </div>
  );
}
export function LanguageMenu() {
  const { lang, t, setLang } = useLocale();
  return (
    <label className="language">
      <Globe2 size={18} />
      <span>{t("English", "हिन्दी")}</span>
      <ChevronDown size={16} />
      <select
        aria-label={t("Language", "भाषा")}
        value={lang}
        onChange={(e) => setLang(e.target.value as Language)}
      >
        <option value="en">English</option>
        <option value="hi">हिन्दी</option>
      </select>
    </label>
  );
}
export function Avatar({ code }: { code: string }) {
  if (code === "MV-3010")
    return (
      <span className="avatar riya" aria-hidden="true">
        RS
      </span>
    );
  return (
    <span
      aria-hidden="true"
      className={"avatar " + (code === "MV-1042" ? "meera" : "arjun")}
    />
  );
}
export function Alert({ reason }: { reason: string }) {
  const message = useError();
  return reason ? (
    <p className="error" role="alert">
      {message(reason)}
    </p>
  ) : null;
}
export function Busy() {
  const { t } = useLocale();
  return (
    <LoaderCircle
      role="status"
      aria-label={t("Loading", "लोड हो रहा है")}
      className="spin"
      size={22}
    />
  );
}
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const { t } = useLocale();
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        e.stopPropagation();
        close();
      }}
      aria-labelledby={titleId}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="modalBody">
        <div className="spread">
          <h2 id={titleId}>{title}</h2>
          <button
            className="iconBtn"
            aria-label={t("Close", "बंद करें")}
            onClick={close}
          >
            <X size={22} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Privacy() {
  const { t } = useLocale();
  const [about, setAbout] = useState(false);
  return (
    <>
      <button className="privacy" onClick={() => setAbout(true)}>
        <ShieldCheck size={18} />
        {t("Privacy & security", "गोपनीयता और सुरक्षा")}
      </button>
      {about && (
        <Modal
          title={t("Privacy & security", "गोपनीयता और सुरक्षा")}
          close={() => setAbout(false)}
        >
          <p>
            {t(
              "This demo uses fictional patients and a local test inbox. Please use only the demo IDs. No real SMS is sent.",
              "यह डेमो काल्पनिक मरीज़ों और टेस्ट इनबॉक्स का उपयोग करता है। केवल डेमो आईडी इस्तेमाल करें। कोई असली SMS नहीं भेजा जाता।",
            )}
          </p>
          <p>
            {hosted
              ? t(
                  "Live dictation uses your browser’s speech provider. Turn it off to have Medivo process recordings without saving audio. New voice questions can be sent as you finish speaking. Review changes before confirming. Use fictional details only.",
                  "लाइव डिक्टेशन ब्राउज़र की स्पीच सेवा से चलता है। इसे बंद करने पर मेडिवो बिना सेव किए ऑडियो समझता है। बोलना पूरा होते ही नया सवाल भेजा जा सकता है। बदलाव जाँचकर ही पुष्टि करें। काल्पनिक जानकारी दें।",
                )
              : t(
                  "The Medivo server processes speech without saving audio or transcripts. Drafts expire after 30 minutes. Demo staff see a request category and your demo ID when you ask for help or a request needs review.",
                  "मेडिवो का सर्वर आवाज़ और बातचीत को सेव किए बिना उसे समझता है। मसौदा 30 मिनट बाद समाप्त हो जाता है। मदद या समीक्षा के लिए डेमो स्टाफ़ को अनुरोध का प्रकार और आपकी डेमो आईडी दिखती है।",
                )}
          </p>
          <p>
            {t(
              "Saved hospital IDs, visit plans and checklists are kept in this browser. Anyone who opens this profile can view them. Remove them on shared devices. Near me uses your browser’s location for five minutes. Map tiles and nearby searches share the visible area with OpenStreetMap services. Show driving route sends both endpoints to OSM routing. Directions and map searches open Google Maps with the hospital destination.",
              "सहेजे गए अस्पताल और योजनाएँ इस ब्राउज़र में रहते हैं। साझा डिवाइस पर इन्हें हटा दें। मेरे आसपास के लिए लोकेशन पाँच मिनट तक इस्तेमाल होती है। OpenStreetMap को नक्शे का इलाका मिलता है। कार का रास्ता चुनने पर शुरू और अंत की लोकेशन OSM को मिलती हैं। दिशा या नक्शे पर खोजने के लिए अस्पताल का पता गूगल मैप्स में खुलता है।",
            )}
          </p>
          <p>
            {hosted
              ? t(
                  "All profiles in this browser share a temporary demo clinic. Use Switch patient to test a swap. Visits reset when the server sleeps or restarts.",
                  "इस ब्राउज़र की सभी प्रोफ़ाइल एक अस्थायी डेमो क्लिनिक साझा करती हैं। अदला-बदली के लिए मरीज़ बदलें। सर्वर बंद होने या दोबारा शुरू होने पर डेटा रीसेट होता है।",
                )
              : t(
                  "A sign-in code works once and expires after 5 minutes. Patient sessions last 30 minutes. On a shared device, sign out and lock the test inbox when you finish.",
                  "साइन-इन कोड एक बार काम करता है और 5 मिनट में समाप्त हो जाता है। सत्र 30 मिनट का है। साझा डिवाइस पर साइन आउट करें और टेस्ट इनबॉक्स लॉक करें।",
                )}
          </p>
        </Modal>
      )}
    </>
  );
}
export function notifyTabs(action: string) {
  portalStorage.setItem("mv-sync", action + "-" + Date.now());
}
