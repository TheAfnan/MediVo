import {
  Check,
  Clock3,
  Headset,
  MapPin,
  CalendarDays,
  Stethoscope,
  ShieldCheck,
  AudioLines,
  NotebookPen,
  BusFront,
  PhoneCall,
  PhoneOff,
} from "lucide-react";
import { useLocale, type Visit } from "./shared";
import { useVisitInfo } from "./Schedule";
import "./recovery.css";

export type AnswerTime = {
  kind: "time";
  stage: string;
  items?: Visit[];
  visit?: Visit;
};
export type Repeat = {
  id: string;
  status:
    | "ask"
    | "period"
    | "correct"
    | "clarify"
    | "review"
    | "resolved"
    | "matched";
  errors: number;
  attempts: number;
};
export type TripInfo = {
  bus: string;
  ride: number;
  boarding?: number;
  margin?: number;
  leave?: string;
};
export type CheckInfo = { status: Repeat["status"]; trip?: TripInfo };
export function useCheckLabel() {
  const { t } = useLocale();
  return (status: Repeat["status"]) =>
    status === "matched"
      ? t("Time confirmed", "समय सही है")
      : status === "resolved"
        ? t("Staff reviewed", "स्टाफ़ ने जाँच की")
        : status === "review"
          ? t("Staff review requested", "स्टाफ़ को बताया गया")
          : t("Repeat the time", "समय दोहराएँ");
}

function Clock({ starts }: { starts: string }) {
  const h = Number(starts.slice(11, 13)),
    m = Number(starts.slice(14, 16));
  return (
    <svg
      viewBox="0 0 82 82"
      width="82"
      height="82"
      fill="none"
      aria-hidden="true"
    >
      <circle
        cx="41"
        cy="41"
        r="39"
        fill="#fff"
        stroke="#a0cfc9"
        strokeWidth="2"
      />
      {Array.from({ length: 12 }, (_, i) => (
        <path
          d="M41 7v4"
          stroke={i % 3 ? "#98b9b6" : "#185751"}
          strokeWidth="2"
          strokeLinecap="round"
          transform={"rotate(" + i * 30 + " 41 41)"}
          key={i}
        />
      ))}
      <path
        d="M41 41V23"
        stroke="#113762"
        strokeWidth="4.5"
        strokeLinecap="round"
        transform={"rotate(" + (30 * h + m / 2) + " 41 41)"}
      />
      <path
        d="M41 41V16"
        stroke="#008477"
        strokeWidth="3"
        strokeLinecap="round"
        transform={"rotate(" + 6 * m + " 41 41)"}
      />
      <circle cx="41" cy="41" r="4" fill="#113762" />
      <circle cx="41" cy="41" r="1.6" fill="#fff" />
    </svg>
  );
}
export function TimeCheck({
  choose,
  items,
  check,
  visit,
  stage,
  trip,
  close,
}: {
  choose: (n: number) => void;
  items?: Visit[];
  check?: Repeat;
  visit?: Visit;
  stage: string;
  trip?: TripInfo;
  close: () => void;
}) {
  const { t, date, time } = useLocale(),
    { title, clinician, location } = useVisitInfo();
  const label = useCheckLabel();
  if (items)
    return (
      <aside className="notes clinicResult scheduleBox timePanel">
        <div className="timeStatus">
          <Clock3 size={17} />
          {t("Check appointment time", "मुलाकात का समय जाँचें")}
        </div>
        <h3>{t("Which visit?", "कौन सी मुलाकात?")}</h3>
        {items.map((v, n) => (
          <button className="pickTime" key={v.id} onClick={() => choose(n + 1)}>
            <span>{n + 1}</span>
            <div>
              <strong>{title(v)}</strong>
              <small>
                {date(v.starts, { day: "numeric", month: "short" })} ·{" "}
                {time(v.starts)}
              </small>
            </div>
          </button>
        ))}
      </aside>
    );
  const kind = check?.status;
  const done = kind === "matched" || kind === "resolved",
    review = kind === "review",
    warn = kind === "correct" || kind === "clarify" || kind === "period";
  return (
    <aside
      className={
        "notes clinicResult scheduleBox timePanel " +
        stage +
        (stage === "verified" ? " swapBox swap-verified" : "")
      }
      aria-label={t("Appointment time", "मुलाकात का समय")}
    >
      {visit && check ? (
        <>
          <div className="timeStatus">
            <ShieldCheck size={17} />
            {stage === "verified"
              ? t("Swap confirmed", "अदला-बदली पूरी हुई")
              : t("Confirmed by clinic", "क्लिनिक ने पुष्टि की")}
          </div>
          <h3>{title(visit)}</h3>
          <div className="timeTicket">
            <div className="timeStamp">
              <Clock starts={visit.starts} />
              <div>
                <span>{t("Appointment time", "मुलाकात का समय")} · IST</span>
                <strong>{time(visit.starts)}</strong>
              </div>
            </div>
            <div className="timeDetails">
              <div>
                <CalendarDays />
                {date(visit.starts, {
                  weekday: "short",
                  month: "short",
                  day: "numeric",
                  year: "numeric",
                })}
              </div>
              <div>
                <Stethoscope />
                {clinician(visit)}
              </div>
              <div>
                <MapPin />
                {location(visit)}
              </div>
              {trip && (
                <div>
                  <BusFront />
                  {t("Bus", "बस")}{" "}
                  {time("2026-01-01T" + trip.bus + ":00+05:30")} · {trip.margin}{" "}
                  {t("min to spare", "मिनट अतिरिक्त")}
                </div>
              )}
            </div>
          </div>
          <div
            className={
              "repeatNote " + (done ? "isDone" : warn || review ? "isWarn" : "")
            }
            data-state={kind}
          >
            {done ? (
              <Check />
            ) : review ? (
              <Headset />
            ) : warn ? (
              <Clock3 />
            ) : (
              <AudioLines />
            )}
            <div>
              <strong>
                {kind === "period"
                  ? t("AM or PM?", "सुबह या दोपहर?")
                  : kind === "correct"
                    ? t("Let’s try once more", "एक बार फिर दोहराएँ")
                    : kind === "clarify"
                      ? t("One time, please", "एक समय बताएँ")
                      : label(check.status)}
              </strong>
              <p>
                {done
                  ? t(
                      "You can find this visit in your history.",
                      "यह मुलाकात इतिहास में देख सकते हैं।",
                    )
                  : review
                    ? t(
                        "Your booking stays in place. Staff will check the time.",
                        "आपकी बुकिंग सुरक्षित है। स्टाफ़ समय जाँचेगा।",
                      )
                    : kind === "period"
                      ? t("Say or type AM or PM.", "सुबह या दोपहर बोलें या लिखें।")
                      : t(
                          "Say or type your start time with AM or PM. This won’t change your visit.",
                          "सुबह या दोपहर के साथ समय बोलें या लिखें। बुकिंग नहीं बदलेगी।",
                        )}
              </p>
            </div>
          </div>
        </>
      ) : (
        <p>
          {t(
            "Check your latest appointment before continuing.",
            "आगे बढ़ने से पहले नई मुलाकात जाँचें।",
          )}
        </p>
      )}
      <button
        className={"approveVisit " + (!done && !review ? "deferCheck" : "")}
        onClick={close}
      >
        <NotebookPen size={17} />
        {t("My appointments", "मेरी मुलाकातें")}
      </button>
    </aside>
  );
}
export function CallLocked({
  online,
  retry,
}: {
  online: boolean;
  retry: () => void;
}) {
  const { t } = useLocale();
  return (
    <main className="returnPage">
      <section className="returnSheet">
        <div className="returnBrand">
          <img src="/medivo.webp" alt="" width="40" />
          Medivo
        </div>
        <div className="returnArt">
          <div>
            <PhoneOff size={30} />
          </div>
        </div>
        <h1>{t("Call interrupted", "कॉल कट गई")}</h1>
        <p>
          {t(
            "Your information is hidden. Sign in again to check where you left off.",
            "आपकी जानकारी सुरक्षित है। वहीं से शुरू करने के लिए फिर साइन इन करें।",
          )}
        </p>
        <button className="primary" onClick={retry}>
          <PhoneCall size={17} />
          {online
            ? t("Sign in to resume", "फिर साइन इन करें")
            : t("Try reconnecting", "फिर से कनेक्ट करें")}
        </button>
        {!online && (
          <small role="status">
            {t(
              "Waiting for an internet connection",
              "इंटरनेट कनेक्शन की प्रतीक्षा है",
            )}
          </small>
        )}
      </section>
    </main>
  );
}
