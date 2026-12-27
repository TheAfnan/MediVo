import { useEffect, useState } from "react";
import {
  FlaskConical,
  Send,
  Headset,
  LockKeyhole,
  RefreshCw,
  Check,
} from "lucide-react";
import { Alert, api, Brand, LanguageMenu, useLocale } from "./shared";
type Item = {
  patient: string;
  case: string;
  requested: string;
  seen: string | null;
  claimed: string | null;
  resolved: string | null;
  verified_time?: string;
  last_task: [string, string] | null;
  reason:
    | "clinical"
    | "emergency"
    | "uncertain"
    | "human"
    | "directory"
    | "guide"
    | "travel"
    | "calendar"
    | "repeat_time"
    | "save_check"
    | "exchange";
};
export function Staff() {
  const { t, time, date } = useLocale();
  const [desk, setDesk] = useState<{
    scenario: string | null;
    jobs: { ref: string; patient: string; due: string }[];
  } | null>(null);
  const [cases, setCases] = useState<Item[] | null>(null);
  const [err, fail] = useState("");
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const loaded = cases !== null;
  useEffect(() => {
    let alive = true;
    async function load() {
      try {
        const [result, tools] = await Promise.all([
          api<Item[]>("staff"),
          api<NonNullable<typeof desk>>("staff/demo"),
        ]);
        if (alive) {
          setCases(result);
          setDesk(tools);
          fail("");
        }
      } catch (e) {
        if (alive) {
          setCases(null);
          const code = (e as Error).message;
          if (code !== "locked") fail(code);
        }
      }
    }
    if (!busy) load();
    const timer = setInterval(() => {
      if (loaded && !busy) load();
    }, 5000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [refresh, loaded, busy]);
  async function change(url: string) {
    if (busy) return;
    if (url === "unlock" && pin.length !== 8) {
      fail("pin");
      return;
    }
    setBusy(true);
    fail("");
    try {
      await api("staff/" + url, url === "unlock" ? { pin } : {});
      if (url === "lock") setCases(null);
      setRefresh((r) => r + 1);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setBusy(false);
      setPin("");
    }
  }
  const reasons = {
    repeat_time: t(
      "Help confirm the appointment time",
      "मुलाकात के समय की पुष्टि करें",
    ),
    save_check: t("Recheck saved booking", "बुकिंग दोबारा जाँचें"),
    exchange: t("Verify appointment after swap", "अदला-बदली के बाद समय जाँचें"),
    travel: t("Travel deadline cannot be met", "यात्रा के लिए समय नहीं मिल पाया"),
    calendar: t("No suitable vacancy", "उपयुक्त समय नहीं मिला"),
    directory: t("Directory unavailable", "क्लिनिक सूची उपलब्ध नहीं"),
    guide: t("Guide needs verification", "निर्देश की पुष्टि आवश्यक"),
    clinical: t("Clinical question", "चिकित्सकीय सवाल"),
    emergency: t("Emergency language", "आपात स्थिति का उल्लेख"),
    uncertain: t("Clarification needed", "अधिक जानकारी चाहिए"),
    human: t("Staff requested", "स्टाफ़ से बात करने का अनुरोध"),
  };
  return (
    <div className="operator">
      <header className="spread">
        <Brand />
        <LanguageMenu />
      </header>
      <main className={"mailBox " + (loaded ? "queueList" : "")}>
        <div className="spread">
          <div className="symbol">
            <Headset size={26} />
          </div>
          {loaded && (
            <button
              className="lightLink"
              disabled={busy}
              onClick={() => change("lock")}
            >
              <LockKeyhole size={16} />
              {t("Lock", "लॉक करें")}
            </button>
          )}
        </div>
        <h1>{t("Staff review", "स्टाफ़ समीक्षा")}</h1>
        <p className="intro">
          {t(
            "Demo cases only. Acknowledging a request tells the patient it’s been seen.",
            "केवल डेमो अनुरोध। पुष्टि करने से मरीज़ को पता चलेगा कि अनुरोध देखा गया है।",
          )}
        </p>
        {!cases ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              change("unlock");
            }}
          >
            <label className="fieldTop" htmlFor="staff-pin">
              {t("Staff PIN", "स्टाफ़ पिन")}
            </label>
            <div className="inputWrap">
              <LockKeyhole size={18} />
              <input
                type="password"
                autoComplete="off"
                inputMode="numeric"
                id="staff-pin"
                placeholder={t("8-digit staff PIN", "8 अंकों का स्टाफ़ पिन")}
                value={pin}
                maxLength={8}
                onChange={(e) => {
                  setPin(e.target.value.replace(/\D/g, ""));
                  fail("");
                }}
              />
            </div>
            <button className="primary" disabled={busy}>
              {t("Unlock queue", "अनुरोध देखें")}
            </button>
          </form>
        ) : (
          <>
            <div className="spread">
              <h2>
                {
                  cases.filter(
                    (v) =>
                      !v.seen ||
                      (!v.resolved &&
                        !["clinical", "emergency"].includes(v.reason)),
                  ).length
                }{" "}
                {t("pending", "लंबित")}
              </h2>
              <button
                className="lightLink"
                onClick={() => setRefresh((r) => r + 1)}
              >
                <RefreshCw size={16} />
                {t("Refresh", "रीफ़्रेश")}
              </button>
            </div>
            {desk && (desk.jobs.length > 0 || desk.scenario) && (
              <section className="deskTools">
                <h3>
                  <FlaskConical size={17} />
                  {t("Clinic simulator", "क्लिनिक सिम्युलेटर")}
                </h3>
                {desk.scenario && (
                  <label>
                    {t("Appointment calendar", "अपॉइंटमेंट कैलेंडर")}
                    <select
                      id="scenario"
                      value={desk.scenario}
                      disabled={busy}
                      onChange={(e) => change("scenario/" + e.target.value)}
                    >
                      <option value="normal">
                        {t("Normal hours", "सामान्य समय")}
                      </option>
                      <option value="lose">
                        {t(
                          "Take the offered slot on confirmation",
                          "पुष्टि करते समय स्लॉट भरें",
                        )}
                      </option>
                      <option value="delay">
                        {t("30-minute clinic delay", "क्लिनिक में 30 मिनट की देरी")}
                      </option>
                    </select>
                  </label>
                )}
                {desk.jobs.map((j) => (
                  <div key={j.ref} className="releaseJob">
                    <span>
                      {j.patient}
                      <small>
                        {t("Test SMS", "टेस्ट संदेश")} ·{" "}
                        {date(j.due, { day: "numeric", month: "short" })} ·{" "}
                        {time(j.due)}
                      </small>
                    </span>
                    <button
                      disabled={busy}
                      className="send testDeliver"
                      onClick={() => change("reminders/" + j.ref + "/advance")}
                    >
                      <Send size={15} />
                      {t("Run delivery", "अभी भेजें")}
                    </button>
                  </div>
                ))}
                <small>
                  {t(
                    "Fictional records only. Messages stay in the test inbox.",
                    "केवल डेमो डेटा। संदेश टेस्ट इनबॉक्स में रहते हैं।",
                  )}
                </small>
              </section>
            )}
            {cases.length === 0 && (
              <p className="empty">
                {t("No requests yet.", "अभी कोई अनुरोध नहीं है।")}
              </p>
            )}
            {cases.map((v) => (
              <div key={v.case} className="queueRow">
                <div>
                  <strong>{reasons[v.reason]}</strong>
                  <small>
                    {v.patient} ·{" "}
                    {date(v.requested, { day: "numeric", month: "short" })} ·{" "}
                    {time(v.requested)} IST
                  </small>
                  {v.verified_time && (
                    <p>
                      {t("Last verified visit", "अंतिम सत्यापित मुलाकात")} ·{" "}
                      {date(v.verified_time, {
                        day: "numeric",
                        month: "short",
                      })}{" "}
                      · {time(v.verified_time)} IST
                    </p>
                  )}
                  {v.last_task && (
                    <small>
                      {t("Last draft", "पिछला मसौदा")} · {t(...v.last_task)}
                    </small>
                  )}
                </div>
                {v.resolved ? (
                  <span className="state">
                    <Check size={14} />
                    {t("Resolved", "समीक्षा पूरी")}
                  </span>
                ) : v.claimed ? (
                  <div className="staffOperations">
                    <span>{t("Under review", "समीक्षा जारी")}</span>
                    <button
                      disabled={busy}
                      className="send"
                      onClick={() => change(v.case + "/resolve")}
                    >
                      {t("Resolve", "पूरा करें")}
                    </button>
                  </div>
                ) : !["clinical", "emergency"].includes(v.reason) ? (
                  <div className="staffOperations">
                    {!v.seen ? (
                      <button
                        className="lightLink"
                        disabled={busy}
                        onClick={() => change(v.case + "/ack")}
                      >
                        {t("Acknowledge", "पुष्टि करें")}
                      </button>
                    ) : (
                      <span>{t("Acknowledged", "देखा गया")}</span>
                    )}
                    <button
                      disabled={busy}
                      className="send"
                      onClick={() => change(v.case + "/claim")}
                    >
                      {t("Claim", "समीक्षा लें")}
                    </button>
                  </div>
                ) : v.seen ? (
                  <span className="state">
                    <Check size={14} />
                    {t("Acknowledged", "देखा गया")}
                  </span>
                ) : (
                  <button
                    disabled={busy}
                    className="send"
                    onClick={() => change(v.case + "/ack")}
                  >
                    {t("Acknowledge", "पुष्टि करें")}
                  </button>
                )}
              </div>
            ))}
          </>
        )}
        <Alert reason={err} />
        <a className="textLink backToSign" href="/">
          {t("Patient portal", "मरीज़ पोर्टल")}
        </a>
      </main>
    </div>
  );
}
