import { hosted } from "./dictation";
import { useEffect, useState, useRef, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  IdCard,
  Inbox,
  Check,
  Copy,
  LockKeyhole,
  MailOpen,
  RefreshCw,
} from "lucide-react";
import {
  api,
  Alert,
  Avatar,
  Brand,
  Busy,
  LanguageMenu,
  Modal,
  Privacy,
  useLocale,
  notifyTabs,
  previewDemo,
  type Letter,
} from "./shared";

const profiles = [
  { code: "MV-1042", en: "Meera Sharma", hi: "मीरा शर्मा" },
  { code: "MV-2086", en: "Arjun Mehta", hi: "अर्जुन मेहता" },
  { code: "MV-3010", en: "Riya Singh", hi: "रिया सिंह" },
];
function CodeDialog({
  close,
  apply,
}: {
  close: () => void;
  apply: (code: string) => void;
}) {
  const { t } = useLocale();
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<{ code: string }>("code/inline", { pin });
      apply(result.code);
    } catch (err) {
      setError((err as Error).message);
      setPin("");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal title={t("Test inbox", "टेस्ट इनबॉक्स")} close={close}>
      <form onSubmit={submit} className="codeAccess">
        <label htmlFor="inlinePin" className="fieldTop">
          {t("Operator PIN", "ऑपरेटर पिन")}
        </label>
        <div className="inputWrap">
          <LockKeyhole size={19} />
          <input
            id="inlinePin"
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
            autoComplete="off"
            type="password"
            inputMode="numeric"
            readOnly={busy}
            minLength={8}
            maxLength={8}
            required
          />
        </div>
        <Alert reason={error} />
        <button className="primary" disabled={busy || pin.length !== 8}>
          {busy ? <Busy /> : t("Fill my sign-in code", "मेरा साइन-इन कोड भरें")}
        </button>
      </form>
    </Modal>
  );
}

export function Login({
  returning,
  onLogin,
  expired,
}: {
  returning: boolean;
  onLogin: (meera?: boolean) => Promise<void>;
  expired: boolean;
}) {
  const { t, lang } = useLocale();
  const [help, setHelp] = useState(false);
  const [value, setValue] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(expired);
  const [sent, setSent] = useState(false);
  const [wait, setWait] = useState(0);
  const [direct, setDirect] = useState<typeof profiles>(hosted ? profiles : []);
  const [autoMeera, setAutoMeera] = useState(hosted);
  const [manual, setManual] = useState(false);
  const [showCode, setShowCode] = useState(false);
  useEffect(() => {
    // Never show the private OTP form while a public profile request is in flight.
    if (hosted) return;
    let active = true;
    previewDemo()
      .then((result) => {
        if (!active) return;
        setAutoMeera(!!result.autoMeera);
        if (!returning || result.publicDemo)
          setDirect(
            profiles.filter(
              ({ code }) =>
                !!result.publicDemo ||
                (code === "MV-1042" && (result.autoMeera || result.direct)) ||
                (code === "MV-2086" && result.direct),
            ),
          );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [returning]);
  const quick = direct.length > 0 && !manual && (!returning || hosted) && !sent;
  const openPatient = async (patient: string) => {
    if (busy) return;
    if (patient === "MV-1042" && autoMeera) return onLogin(true);
    setBusy(true);
    setError("");
    setValue(patient);
    try {
      if (hosted) {
        const demo = await previewDemo();
        if (!demo.publicDemo) throw new Error("unavailable");
      }
      await api("demo/start", { patient });
      notifyTabs("login");
      await onLogin();
    } catch (e) {
      const reason = (e as Error).message;
      if (!hosted && (reason === "expired" || reason === "unavailable"))
        setDirect([]);
      setError(reason);
    } finally {
      setBusy(false);
    }
  };
  const input = useRef<HTMLInputElement>(null);
  const otp = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (sent) otp.current?.focus();
  }, [sent]);
  useEffect(() => {
    if (wait > 0) {
      const timer = setTimeout(() => setWait(wait - 1), 1000);
      return () => clearTimeout(timer);
    }
  }, [wait]);
  const id = value
    .trim()
    .toUpperCase()
    .replace(/^MV(\d{4})$/, "MV-$1");
  const meeraSelected = autoMeera && id === "MV-1042";
  const submit = async (e?: FormEvent, resend = false) => {
    e?.preventDefault();
    if (busy) return;
    setNotice(false);
    setError("");
    if (meeraSelected) return onLogin(true);
    if (!/^MV-\d{4}$/.test(id)) {
      setError("format");
      input.current?.focus();
      return;
    }
    setValue(id);
    setBusy(true);
    try {
      if (sent && !resend) {
        if (code.length !== 6) {
          setError("digits");
          otp.current?.focus();
          return;
        }
        await api("verify", { code });
        notifyTabs("login");
        await onLogin();
      } else {
        await api("code", { patient: id });
        setSent(true);
        setCode("");
        setWait(30);
        otp.current?.focus();
      }
    } catch (e) {
      const err = (e as Error).message;
      if (err === "direct_only") return onLogin(true);
      setError(err);
      if (err === "expired") setWait(0);
      if (sent) {
        setCode("");
        otp.current?.focus();
      }
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="entry">
      <div className="authPanel">
        <header className="spread">
          <Brand />
          <LanguageMenu />
        </header>
        <main className="signin">
          {quick ? (
            <>
              <h1>{t("Choose a patient", "मरीज़ चुनें")}</h1>
              <p className="intro">
                {t(
                  "Open a demo dashboard without a sign-in code.",
                  "बिना साइन-इन कोड के डेमो डैशबोर्ड खोलें।",
                )}
              </p>
              <div className="directProfiles">
                {direct.map((p) => (
                  <button
                    key={p.code}
                    className="profile directProfile"
                    disabled={busy}
                    onClick={() => openPatient(p.code)}
                  >
                    <Avatar code={p.code} />
                    <span>
                      {p[lang]}
                      <small>{p.code}</small>
                    </span>
                    {busy && p.code === value ? (
                      <Busy />
                    ) : (
                      <ArrowRight size={21} />
                    )}
                  </button>
                ))}
              </div>
              <Alert reason={error} />
              {!hosted && (
                <button
                  className="textLink useId"
                  disabled={busy}
                  onClick={() => {
                    setManual(true);
                    setError("");
                    setValue("");
                  }}
                >
                  <IdCard size={18} />
                  {t("Use a patient ID", "मरीज़ आईडी से साइन इन करें")}
                </button>
              )}
            </>
          ) : !sent ? (
            <>
              {direct.length > 0 && manual && !returning && (
                <button
                  className="textLink back"
                  disabled={busy}
                  onClick={() => {
                    setManual(false);
                    setError("");
                    setValue("");
                  }}
                >
                  <ArrowLeft size={18} />
                  {t("Back to demo profiles", "डेमो प्रोफ़ाइल पर वापस जाएँ")}
                </button>
              )}
              <h1>
                {returning
                  ? t("Resume your call", "कॉल फिर शुरू करें")
                  : t("Welcome back", "स्वागत है")}
              </h1>
              <p className="intro">
                {returning
                  ? t(
                      "Verify your identity with a new code. We’ll recheck your last request with the clinic.",
                      "नए कोड से अपनी पहचान की पुष्टि करें। हम क्लिनिक से आपका पिछला अनुरोध जाँचेंगे।",
                    )
                  : t(
                      "Sign in to view your appointments and visit history.",
                      "अपनी अपॉइंटमेंट और पिछली मुलाकातें देखने के लिए साइन इन करें।",
                    )}
              </p>
              {notice && (
                <p className="notice" role="status">
                  {t(
                    "Your session expired. Please sign in again.",
                    "आपका सत्र समाप्त हो गया। फिर से साइन इन करें।",
                  )}
                </p>
              )}
              <form onSubmit={submit} noValidate>
                <div className="spread fieldTop">
                  <label htmlFor="patient">
                    {t("Patient ID", "मरीज़ आईडी")}
                  </label>
                  <button
                    type="button"
                    className="textLink"
                    onClick={() => setHelp(true)}
                  >
                    {t("Need help?", "मदद चाहिए?")}
                  </button>
                </div>
                <div className={"inputWrap " + (error ? "invalid" : "")}>
                  <IdCard size={22} />
                  <input
                    id="patient"
                    ref={input}
                    autoCapitalize="characters"
                    aria-invalid={!!error}
                    name="patient"
                    autoComplete="username"
                    placeholder={t(
                      "Enter your patient ID",
                      "अपनी मरीज़ आईडी दर्ज करें",
                    )}
                    maxLength={12}
                    value={value}
                    onChange={(e) => {
                      setValue(e.target.value.toUpperCase());
                      setError("");
                    }}
                    readOnly={busy}
                  />
                </div>
                <Alert reason={error} />
                <button className="primary" disabled={busy}>
                  {busy ? (
                    <Busy />
                  ) : (
                    <>
                      {meeraSelected
                        ? t("Open Meera’s dashboard", "मीरा का डैशबोर्ड खोलें")
                        : t("Send sign-in code", "साइन-इन कोड भेजें")}{" "}
                      <ArrowRight size={20} />
                    </>
                  )}
                </button>
              </form>
              <p className="or">
                {t("Or choose a demo profile", "या एक डेमो प्रोफ़ाइल चुनें")}
              </p>
              <div className="profiles">
                {profiles.map((p) => (
                  <button
                    className="profile"
                    key={p.code}
                    disabled={busy}
                    aria-pressed={value === p.code}
                    onClick={() => {
                      setValue(p.code);
                      setError("");
                      setNotice(false);
                      input.current?.focus();
                    }}
                  >
                    <Avatar code={p.code} />
                    <span>
                      {p[lang]}
                      <small>
                        {p.code}
                        {p.code === "MV-3010"
                          ? " · " + t("New patient", "नई मरीज़")
                          : ""}
                      </small>
                    </span>
                    {value === p.code && <Check size={15} />}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <button
                className="textLink back"
                disabled={busy}
                onClick={() => {
                  setSent(false);
                  setError("");
                  setCode("");
                }}
              >
                <ArrowLeft size={18} />
                {t("Change patient ID", "मरीज़ आईडी बदलें")}
              </button>
              <h1>{t("Check your inbox", "इनबॉक्स देखें")}</h1>
              <p className="intro">
                {t("We sent a six-digit code for ", "छह अंकों का कोड ")}
                <strong>{value}</strong>
                {t(
                  " to the test inbox. It expires in 5 minutes.",
                  " के लिए टेस्ट इनबॉक्स में भेजा गया है। यह 5 मिनट तक मान्य है।",
                )}
              </p>
              <div className="inboxCallout">
                <button
                  type="button"
                  className="textLink"
                  disabled={busy}
                  onClick={() => setShowCode(true)}
                >
                  <Inbox size={17} />
                  {t("Test inbox", "टेस्ट इनबॉक्स")}
                </button>
                <span>{t("Operator PIN required", "ऑपरेटर पिन ज़रूरी है")}</span>
              </div>
              {showCode && (
                <CodeDialog
                  close={() => setShowCode(false)}
                  apply={(c) => {
                    setShowCode(false);
                    setCode(c);
                    setError("");
                    otp.current?.focus();
                  }}
                />
              )}
              <form onSubmit={submit} noValidate>
                <label className="fieldTop" htmlFor="code">
                  {t("Sign-in code", "साइन-इन कोड")}
                </label>
                <div className={"inputWrap digits " + (error ? "invalid" : "")}>
                  <input
                    id="code"
                    name="code"
                    ref={otp}
                    aria-invalid={!!error}
                    value={code}
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    maxLength={6}
                    placeholder="000000"
                    readOnly={busy}
                    onChange={(e) => {
                      setCode(e.target.value.replace(/\D/g, ""));
                      setError("");
                    }}
                  />
                </div>
                <Alert reason={error} />
                <button className="primary" disabled={busy}>
                  {busy ? (
                    <Busy />
                  ) : (
                    <>
                      {t("Verify and sign in", "पुष्टि करके साइन इन करें")}
                      <ArrowRight size={20} />
                    </>
                  )}
                </button>
              </form>
              <button
                className="textLink resend"
                disabled={busy || wait > 0}
                onClick={() => submit(undefined, true)}
              >
                {wait
                  ? t(
                      "Resend code in " + wait + "s",
                      wait + " सेकंड बाद नया कोड मँगाएँ",
                    )
                  : t("Resend code", "फिर से कोड भेजें")}
              </button>
            </>
          )}
        </main>
        <footer className="spread">
          <Privacy />
          <span>{t("Demo access", "डेमो एक्सेस")}</span>
        </footer>
      </div>
      <div className="illustration">
        <img src="/jaipur.webp" fetchPriority="high" alt="" />
      </div>
      {help && (
        <Modal
          title={t("How to sign in", "साइन इन कैसे करें")}
          close={() => setHelp(false)}
        >
          <ol className="help">
            <li>
              {t(
                "Select Meera or Arjun to fill in a fictional patient ID.",
                "डेमो आईडी के लिए मीरा या अर्जुन चुनें।",
              )}
            </li>
            <li>
              {t(
                "Select “Send sign-in code”. No real text message will be sent.",
                "“साइन-इन कोड भेजें” चुनें। कोई असली SMS नहीं जाएगा।",
              )}
            </li>
            <li>
              {t(
                "Select Test inbox and enter the operator PIN here to fill your code.",
                "टेस्ट इनबॉक्स चुनें और कोड भरने के लिए यहीं ऑपरेटर पिन दर्ज करें।",
              )}
            </li>
            <li>
              {t("Select “Verify and sign in”.", "“पुष्टि करके साइन इन करें” चुनें।")}
            </li>
          </ol>
        </Modal>
      )}
    </div>
  );
}

export function TestInbox() {
  const { t, time } = useLocale();
  const [letters, setLetters] = useState<Letter[] | null>(null);
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const [rev, setRev] = useState(0);
  const load = async () => {
    try {
      setLetters(await api<Letter[]>("inbox"));
      setError("");
    } catch (e) {
      setLetters(null);
      if ((e as Error).message !== "locked") setError("network");
    }
  };
  useEffect(() => {
    load();
    function storage(e: StorageEvent) {
      if (e.key === "mv-sync" && e.newValue?.startsWith("lock")) {
        setLetters(null);
        setPin("");
      }
    }
    window.addEventListener("storage", storage);
    return () => window.removeEventListener("storage", storage);
  }, [rev]);
  useEffect(() => {
    if (!letters || busy) return;
    const timer = setTimeout(load, 4000);
    return () => clearTimeout(timer);
  }, [letters, busy]);
  const unlock = async (e: FormEvent) => {
    e.preventDefault();
    if (pin.length !== 8) {
      setError("pin");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api("inbox/unlock", { pin });
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPin("");
      setBusy(false);
    }
  };
  const lock = async () => {
    setBusy(true);
    try {
      await api("inbox/lock", {});
      setLetters(null);
      notifyTabs("lock");
    } catch {
      setError("network");
      setLetters(null);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="operator">
      <header className="spread">
        <Brand />
        <LanguageMenu />
      </header>
      <main className="mailBox">
        <div className="symbol">
          <MailOpen size={27} />
        </div>
        <div className="demoFlag">
          {t("Demo · operators only", "डेमो · केवल ऑपरेटर")}
        </div>
        <h1>{t("Test inbox", "टेस्ट इनबॉक्स")}</h1>
        {letters === null ? (
          <>
            <p className="intro">
              {t(
                "For demo operators only. Use the separate inbox PIN supplied with your demo.",
                "सिर्फ़ डेमो ऑपरेटर के लिए। डेमो के साथ मिले अलग इनबॉक्स पिन का उपयोग करें।",
              )}
            </p>
            <form onSubmit={unlock}>
              <label className="fieldTop" htmlFor="pin">
                {t("Operator PIN", "ऑपरेटर पिन")}
              </label>
              <div className="inputWrap">
                <LockKeyhole size={19} />
                <input
                  id="pin"
                  type="password"
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder={t("8-digit PIN", "8 अंकों का पिन")}
                  maxLength={8}
                  value={pin}
                  onChange={(e) => {
                    setPin(e.target.value.replace(/\D/g, ""));
                    setError("");
                  }}
                />
              </div>
              <Alert reason={error} />
              <button className="primary" disabled={busy}>
                {busy ? <Busy /> : t("Unlock inbox", "इनबॉक्स खोलें")}
              </button>
            </form>
          </>
        ) : (
          <>
            <p className="intro">
              {t(
                "Use the code beside your patient ID in the original sign-in tab.",
                "पहले टैब में अपनी मरीज़ आईडी के सामने दिया कोड भरें।",
              )}
            </p>
            {letters.length === 0 ? (
              <p className="empty">
                {t(
                  "No active codes. New requests appear here automatically.",
                  "कोई मान्य कोड नहीं है। नया कोड यहाँ अपने आप दिखेगा।",
                )}
              </p>
            ) : (
              letters.map((m) => (
                <div key={m.expires} className="letter">
                  <div>
                    <strong>{m.patient}</strong>
                    <small>
                      {t("Expires ", "समाप्ति ") + time(m.expires) + " IST"}
                    </small>
                  </div>
                  <output>{m.code}</output>
                  <button
                    className="iconBtn"
                    aria-label={t("Copy code for ", "कोड कॉपी करें ") + m.patient}
                    onClick={async () => {
                      try {
                        await navigator.clipboard.writeText(m.code);
                        setCopied(m.expires);
                        setTimeout(() => setCopied(""), 1800);
                      } catch {
                        setError("copy");
                      }
                    }}
                  >
                    {copied === m.expires ? (
                      <Check size={18} />
                    ) : (
                      <Copy size={18} />
                    )}
                  </button>
                </div>
              ))
            )}
            {error === "copy" ? (
              <p role="alert">
                {t("Select the code to copy it manually.", "कोड चुनकर कॉपी करें।")}
              </p>
            ) : (
              <Alert reason={error} />
            )}
            <div className="spread mailControls">
              <button className="textLink" onClick={() => setRev((v) => v + 1)}>
                <RefreshCw size={16} />
                {t("Refresh", "रीफ़्रेश")}
              </button>
              <button className="textLink" onClick={lock} disabled={busy}>
                <LockKeyhole size={16} />
                {t("Lock inbox", "इनबॉक्स लॉक करें")}
              </button>
            </div>
          </>
        )}
        <a href="/" className="textLink backToSign">
          <ArrowLeft size={16} />
          {t("Patient portal", "मरीज़ पोर्टल")}
        </a>
      </main>
    </div>
  );
}
