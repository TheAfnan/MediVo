import { useState } from "react";
import {
  CalendarDays,
  CalendarCheck2,
  CalendarX2,
  CalendarClock,
  ArrowRight,
  ShieldCheck,
  ArrowDown,
  Clock3,
  MapPin,
  Stethoscope,
  BusFront,
  Check,
  ChevronRight,
  Info,
  RefreshCcw,
  NotebookPen,
  Headset,
} from "lucide-react";
import { type Visit, useLocale } from "./shared";
import "./schedule.css";
type Slot = Omit<Visit, "state"> & { state: string; revision: number };
export type ScheduleAnswer = {
  kind: "schedule";
  stage: string;
  slot?: Slot;
  old?: Slot;
  items?: Slot[];
  options?: Slot[];
  notice?: string;
  invalid?: boolean;
  unavailable?: boolean;
  operation?: string;
  action?: string;
  trip?: {
    bus: string;
    earliest: string;
    latest: string;
    leave: string;
    ride: number;
    boarding: number;
    delay: number;
  };
  margin?: number;
};
export type Start = {
  facility?: string;
  intent:
    | "hospitals"
    | "book"
    | "reschedule"
    | "cancel"
    | "trip"
    | "swap"
    | "check"
    | "reminder"
    | "pickup";
  visit?: string;
};
export function useVisitInfo() {
  const { t } = useLocale();
  return {
    title: (v: Pick<Visit, "service">) =>
      ({
        scan: t("Eye scan", "आँखों का स्कैन"),
        review: t("Eye review", "आँखों की फ़ॉलो-अप जाँच"),
        consult: t("Eye consultation", "नेत्र परामर्श"),
        dental: t("Dental check-up", "दाँतों की जाँच"),
      })[v.service],
    clinician: (v: Pick<Visit, "clinician">) =>
      ({
        scan: t("Imaging department", "इमेजिंग विभाग"),
        A: t("Dr. Nisha Patel", "डॉ. निशा पटेल"),
        B: t("Dr. Amit Roy", "डॉ. अमित रॉय"),
        C: t("Dr. Neha Patel", "डॉ. नेहा पटेल"),
        D: t("Dr. Arav Jain", "डॉ. आरव जैन"),
      })[v.clinician],
    location: (v: Pick<Visit, "room" | "service">) =>
      (v.service === "dental"
        ? t("Jaipur Dental Clinic", "जयपुर दंत क्लिनिक")
        : t("Jaipur Eye Clinic", "जयपुर नेत्र क्लिनिक")) +
      t(" · Room ", " · कमरा ") +
      v.room,
  };
}
function iso(offset: number) {
  return new Date(Date.now() + 330 * 60000 + offset * 86400000)
    .toISOString()
    .slice(0, 10);
}
export function Schedule({
  a,
  name,
  deadline,
  disabled,
  ask,
  close,
  refresh,
}: {
  a: ScheduleAnswer;
  name: string;
  deadline?: string;
  disabled: boolean;
  ask: (text: string) => void;
  close: () => void;
  refresh: () => void;
}) {
  const { t, date, time } = useLocale();
  const { title, clinician, location } = useVisitInfo();
  const { slot, old, stage, options, items, trip } = a;
  const [day, setDay] = useState("");
  const display = (v: Slot) =>
    date(v.starts, { day: "numeric", month: "short", weekday: "short" });
  const clock = (s: string) => time("2026-01-01T" + s + ":00+05:30");
  const cancel =
    !!old && !slot && !trip && ["offer", "pending", "saved"].includes(stage);
  const done = stage === "saved";
  const main = slot || old;
  const pick = (i: number) => ask("option " + (i + 1));
  const heading = done
    ? cancel
      ? t("Visit cancelled", "मुलाकात रद्द हुई")
      : old
        ? t("Visit rescheduled", "समय बदल गया")
        : t("Visit booked", "मुलाकात तय हुई")
    : stage === "offer"
      ? cancel
        ? t("Review cancellation", "रद्द करने की पुष्टि")
        : old
          ? t("Review the change", "नया समय जाँचें")
          : t("Review your visit", "मुलाकात की जाँच करें")
      : stage === "pending"
        ? t("Checking status", "स्थिति की जाँच")
        : stage === "blocked"
          ? t("Staff review", "स्टाफ़ समीक्षा")
          : stage === "kept"
            ? t("Keep your visit", "मौजूदा समय ठीक है")
            : stage === "declined"
              ? t("No changes", "कोई बदलाव नहीं")
              : stage === "service"
                ? t("Select a service", "सेवा चुनें")
                : stage === "choose"
                  ? t("Choose your visit", "मुलाकात चुनें")
                  : stage === "times"
                    ? t("Available times", "खाली समय")
                    : stage === "date" || stage === "empty"
                      ? t("Choose a day", "दिन चुनें")
                      : t("Appointments", "अपॉइंटमेंट");
  const Mark = done
    ? ShieldCheck
    : cancel
      ? CalendarX2
      : stage === "blocked"
        ? Headset
        : stage === "pending"
          ? RefreshCcw
          : CalendarClock;
  const currentArrival =
    trip &&
    old &&
    new Date(
      Date.parse(old.starts) + (old.duration + trip.delay + trip.ride) * 60000,
    );
  const itinerary = trip && (
    <div className="itinerary">
      <strong>
        <BusFront size={18} />
        {t("Bus at ", "बस ")}
        {clock(trip.bus)}
      </strong>
      <div>
        <span>
          {t("Ride", "यात्रा")} {trip.ride} {t("min", "मिनट")}
        </span>{" "}
        ·{" "}
        <span>
          {t("Boarding", "चढ़ने का समय")} {trip.boarding} {t("min", "मिनट")}
        </span>
      </div>
      <div>
        {t("Review window", "जाँच का समय")}{" "}
        <b>
          {clock(trip.earliest)} – {clock(trip.latest)}
        </b>
      </div>
      <div>
        {t("Leave Gate 2 by", "गेट 2 से निकलें")} <b>{clock(trip.leave)}</b>
      </div>
      {currentArrival && !done && stage !== "kept" && (
        <div className="lateTrip">
          {t("Current visit → bus stop", "मौजूदा समय → बस स्टॉप")}{" "}
          <b>{time(currentArrival.toISOString())}</b>
        </div>
      )}
      {trip.delay > 0 && (
        <div>
          {t("Clinic delay", "क्लिनिक में देरी")}{" "}
          <b>
            +{trip.delay} {t("min", "मिनट")}
          </b>
        </div>
      )}
      {a.margin != null && (
        <div className="slack">
          {t("Estimated time to spare", "अनुमानित अतिरिक्त समय")}{" "}
          <b>
            {a.margin} {t("min", "मिनट")}
          </b>
        </div>
      )}
    </div>
  );
  const days = (
    <div className="dayChooser">
      <div className="dateShortcuts">
        {[0, 1, 2].map((i) => (
          <button disabled={disabled} key={i} onClick={() => ask(iso(i))}>
            <strong>
              {i === 0
                ? t("Today", "आज")
                : i === 1
                  ? t("Tomorrow", "कल")
                  : date(iso(i), { weekday: "short" })}
            </strong>
            {date(iso(i), { day: "numeric", month: "short" })}
          </button>
        ))}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (day) ask(day);
        }}
      >
        <label>
          {t("Another date", "दूसरी तारीख़")}
          <input
            type="date"
            min={iso(0)}
            max={iso(30)}
            required
            value={day}
            disabled={disabled}
            onChange={(e) => setDay(e.target.value)}
          />
        </label>
        <button
          className="findDate"
          disabled={disabled || !day}
          aria-label={t("Find openings", "खाली समय देखें")}
        >
          <ArrowRight size={20} />
        </button>
      </form>
    </div>
  );
  const optionsList = options && options.length > 0 && (
    <div className="openings">
      <div className="shiftTitle">
        <span>{t("Available times", "खाली समय")}</span>
        <small>
          {deadline && (
            <>
              {t("Before ", "इससे पहले ")}
              <span>{clock(deadline)}</span> ·{" "}
            </>
          )}
          IST
        </small>
      </div>
      <div className="timeChoices">
        {options.map((v, i) => (
          <button
            key={v.id}
            aria-pressed={v.id === slot?.id}
            aria-description={clinician(v)}
            disabled={disabled}
            onClick={() => pick(i)}
          >
            <span>{i + 1}</span>
            {time(v.starts)}
          </button>
        ))}
      </div>
    </div>
  );
  return (
    <aside
      className={
        "notes clinicResult scheduleBox " +
        stage +
        (cancel ? " cancelling" : "")
      }
      aria-label={heading}
    >
      <div className="scheduleLabel">
        <Mark size={20} />
        <h3>{heading}</h3>
      </div>
      {a.notice && (
        <div className="changeNotice">
          <Info size={18} />
          {a.notice === "expired"
            ? t(
                "Offer expired. Please review again.",
                "प्रस्ताव की अवधि समाप्त। पुनः जाँचें।",
              )
            : t(
                "Availability changed. No changes saved.",
                "समय बदल गया। कुछ भी सहेजा नहीं गया।",
              )}
        </div>
      )}
      {stage === "choose" &&
        items?.map((v, i) => (
          <button
            className="visitChoice"
            disabled={disabled}
            key={v.id}
            onClick={() => pick(i)}
          >
            <span>{i + 1}</span>
            <div>
              <strong>{title(v)}</strong>
              <small>
                {display(v)} · {time(v.starts)}
              </small>
              <small>{clinician(v)}</small>
            </div>
            <ChevronRight size={16} />
          </button>
        ))}
      {stage === "service" &&
        (["scan", "review", "consult", "dental"] as const).map((service, i) => (
          <button
            className="visitChoice"
            disabled={disabled}
            key={service}
            onClick={() => ask(service)}
          >
            <span>{i + 1}</span>
            <div>
              <strong>{title({ service })}</strong>
              <small>
                {service === "dental"
                  ? t("Bani Park", "बनी पार्क")
                  : t("Malviya Nagar", "मालवीय नगर")}
              </small>
            </div>
            <ChevronRight size={18} />
          </button>
        ))}
      {stage === "doctor" &&
        ["Nisha", "Neha"].map((who) => (
          <button
            disabled={disabled}
            className="visitChoice"
            key={who}
            onClick={() => ask(who)}
          >
            Dr. {who} Patel
            <ChevronRight size={18} />
          </button>
        ))}
      {main &&
        ["offer", "saved", "pending", "kept", "blocked", "declined"].includes(
          stage,
        ) && (
          <div className="visitTicket">
            <header>
              <strong>{title(main)}</strong>
              <span>
                <Clock3 size={14} />
                {main.duration} {t("min", "मिनट")}
              </span>
            </header>
            {old && slot && (
              <div className="priorVisit">
                <span>
                  {t("From", "पहले")} · {display(old)} · {time(old.starts)}
                </span>
                <small>{clinician(old)}</small>
                <ArrowDown size={16} />
              </div>
            )}
            <div className="ticketWhen">
              <div className="paperDate">
                <b>{date(main.starts, { month: "short" })}</b>
                <strong>{date(main.starts, { day: "numeric" })}</strong>
              </div>
              <div>
                <strong>{time(main.starts)}</strong>
                <small>
                  {date(main.starts, { weekday: "long" })} ·{" "}
                  {date(main.starts, { year: "numeric" })} · IST
                </small>
              </div>
            </div>
            <div className="ticketLine">
              <Stethoscope size={16} />
              {clinician(main)}
            </div>
            <div className="ticketLine">
              <MapPin size={16} />
              {location(main)}
            </div>
            <footer>
              <span>{name}</span>
              {done ? (
                <span className="verified">
                  <Check size={15} />
                  {t("Verified", "सत्यापित")}
                </span>
              ) : (
                <span>{t("Demo clinic", "डेमो क्लिनिक")}</span>
              )}
            </footer>
          </div>
        )}
      {itinerary}
      {stage === "offer" && (
        <>
          <div className="ticketActions">
            <button
              className="approveVisit"
              disabled={disabled}
              onClick={() => ask("confirm")}
            >
              {cancel ? <CalendarX2 size={18} /> : <CalendarCheck2 size={18} />}
              {cancel
                ? t("Confirm cancellation", "रद्द करने की पुष्टि करें")
                : old
                  ? t("Confirm change", "बदलाव की पुष्टि करें")
                  : t("Confirm booking", "बुकिंग की पुष्टि करें")}
            </button>
            <button
              className="declineVisit"
              disabled={disabled}
              onClick={() => ask("no")}
            >
              {old
                ? t("Keep original", "पहले का समय रखें")
                : t("Decline", "अभी नहीं")}
            </button>
          </div>
          {!cancel && (
            <>
              {optionsList}
              {!trip && (
                <button
                  className="differentTime"
                  disabled={disabled}
                  onClick={() => ask("more times")}
                >
                  <CalendarDays size={16} />
                  {t("Other dates and times", "दूसरी तारीख़ या समय")}
                </button>
              )}
            </>
          )}
        </>
      )}
      {stage === "times" && (
        <>
          {optionsList}
          {!trip && days}
        </>
      )}
      {["date", "empty"].includes(stage) && days}
      {stage === "pending" && (
        <button className="approveVisit" disabled={disabled} onClick={refresh}>
          <RefreshCcw size={18} />
          {t("Check saved status", "स्थिति दोबारा जाँचें")}
        </button>
      )}
      {["saved", "obsolete", "absent", "declined", "changed", "kept"].includes(
        stage,
      ) && (
        <button className="approveVisit" disabled={disabled} onClick={close}>
          <NotebookPen size={18} />
          {t("My appointments", "मेरी अपॉइंटमेंट")}
        </button>
      )}
      {stage === "blocked" && trip && old && (
        <button
          className="approveVisit busSwap"
          disabled={disabled}
          onClick={() => ask("private swap")}
        >
          {t("Try a private swap", "निजी अदला-बदली आज़माएँ")}
        </button>
      )}
      {stage === "blocked" && (
        <p className="humanNote">
          {t(
            "Demo staff can review this request. Your current appointments are unchanged.",
            "डेमो स्टाफ़ इस अनुरोध को देख सकते हैं। पुराना समय सुरक्षित है।",
          )}
        </p>
      )}
    </aside>
  );
}
