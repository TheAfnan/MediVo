import { useEffect, useRef, useState } from "react";
import {
  ArrowLeftRight,
  ArrowRight,
  CalendarDays,
  Check,
  ChevronRight,
  Clock3,
  Hourglass,
  LockKeyhole,
  RefreshCw,
  ShieldCheck,
  Stethoscope,
  Sunrise,
  Sun,
  SlidersHorizontal,
  MapPin,
  Headset,
} from "lucide-react";
import { api, useLocale, type Visit } from "./shared";
import { useVisitInfo } from "./Schedule";
import "./swap.css";

export type SwapAnswer = {
  kind: "swap";
  stage: string;
  old?: Visit;
  items?: Visit[];
  low?: string;
  high?: string;
  until?: string;
  starts?: string;
  token?: string;
  opening?: Visit;
  margin?: number;
  travel?: { bus: string; ride: number };
};
const monitoring = ["waiting", "offered", "accepted"];
export function SwapEntry({
  open,
  watch,
  refresh,
}: {
  open: () => void;
  watch: boolean;
  refresh: () => Promise<void>;
}) {
  const { t } = useLocale();
  const [stage, change] = useState("");
  const last = useRef("");
  const update = useRef(refresh);
  update.current = refresh;
  useEffect(() => {
    if (!watch) return;
    let live = true,
      id = 0;
    const load = async () => {
      try {
        const v = await api<{ stage: string } | null>("voice/exchange");
        if (!live) return;
        const next = v?.stage || "";
        if (last.current && !next) void update.current();
        last.current = next;
        change(next);
        if (monitoring.includes(next) || next === "review")
          id = window.setTimeout(load, 3700);
      } catch {
        if (live) id = window.setTimeout(load, 9000);
      }
    };
    void load();
    return () => {
      live = false;
      clearTimeout(id);
    };
  }, [watch]);
  const titles: Record<string, string> = {
    waiting: t("Looking for a match", "खोज जारी है"),
    offered: t("Review a new time", "नया समय देखें"),
    accepted: t("Approval recorded", "सहमति दर्ज हुई"),
    review: t("Staff review needed", "स्टाफ़ समीक्षा"),
    pending: t("Checking your swap", "जाँच जारी है"),
  };
  return (
    <button onClick={open} className={"swapEntry " + stage}>
      <span className="exchangeMark">
        <ArrowLeftRight size={22} />
      </span>
      <span>
        <strong>{titles[stage] || t("Private swap", "निजी अदला-बदली")}</strong>
        <small>
          {monitoring.includes(stage)
            ? t("View your request", "अपना अनुरोध देखें")
            : t("Same doctor, another time", "उसी डॉक्टर के साथ दूसरा समय")}
        </small>
      </span>
      <ChevronRight size={18} />
    </button>
  );
}
function Expiry({ until }: { until: string }) {
  const { t } = useLocale();
  const [now, update] = useState(Date.now);
  useEffect(() => {
    const id = setInterval(() => update(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const left = Math.max(0, Math.ceil((Date.parse(until) - now) / 1000));
  return (
    <div className="swapTimer">
      <Clock3 size={15} />
      {left
        ? t("Expires in", "समय शेष")
        : t("Checking status", "जाँच जारी है")}{" "}
      {left > 0 && (
        <b>
          {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
        </b>
      )}
    </div>
  );
}
export function Swap({
  a,
  ask,
  disabled,
  close,
  refresh,
}: {
  a: SwapAnswer;
  ask: (s: string) => void;
  disabled: boolean;
  close: () => void;
  refresh: () => void;
}) {
  const { t, date, time } = useLocale();
  const { title, clinician, location } = useVisitInfo();
  const { stage, old, starts, until, opening } = a;
  const [lo, setLo] = useState("10:00");
  const [hi, setHi] = useState("11:30");
  const clock = (s: string) => time("2026-01-01T" + s + ":00+05:30");
  const step =
    stage === "verified"
      ? 3
      : stage === "accepted"
        ? 2
        : stage === "offered"
          ? 1
          : 0;
  const titles: Record<string, string> = {
    choose: t("Choose a visit", "मुलाकात चुनें"),
    window: t("When works for you?", "कौन सा समय ठीक है?"),
    preferences: t("Check your preferences", "अपनी पसंद जाँचें"),
    waiting: t("Looking for a match", "खोज जारी है"),
    offered: t("Review your swap", "नया समय जाँचें"),
    accepted: t("You approved", "आपने सहमति दी"),
    verified: t("Swap confirmed", "अदला-बदली पूरी हुई"),
    vacancy: t("An opening is available", "खाली समय मिला"),
    closed: t("Request closed", "अनुरोध बंद है"),
    expired: t("Request expired", "समय समाप्त"),
    review: t("Staff review needed", "स्टाफ़ जाँच ज़रूरी है"),
    absent: t("No eligible visits", "कोई उपयुक्त मुलाकात नहीं"),
    blocked: t("Swap unavailable", "अदला-बदली उपलब्ध नहीं"),
    obsolete: t("Visit updated", "मुलाकात बदली"),
    busy: t("Active search", "खोज जारी है"),
    date: t("Same day only", "उसी दिन का समय चुनें"),
  };
  const heading = titles[stage] || t("Private swap", "निजी अदला-बदली");
  const primary = (label: string, value: string) => (
    <button
      className="approveVisit swapAction"
      disabled={disabled}
      onClick={() => ask(value)}
    >
      {stage === "offered" ? <Check size={18} /> : <ArrowLeftRight size={18} />}
      {label}
    </button>
  );
  const other = (label: string, value: string) => (
    <button
      className="declineVisit"
      disabled={disabled}
      onClick={() => ask(value)}
    >
      {label}
    </button>
  );
  const edit = (
    <button
      className="editSwap"
      disabled={disabled}
      onClick={() => ask("change window")}
    >
      <SlidersHorizontal size={15} />
      {t("Change time range", "समय सीमा बदलें")}
    </button>
  );
  const proposed = starts || opening?.starts;
  const closed = [
    "closed",
    "expired",
    "review",
    "absent",
    "blocked",
    "busy",
    "obsolete",
    "date",
    "verified",
  ].includes(stage);
  const Mark =
    stage === "verified"
      ? ShieldCheck
      : stage === "review"
        ? Headset
        : monitoring.includes(stage) && stage !== "offered"
          ? Hourglass
          : ArrowLeftRight;
  return (
    <aside
      className={"notes clinicResult scheduleBox swapBox swap-" + stage}
      aria-label={heading}
    >
      <div className="swapEyebrow">
        <span>
          <LockKeyhole size={14} />
          {t("Private swap", "निजी अदला-बदली")}
        </span>
        {until && <Expiry until={until} />}
      </div>
      <div className="scheduleLabel">
        <Mark size={22} />
        <h3>{heading}</h3>
      </div>
      {a.items?.map((v, n) => (
        <button
          className="visitChoice"
          key={v.id}
          disabled={disabled}
          onClick={() => ask("option " + (n + 1))}
        >
          <span>{n + 1}</span>
          <div>
            <strong>{title(v)}</strong>
            <small>
              {date(v.starts, { day: "numeric", month: "short" })} ·{" "}
              {time(v.starts)} · {clinician(v)}
            </small>
          </div>
          <ChevronRight size={16} />
        </button>
      ))}
      {old && (
        <section className="swapTicket">
          <header>
            <b>{title(old)}</b>
            <span>
              {old.duration} {t("min", "मिनट")}
            </span>
          </header>
          <div className="swapDate">
            <CalendarDays size={16} />
            {date(old.starts, {
              weekday: "short",
              day: "numeric",
              month: "short",
              year: "numeric",
            })}{" "}
            · IST
          </div>
          <div className={"swapTimes " + (proposed ? "paired" : "")}>
            <div>
              <small>
                {stage === "verified"
                  ? t("Previous", "पहले")
                  : t("Current", "मौजूदा")}
              </small>
              <strong>{time(old.starts)}</strong>
            </div>
            {proposed && (
              <>
                <ArrowRight size={19} />
                <div>
                  <small>
                    {stage === "verified"
                      ? t("Confirmed", "तय समय")
                      : t("Proposed", "प्रस्तावित")}
                  </small>
                  <strong>{time(proposed)}</strong>
                </div>
              </>
            )}
          </div>
          <div className="swapMeta">
            <Stethoscope size={16} />
            {clinician(old)}
          </div>
          <div className="swapMeta">
            <MapPin size={16} />
            {location(old)}
          </div>
          {a.low && a.high && !proposed && (
            <div className="rangeSummary">
              <span>{t("Preferred start", "पसंदीदा समय")}</span>
              <b>
                {clock(a.low)} – {clock(a.high)}
              </b>
            </div>
          )}
          {a.travel && (
            <div className="rangeSummary">
              <span>
                {t("Bus", "बस")} · {clock(a.travel.bus)}
              </span>
              {a.margin != null && (
                <b>
                  {a.margin} {t("min to spare", "मिनट अतिरिक्त")}
                </b>
              )}
            </div>
          )}
        </section>
      )}
      {stage === "window" && (
        <>
          <p className="chooseTime">
            {t("Preferred start time", "पसंदीदा समय")}
          </p>
          <div className="windowPicks">
            <button disabled={disabled} onClick={() => ask("morning")}>
              <Sunrise size={20} />
              <b>{t("Morning", "सुबह")}</b>
              <small>9:00 – 11:59 AM</small>
            </button>
            <button disabled={disabled} onClick={() => ask("lunchtime")}>
              <Sun size={20} />
              <b>{t("Lunchtime", "दोपहर")}</b>
              <small>12:00 – 12:59 PM</small>
            </button>
          </div>
          <form
            className="swapRange"
            onSubmit={(e) => {
              e.preventDefault();
              if (lo && hi && lo <= hi) ask("window " + lo + " " + hi);
            }}
          >
            <label>
              {t("From", "शुरू")}
              <input
                type="time"
                min="07:00"
                max="19:00"
                value={lo}
                onChange={(e) => setLo(e.target.value)}
                disabled={disabled}
                required
              />
            </label>
            <label>
              {t("Until", "तक")}
              <input
                type="time"
                min="07:00"
                max="19:00"
                value={hi}
                onChange={(e) => setHi(e.target.value)}
                disabled={disabled}
                required
              />
            </label>
            <button
              disabled={disabled || !lo || !hi || lo > hi}
              aria-label={t("Use time range", "समय सीमा चुनें")}
            >
              <ArrowRight size={19} />
            </button>
          </form>
          {lo > hi && (
            <p role="alert">
              {t(
                "Choose an end time after the start.",
                "अंत का समय शुरू के बाद रखें।",
              )}
            </p>
          )}
        </>
      )}
      {["offered", "accepted", "verified"].includes(stage) && (
        <ol className="swapSteps">
          {[
            t("Match", "मिलान"),
            t("Your approval", "आपकी सहमति"),
            t("Verified", "सत्यापित"),
          ].map((label, n) => (
            <li key={label} className={n < step ? "reached" : ""}>
              <span>{n < step ? <Check size={13} /> : n + 1}</span>
              {label}
            </li>
          ))}
        </ol>
      )}
      {stage === "preferences" && (
        <>
          {primary(t("Start matching", "खोज शुरू करें"), "start matching")}
          {edit}
        </>
      )}
      {stage === "vacancy" && (
        <>
          {primary(t("Review opening", "खाली समय देखें"), "review opening")}
          {edit}
        </>
      )}
      {stage === "offered" && (
        <div className="ticketActions">
          {primary(t("Approve this swap", "मेरी सहमति है"), "confirm swap")}
          {other(t("Decline and keep my time", "पहले का समय रखें"), "decline")}
        </div>
      )}
      {["accepted", "waiting"].includes(stage) && (
        <>
          <div className="searchInfo">
            <Hourglass size={17} />
            {stage === "waiting"
              ? t(
                  "You can close this window. Check back on your dashboard.",
                  "आप यह विंडो बंद कर सकते हैं। स्थिति डैशबोर्ड पर देखें।",
                )
              : t(
                  "Your original time stays booked until both approvals are verified.",
                  "दोनों की सहमति की पुष्टि तक पुराना समय सुरक्षित है।",
                )}
          </div>
          {other(
            stage === "waiting"
              ? t("Stop matching", "खोज रोकें")
              : t("Withdraw approval", "सहमति वापस लें"),
            "withdraw",
          )}
          <button className="editSwap" disabled={disabled} onClick={refresh}>
            <RefreshCw size={15} />
            {t("Check status", "स्थिति देखें")}
          </button>
        </>
      )}
      {monitoring.includes(stage) && edit}
      {closed && (
        <button className="approveVisit" onClick={close}>
          <CalendarDays size={17} />
          {t("My appointments", "मेरी मुलाकातें")}
        </button>
      )}
      {!closed && (
        <div className="privacyLine">
          <ShieldCheck size={18} />
          {stage === "preferences" || stage === "window"
            ? t(
                "Your identity stays private. A match needs separate approval.",
                "पहचान निजी रहेगी। समय बदलने के लिए अलग सहमति चाहिए।",
              )
            : t(
                "Your name and visit details stay private.",
                "आपका नाम और मुलाकात की जानकारी निजी रहती है।",
              )}
        </div>
      )}
    </aside>
  );
}
