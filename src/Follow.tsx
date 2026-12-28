import { hosted } from "./dictation";
import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowRight,
  BellRing,
  CarFront,
  Check,
  ChevronRight,
  Clock3,
  Copy,
  KeyRound,
  MapPin,
  MessageSquareText,
  RefreshCw,
  ShieldCheck,
  Ticket,
  UserRound,
  X,
} from "lucide-react";
import {
  api,
  Alert,
  Brand,
  Busy,
  LanguageMenu,
  Modal,
  useLocale,
  type Visit,
} from "./shared";
import { useVisitInfo, type Start } from "./Schedule";
import "./follow.css";

type Topic = "reminder" | "pickup";
type Helper = "kavya" | "dev";
export type FollowAnswer = {
  kind: "follow";
  demoPin?: string;
  topic: Topic | "both";
  stage: string;
  visit?: Visit;
  visit_id?: string;
  id?: string;
  helper?: Helper;
  due?: string;
  expires?: string;
  lead?: number;
  target?: string;
  items?: Visit[];
  remove?: boolean;
  receipt?: string;
  attempts?: number;
  simulated?: boolean;
  sms?: string;
  starts?: string;
  delivered_at?: string;
  invalid?: boolean;
};
function useFollow() {
  const { t, time, date } = useLocale();
  const names = {
    kavya: t("Kavya Rao", "काव्या राव"),
    dev: t("Dev Singh", "देव सिंह"),
  };
  const statuses: Record<string, string> = {
    scheduled: t("Scheduled", "तय हुआ"),
    pending: t("Unverified", "पुष्टि बाकी"),
    delivered: t("Delivered to test inbox", "टेस्ट इनबॉक्स में पहुँचा"),
    failed: t("Delivery failed", "भेजा नहीं गया"),
    cancelled: t("Cancelled", "रद्द हुआ"),
    active: t("Ready to share", "साझा करने के लिए तैयार"),
    used: t("Viewed once", "एक बार देखा गया"),
    expired: t("Expired", "समय समाप्त"),
    revoked: t("Revoked", "अनुमति वापस ली"),
    superseded: t("No longer valid", "अब मान्य नहीं"),
    changed: t("Check the latest visit", "नई मुलाकात जाँचें"),
    none: t("Nothing set", "कुछ तय नहीं"),
    empty: t("No matching visit", "मुलाकात नहीं मिली"),
    declined: t("No changes", "कोई बदलाव नहीं"),
  };
  const short = (s: string) =>
    date(s, { day: "numeric", month: "short" }) + " · " + time(s);
  return { t, time, short, names, statuses };
}

type Reveal = { gate: string; time: string };
function Redeem({ id, onUsed }: { id: string; onUsed?: () => void }) {
  const { t, names, short } = useFollow();
  const [helper, setHelper] = useState("");
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [view, setView] = useState<Reveal | null>(null);
  const [closed, setClosed] = useState(false);
  const dismiss = () => {
    setClosed(true);
    setView(null);
  };
  useEffect(() => {
    if (!view) return;
    const hide = () => {
      if (document.hidden) dismiss();
    };
    window.addEventListener("pagehide", dismiss);
    document.addEventListener("visibilitychange", hide);
    return () => {
      window.removeEventListener("pagehide", dismiss);
      document.removeEventListener("visibilitychange", hide);
    };
  }, [view]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy || !helper || pin.length !== 8) return;
    setBusy(true);
    setError("");
    try {
      const data = await api<Reveal>("pickup/redeem", { id, helper, pin });
      setView(data);
      onUsed?.();
    } catch (e) {
      const reason = (e as Error).message;
      setError(
        reason === "network"
          ? t(
              "Connection lost. Check with the sender before retrying.",
              "कनेक्शन टूट गया। दोबारा कोशिश से पहले भेजने वाले से पूछें।",
            )
          : reason === "slow"
            ? t(
                "Too many attempts. Please wait five minutes.",
                "बहुत प्रयास हुए। पाँच मिनट बाद फिर कोशिश करें।",
              )
            : t(
                "Unable to open this pass. Check your details or ask the sender.",
                "पास नहीं खुला। जानकारी जाँचें या भेजने वाले से पूछें।",
              ),
      );
    } finally {
      setPin("");
      setBusy(false);
    }
  }
  if (closed)
    return (
      <p role="status">
        {t("This one-time view has closed.", "एक बार का दृश्य बंद हो गया है।")}
      </p>
    );
  if (view)
    return (
      <section className="revealed" aria-live="polite">
        <MapPin size={26} />
        <h2>{t(view.gate, "गेट 2")}</h2>
        <p>{short(view.time)} IST</p>
        <button className="textLink" onClick={dismiss}>
          <X size={16} />
          {t("Close view", "बंद करें")}
        </button>
      </section>
    );
  return (
    <form className="helperForm" onSubmit={submit}>
      <p>
        {t(
          "The gate and time appear once. Closing or leaving this view hides them.",
          "गेट और समय एक ही बार दिखेंगे। पेज बंद करने या छोड़ने पर जानकारी छिप जाएगी।",
        )}
      </p>
      <label htmlFor="recipient">{t("Verified helper", "सत्यापित सहायक")}</label>
      <select
        id="recipient"
        value={helper}
        required
        onChange={(e) => setHelper(e.target.value)}
        disabled={busy}
      >
        <option value="">{t("Choose your name", "अपना नाम चुनें")}</option>
        {Object.entries(names).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
      <label htmlFor="helperPin">{t("Helper PIN", "सहायक पिन")}</label>
      <div className="inputWrap">
        <KeyRound size={18} />
        <input
          id="helperPin"
          type="password"
          autoComplete="off"
          inputMode="numeric"
          value={pin}
          disabled={busy}
          required
          minLength={8}
          maxLength={8}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
        />
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <button
        className="primary"
        disabled={busy || pin.length !== 8 || !helper}
      >
        {busy ? (
          <Busy />
        ) : (
          <>
            <Ticket size={18} />
            {t("Reveal once", "एक बार देखें")}
          </>
        )}
      </button>
    </form>
  );
}

export function HelperPage() {
  const { t } = useLocale();
  const [id, setId] = useState(() => window.location.hash.slice(1));
  useEffect(() => {
    const update = () => setId(window.location.hash.slice(1));
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return (
    <div className="helperPage">
      <header className="spread">
        <Brand />
        <LanguageMenu />
      </header>
      <main>
        <div className="passSeal">
          <CarFront size={26} />
        </div>
        <div className="demoFlag">{t("Demo · single use", "डेमो · एक बार")}</div>
        <h1>{t("Pickup pass", "पिकअप पास")}</h1>
        {/^[0-9a-f-]{36}$/i.test(id) ? (
          <Redeem key={id} id={id} />
        ) : (
          <p>{t("Use the full link from the sender.", "पूरा लिंक खोलें।")}</p>
        )}
      </main>
    </div>
  );
}

function Share({ id, refresh }: { id: string; refresh: () => void }) {
  const { t } = useLocale();
  const [copy, setCopy] = useState<"ready" | "done" | "manual">("ready");
  const [preview, show] = useState(false);
  const link = location.origin + "/pickup#" + id;
  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link);
      setCopy("done");
    } catch {
      setCopy("manual");
    }
  }
  return (
    <>
      <div className="passActions">
        <button className="followButton" onClick={copyLink}>
          {copy === "done" ? <Check size={16} /> : <Copy size={16} />}
          {copy === "done"
            ? t("Link copied", "लिंक कॉपी हुआ")
            : t("Copy pass link", "पास का लिंक कॉपी करें")}
        </button>
        <button className="textLink tryPass" onClick={() => show(true)}>
          {t("Try helper view", "सहायक दृश्य देखें")}
          <ArrowRight size={16} />
        </button>
      </div>
      {copy === "manual" && (
        <input
          className="manualCopy"
          aria-label={t("Pass link", "पास का लिंक")}
          value={link}
          readOnly
          onFocus={(e) => e.currentTarget.select()}
        />
      )}
      {preview && (
        <Modal
          title={t("Helper view", "सहायक दृश्य")}
          close={() => {
            show(false);
            refresh();
          }}
        >
          <Redeem key={id} id={id} />
        </Modal>
      )}
    </>
  );
}

function DeliveryStatus({ refresh, id }: { refresh: () => void; id?: string }) {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  async function deliver() {
    if (!id || running) return;
    setRunning(true);
    setError("");
    try {
      await api("follow/" + id + "/preview", {});
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setRunning(false);
      refresh();
    }
  }
  const { t } = useLocale();
  useEffect(() => {
    const handle = setInterval(refresh, 4000);
    const last = setTimeout(() => clearInterval(handle), 90000);
    return () => {
      clearInterval(handle);
      clearTimeout(last);
    };
  }, []);
  return (
    <div className="advanceJob">
      {hosted && id && (
        <>
          <button className="textLink" disabled={running} onClick={deliver}>
            <MessageSquareText size={16} />{" "}
            {t("Simulate SMS now", "अभी टेस्ट SMS भेजें")}
          </button>
          <Alert reason={error} />
        </>
      )}
      <button className="textLink" onClick={refresh}>
        <RefreshCw size={16} />
        {t("Check test inbox", "टेस्ट इनबॉक्स जाँचें")}
      </button>
    </div>
  );
}

function TicketBody({ a, refresh }: { a: FollowAnswer; refresh: () => void }) {
  const { t, short, time, statuses, names } = useFollow();
  const pickup = a.topic === "pickup";
  const stage = a.stage;
  const offer = stage === "offer";
  const start = a.visit?.starts || a.starts;
  if (!a.due) return <p className="quietStatus">{statuses[stage]}</p>;
  return (
    <div className="followContent" data-stage={stage}>
      <section
        className={"followTicket " + (pickup ? "rideTicket" : "smsTicket")}
      >
        <div className="ticketTop">
          {pickup ? <CarFront size={20} /> : <MessageSquareText size={20} />}
          <strong>
            {pickup
              ? t("One-time pickup", "एक बार का पिकअप")
              : t("SMS reminder", "एसएमएस रिमाइंडर")}
          </strong>
          {a.receipt && <small>#{a.receipt}</small>}
        </div>
        <div className="followTime">
          <div>
            <strong>{time(a.due)}</strong>
            <small>{short(a.due).split(" · ")[0]} · IST</small>
          </div>
          <b>
            {pickup
              ? t("Gate 2", "गेट 2")
              : a.lead
                ? a.lead + t(" min early", " मिनट पहले")
                : "SMS"}
          </b>
        </div>
        <div className="ticketBottom">
          <span>
            <UserRound size={16} />
            {pickup && a.helper ? names[a.helper] : a.target}
          </span>
          {start && (
            <span>
              <Clock3 size={16} />
              {pickup && a.expires
                ? t("Expires ", "मान्य समय ") + short(a.expires)
                : t("Visit ", "मुलाकात ") + short(start)}
            </span>
          )}
        </div>
      </section>
      {!offer && (
        <div role="status" className={"proofLine " + stage}>
          {["active", "delivered", "scheduled"].includes(stage) ? (
            <ShieldCheck size={18} />
          ) : (
            <Clock3 size={16} />
          )}
          {statuses[stage]}
          {stage === "scheduled" &&
            !!a.attempts &&
            t(" · retrying", " · फिर कोशिश जारी")}
        </div>
      )}
      {stage === "active" && a.demoPin && (
        <details className="demoPin">
          <summary>{t("Show helper PIN", "सहायक का पिन दिखाएँ")}</summary>
          <strong>{a.demoPin}</strong> ·{" "}
          {t("Share separately from the link.", "लिंक से अलग भेजें।")}
        </details>
      )}
      {stage === "active" && a.id && <Share id={a.id} refresh={refresh} />}
      {stage === "scheduled" && <DeliveryStatus refresh={refresh} id={a.id} />}
      {a.sms && (
        <div className="localMessage">
          <small>
            {a.simulated
              ? t("Test clock · SMS inbox", "टेस्ट घड़ी · एसएमएस इनबॉक्स")
              : t("SMS test inbox", "एसएमएस टेस्ट इनबॉक्स")}
          </small>
          <p>{a.sms}</p>
        </div>
      )}
    </div>
  );
}

export function FollowPanel({
  a,
  disabled,
  ask,
  refresh,
  close,
}: {
  a: FollowAnswer;
  disabled: boolean;
  ask: (text: string) => void;
  refresh: () => void;
  close: () => void;
}) {
  const { t, short, names } = useFollow();
  const { title } = useVisitInfo();
  const pickup = a.topic === "pickup";
  const stage = a.stage;
  const choice = (label: string, phrase: string) => (
    <button
      className="followPick"
      key={phrase}
      disabled={disabled}
      onClick={() => ask(phrase)}
    >
      {label}
      <ChevronRight size={17} />
    </button>
  );
  return (
    <aside
      className={
        "notes clinicResult scheduleBox followPanel" +
        (a.remove ? " cancelling" : "")
      }
      data-stage={stage}
    >
      <div className="scheduleLabel">
        {pickup ? <Ticket size={21} /> : <BellRing size={20} />}
        <h3>
          {a.remove
            ? t("Confirm removal", "हटाने की पुष्टि करें")
            : a.topic === "both"
              ? t("Choose one first", "पहले एक चुनें")
              : pickup
                ? t("Pickup pass", "पिकअप पास")
                : t("Visit reminder", "मुलाकात का संदेश")}
        </h3>
      </div>
      {a.visit && (
        <div className="followVisit">
          {title(a.visit)} · {short(a.visit.starts)}
        </div>
      )}
      {stage === "pick" ? (
        a.items?.map((v, i) =>
          choice(title(v) + " · " + short(v.starts), "option " + (i + 1)),
        )
      ) : stage === "choose" ? (
        <>
          {choice(t("SMS reminder", "एसएमएस रिमाइंडर"), "set a reminder")}
          {choice(t("Pickup pass", "पिकअप पास"), "pickup pass")}
        </>
      ) : stage === "lead" ? (
        <>
          {a.invalid && (
            <div className="changeNotice">
              {t(
                "Choose a future time before the visit.",
                "मुलाकात से पहले का आगामी समय चुनें।",
              )}
            </div>
          )}
          {[
            [t("30 minutes before", "30 मिनट पहले"), "30 minutes"],
            [t("1 hour before", "1 घंटा पहले"), "1 hour"],
            [t("2 hours before", "2 घंटे पहले"), "2 hours"],
            [t("1 day before", "1 दिन पहले"), "24 hours"],
          ].map(([label, phrase]) => choice(label, phrase))}
        </>
      ) : stage === "helper" ? (
        Object.entries(names).map(([alias, name]) => choice(name, alias))
      ) : (
        <TicketBody a={a} refresh={refresh} />
      )}
      {stage === "offer" ? (
        <div className="followDecision">
          <button
            className="approveVisit"
            disabled={disabled}
            onClick={() => ask("confirm")}
          >
            {a.remove
              ? pickup
                ? t("Revoke pass", "पास रद्द करें")
                : t("Cancel reminder", "संदेश रद्द करें")
              : pickup
                ? t("Create one-time pass", "एक बार का पास बनाएँ")
                : t("Schedule reminder", "संदेश तय करें")}
            <Check size={17} />
          </button>
          <button
            className="declineVisit"
            disabled={disabled}
            onClick={() => ask("no")}
          >
            {t("No, thanks", "नहीं, धन्यवाद")}
          </button>
        </div>
      ) : ["active", "scheduled"].includes(stage) ? (
        <button
          className="textLink stopGrant"
          disabled={disabled}
          onClick={() => ask(pickup ? "revoke pickup pass" : "cancel reminder")}
        >
          {pickup
            ? t("Revoke pass", "पास रद्द करें")
            : t("Cancel reminder", "संदेश रद्द करें")}
        </button>
      ) : stage === "pending" ? (
        <button className="textLink" disabled={disabled} onClick={refresh}>
          <RefreshCw size={16} />
          {t("Check status", "स्थिति जाँचें")}
        </button>
      ) : ["pick", "helper", "lead", "choose"].includes(stage) ? (
        <button
          className="textLink skipFollow"
          disabled={disabled}
          onClick={() => ask("no")}
        >
          {t("Not now", "अभी नहीं")}
        </button>
      ) : (
        <button className="textLink skipFollow" onClick={close}>
          {t("Back to visits", "मुलाकातें देखें")}
          <ArrowRight size={16} />
        </button>
      )}
      <div className="followFine">
        {pickup
          ? stage === "used"
            ? t(
                "Revoking cannot erase a view that already happened.",
                "पहले देखी जानकारी नहीं मिट सकती।",
              )
            : t(
                "Only the gate and time. Your name and visit stay private.",
                "सिर्फ़ गेट और समय। नाम और मुलाकात निजी रहेंगे।",
              )
          : t(
              "Demo only. Messages stay in your test inbox.",
              "डेमो संदेश सिर्फ़ आपके टेस्ट इनबॉक्स में रहेंगे।",
            )}
      </div>
    </aside>
  );
}

export function FollowCenter({
  begin,
  close,
  expire,
}: {
  begin: (s: Start) => void;
  close: () => void;
  expire: () => void;
}) {
  const { t } = useLocale();
  const [rows, setRows] = useState<FollowAnswer[]>();
  const [error, setError] = useState("");
  async function refresh() {
    try {
      setRows(await api<FollowAnswer[]>("follow"));
      setError("");
    } catch (e) {
      const err = (e as Error).message;
      if (err === "signed_out") expire();
      else setError(err);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  return (
    <Modal close={close} title={t("Reminders & passes", "संदेश और पास")}>
      <div className="followCenter">
        <div className="startFollow">
          <button onClick={() => begin({ intent: "reminder" })}>
            <BellRing size={18} />
            {t("Set reminder", "संदेश तय करें")}
          </button>
          <button onClick={() => begin({ intent: "pickup" })}>
            <Ticket size={19} />
            {t("Pickup pass", "पिकअप पास")}
          </button>
        </div>
        <div className="spread">
          <h3>{t("Test inbox", "टेस्ट इनबॉक्स")}</h3>
          <button
            className="iconBtn"
            aria-label={t("Refresh status", "स्थिति जाँचें")}
            onClick={refresh}
          >
            <RefreshCw size={17} />
          </button>
        </div>
        {error ? (
          <Alert reason={error} />
        ) : !rows ? (
          <Busy />
        ) : !rows.length ? (
          <p>
            {t(
              "Choose a visit to set an SMS reminder or share a one-time pickup pass.",
              "संदेश या पिकअप पास के लिए मुलाकात चुनें।",
            )}
          </p>
        ) : (
          rows.map((a) => (
            <section className="followRecord" key={a.id}>
              <TicketBody a={a} refresh={refresh} />
              {["scheduled", "active"].includes(a.stage) &&
                a.topic !== "both" && (
                  <button
                    className="textLink"
                    onClick={() =>
                      begin({ intent: a.topic as Topic, visit: a.visit_id })
                    }
                  >
                    {t("Manage with Medivo", "मेडिवो से प्रबंधित करें")}
                    <ArrowRight size={15} />
                  </button>
                )}
            </section>
          ))
        )}
      </div>
    </Modal>
  );
}
