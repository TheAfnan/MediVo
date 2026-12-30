import { CareHome, CareNav, type Section } from "./CareHome";
import { CareProvider } from "./CareKit";
import { HospitalLaunch } from "./Hospitals";
import { hosted } from "./dictation";
import { FollowCenter } from "./Follow";
import { BellRing, Ticket } from "lucide-react";
import { portalStorage } from "./preview";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  CalendarCheck2,
  Check,
  ChevronDown,
  ChevronRight,
  CircleCheckBig,
  Clock3,
  History,
  LogOut,
  MapPin,
  Stethoscope,
} from "lucide-react";
import {
  api,
  Avatar,
  Brand,
  Busy,
  LanguageMenu,
  Privacy,
  Modal,
  useLocale,
  type Visit,
  type Account,
} from "./shared";

import { useCheckLabel } from "./TimeCheck";
import { SwapEntry } from "./Swap";
import { Assistant } from "./Assistant";
import { useVisitInfo, type Start } from "./Schedule";
import {
  AudioLines,
  CalendarPlus,
  CalendarClock,
  CalendarX2,
  BusFront,
  ArrowLeftRight,
} from "lucide-react";
export function Dashboard({
  pause,
  recovered,
  account,
  logout,
  refresh,
  expire,
}: {
  pause: () => void;
  recovered: boolean;
  account: Account;
  logout: () => void;
  refresh: () => Promise<void>;
  expire: () => void;
}) {
  const [tab, setTab] = useState<Section>(hosted ? "find" : "demo");
  function go(page: Section) {
    setTab(page);
    window.scrollTo(0, 0);
  }
  const checkLabel = useCheckLabel();
  const { patient, visits, history } = account;
  const { lang, t, time, day, date } = useLocale();
  const [follow, setFollow] = useState(false);
  const [menu, setMenu] = useState(false);
  const [past, setPast] = useState(false);
  const [detail, setDetail] = useState<Visit | null>(null);
  const [wanted, setWanted] = useState("");
  const [pending, setPending] = useState(false);
  const [showHistory, setHistory] = useState(false);
  const profile = useRef<HTMLDivElement>(null);
  const req = useRef(0);
  useEffect(() => {
    function outside(e: Event) {
      if (!profile.current?.contains(e.target as Node)) setMenu(false);
    }
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMenu(false);
        profile.current?.querySelector("button")?.focus();
      }
    };
    if (menu) {
      document.addEventListener("click", outside);
      document.addEventListener("keydown", esc);
      document.addEventListener("focusin", outside);
    }
    return () => {
      document.removeEventListener("click", outside);
      document.removeEventListener("keydown", esc);
      document.removeEventListener("focusin", outside);
    };
  }, [menu]);
  const open = async (id: string) => {
    const attempt = ++req.current;
    setWanted(id);
    setDetail(null);
    setPending(true);
    try {
      const v = await api<Visit>("visits/" + id);
      if (attempt === req.current) setDetail(v);
    } catch (e) {
      if ((e as Error).message === "signed_out") expire();
    } finally {
      if (attempt === req.current) setPending(false);
    }
  };
  const { title, clinician, location } = useVisitInfo();
  const [assistant, setAssistant] = useState<Start | "talk" | "resume" | null>(
    recovered ? "resume" : null,
  );
  function begin(start: Start) {
    req.current++;
    setWanted("");
    setHistory(false);
    setFollow(false);
    setAssistant(start);
  }
  const stateName = (value: string) =>
    value === "confirmed"
      ? t("Confirmed", "पुष्टि हुई")
      : value === "cancelled"
        ? t("Cancelled", "रद्द हुई")
        : value === "rescheduled"
          ? t("Rescheduled", "समय बदला")
          : t("Completed", "पूरी हुई");
  const status = (v: Visit) => (
    <span className={"state " + v.state}>
      <span />
      {stateName(v.state)}
    </span>
  );
  const upcoming = visits.filter((v) => v.state === "confirmed");
  const shown = past
    ? visits.filter((v) => v.state !== "confirmed").reverse()
    : upcoming;
  const events = (full: boolean) => (
    <ol className="events">
      {history.slice(0, full ? undefined : 3).map((e) => {
        const v = visits.find((v) => v.id === e.visit);
        if (!v) return null;
        return (
          <li key={e.happened + e.visit}>
            <button
              onClick={() => {
                setHistory(false);
                open(v.id);
              }}
            >
              <span className={"eventIcon " + e.event}>
                {e.event === "swapped" ? (
                  <ArrowLeftRight size={18} />
                ) : e.event === "cancelled" ? (
                  <CalendarX2 size={18} />
                ) : e.event === "rescheduled" ? (
                  <CalendarClock size={18} />
                ) : e.event === "confirmed" ? (
                  <CalendarCheck2 size={18} />
                ) : (
                  <CircleCheckBig size={18} />
                )}
              </span>
              <span>
                {title(v) +
                  " " +
                  (e.event === "swapped"
                    ? t("swapped", "की अदला-बदली हुई")
                    : e.event === "cancelled"
                      ? t("cancelled", "रद्द हुई")
                      : e.event === "rescheduled"
                        ? t("rescheduled", "का समय बदला")
                        : e.event === "confirmed"
                          ? t("confirmed", "की पुष्टि हुई")
                          : t("completed", "पूरी हुई"))}
                <small>
                  {date(e.happened, { day: "numeric", month: "short" })} ·{" "}
                  {time(e.happened)}
                </small>
                {account.checks?.[v.id] && (
                  <small className="historyTime">
                    {time(v.starts)} · {checkLabel(account.checks[v.id].status)}
                    {account.checks[v.id].trip &&
                      " · " +
                        t("Bus ", "बस ") +
                        time(
                          "2026-01-01T" +
                            account.checks[v.id].trip?.bus +
                            ":00+05:30",
                        )}
                  </small>
                )}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
  return (
    <CareProvider key={patient.code} profile={patient.code}>
      <div className="portal carePortal">
        <header className="portalHeader">
          <div className="wrap spread">
            <div className="releaseBrand">
              <Brand />
            </div>
            <CareNav tab={tab} go={go} />
            <div className="navRight">
              <LanguageMenu />
              <div className="user" ref={profile}>
                <button
                  className="userToggle"
                  onClick={() => setMenu(!menu)}
                  aria-label={
                    patient[lang] + " · " + t("Account menu", "खाता मेन्यू")
                  }
                  aria-expanded={menu}
                >
                  <Avatar code={patient.code} />
                  <span>{patient[lang]}</span>
                  <ChevronDown size={16} />
                </button>
                {menu && (
                  <div className="menu">
                    <strong>{patient[lang]}</strong>
                    <small>{t("Demo profile", "डेमो प्रोफ़ाइल")}</small>
                    <small>
                      {t("Patient ID", "मरीज़ आईडी")} · {patient.code}
                    </small>
                    <button onClick={logout}>
                      <LogOut size={17} />
                      {hosted
                        ? t("Switch patient / Sign out", "मरीज़ बदलें / साइन आउट")
                        : t("Sign out", "साइन आउट")}
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>
        <main className="wrap">
          {tab !== "demo" ? (
            <CareHome
              tab={tab}
              go={go}
              show={(id) => begin({ intent: "hospitals", facility: id })}
              talk={() => setAssistant("talk")}
            />
          ) : (
            <>
              <section className="banner">
                <div className="bannerText">
                  <h1>
                    {t("Namaste, ", "नमस्ते, ")}
                    {patient[lang].split(" ")[0]}
                  </h1>
                  <p>
                    {upcoming.length === 0
                      ? t(
                          "You have no upcoming appointments.",
                          "आपकी कोई आगामी अपॉइंटमेंट नहीं है।",
                        )
                      : upcoming.length === 1
                        ? t(
                            "You have 1 upcoming appointment.",
                            "आपकी 1 आगामी अपॉइंटमेंट है।",
                          )
                        : t(
                            "You have " +
                              upcoming.length +
                              " upcoming appointments.",
                            "आपकी " + upcoming.length + " आगामी अपॉइंटमेंट हैं।",
                          )}
                  </p>
                  <div className="bookLaunch">
                    <button
                      className="voiceLaunch"
                      onClick={() => setAssistant("talk")}
                    >
                      <AudioLines size={21} />
                      {t("Talk to Medivo", "मेडिवो से बात करें")}
                    </button>
                    <button
                      className="newAppt"
                      onClick={() => begin({ intent: "book" })}
                    >
                      <CalendarPlus size={19} />
                      {t("Book a demo visit", "डेमो मुलाकात बुक करें")}
                    </button>
                  </div>
                </div>
              </section>
              <HospitalLaunch open={() => begin({ intent: "hospitals" })} />
              <div className="columns">
                <section className="appointments">
                  <div className="apptHead">
                    <h2>{t("Demo appointments", "डेमो अपॉइंटमेंट")}</h2>
                    <div className="switch">
                      <button
                        aria-pressed={!past}
                        onClick={() => setPast(false)}
                      >
                        {t("Upcoming", "आगामी")}
                      </button>
                      <button aria-pressed={past} onClick={() => setPast(true)}>
                        {t("Past", "पिछली")}
                      </button>
                    </div>
                  </div>
                  {shown.length === 0 && (
                    <div role="status" className="noVisits">
                      <CalendarDays size={34} />
                      <p>
                        {past
                          ? t(
                              "No previous appointments.",
                              "कोई पिछली अपॉइंटमेंट नहीं है।",
                            )
                          : t(
                              "No upcoming appointments.",
                              "कोई आगामी अपॉइंटमेंट नहीं है।",
                            )}
                      </p>
                    </div>
                  )}
                  {shown.map((v, i) => (
                    <div key={v.id}>
                      {(i === 0 ||
                        day(v.starts) !== day(shown[i - 1].starts)) && (
                        <h3 className="dateLine">
                          <CalendarDays size={18} />
                          {day(v.starts)}
                        </h3>
                      )}
                      <button className="visit" onClick={() => open(v.id)}>
                        <span className="timing">
                          <strong>{time(v.starts)}</strong>
                          <small>
                            <Clock3 size={14} />
                            {v.duration} {t("min", "मिनट")}
                          </small>
                        </span>
                        <span className="visitTitle">
                          <strong>{title(v)}</strong>
                          <span>{clinician(v)}</span>
                          <span>
                            <MapPin size={15} />
                            {location(v)}
                          </span>
                        </span>
                        {status(v)}
                        <ChevronRight className="chev" size={21} />
                      </button>
                      {account.checks?.[v.id]?.trip && (
                        <Arrival visit={v} trip={account.checks[v.id].trip!} />
                      )}
                    </div>
                  ))}
                </section>
                <div className="portalSide">
                  {upcoming.some((v) => v.clinician !== "scan") && (
                    <SwapEntry
                      open={() => begin({ intent: "swap" })}
                      watch={!assistant}
                      refresh={refresh}
                    />
                  )}
                  <button
                    className="followLaunch"
                    onClick={() => setFollow(true)}
                  >
                    <span>
                      <BellRing size={20} />
                    </span>
                    <span>
                      <strong>{t("Reminders & passes", "संदेश और पास")}</strong>
                      <small>
                        {t("SMS test inbox and pickup", "टेस्ट इनबॉक्स और पिकअप")}
                      </small>
                    </span>
                    <ChevronRight size={18} />
                  </button>
                  <aside className="activity">
                    <h2>
                      <History size={21} />
                      {t("Recent activity", "हाल की गतिविधि")}
                    </h2>
                    {history.length ? (
                      events(false)
                    ) : (
                      <p>{t("No entries yet.", "अभी कोई गतिविधि नहीं है।")}</p>
                    )}
                    <button
                      className="textLink"
                      onClick={() => setHistory(true)}
                    >
                      {t("View full history", "पूरा इतिहास देखें")}
                      <ArrowRight size={17} />
                    </button>
                  </aside>
                </div>
              </div>
            </>
          )}
        </main>
        <footer className="wrap spread">
          <Privacy />
          <span>
            {t("All times in IST", "सभी समय IST में")} ·{" "}
            {tab === "demo"
              ? t(
                  "Simulated clinic, travel & SMS",
                  "क्लिनिक, यात्रा और एसएमएस डेमो",
                )
              : t(
                  "Bookings confirmed by hospitals only",
                  "बुकिंग की पुष्टि अस्पताल करता है",
                )}
          </span>
        </footer>
        {follow && (
          <FollowCenter
            begin={begin}
            close={() => setFollow(false)}
            expire={expire}
          />
        )}
        {assistant && (
          <Assistant
            name={patient[lang]}
            pause={pause}
            recovered={assistant === "resume"}
            start={typeof assistant === "string" ? undefined : assistant}
            expire={expire}
            refresh={refresh}
            close={() => {
              portalStorage.removeItem("mv-call");
              setAssistant(null);
              void refresh();
            }}
          />
        )}
        {showHistory && (
          <Modal
            title={t("Visit history", "मुलाकातों का इतिहास")}
            close={() => setHistory(false)}
          >
            {events(true)}
            {history.length === 0 && (
              <p>{t("No entries yet.", "अभी कोई गतिविधि नहीं है।")}</p>
            )}
          </Modal>
        )}
        {wanted && (
          <Modal
            title={t("Appointment details", "अपॉइंटमेंट का विवरण")}
            close={() => {
              req.current++;
              setWanted("");
            }}
          >
            {pending ? (
              <Busy />
            ) : detail ? (
              <>
                <div className="detailHead">
                  <h3>{title(detail)}</h3>
                  {status(detail)}
                </div>
                <dl>
                  {[
                    [<CalendarDays />, t("Date", "तारीख़"), day(detail.starts)],
                    [
                      <Clock3 />,
                      t("Time", "समय"),
                      time(detail.starts) +
                        " – " +
                        time(
                          new Date(
                            Date.parse(detail.starts) + detail.duration * 60000,
                          ).toISOString(),
                        ) +
                        " IST",
                    ],
                    [
                      <Stethoscope />,
                      t("Care team", "चिकित्सा टीम"),
                      clinician(detail),
                    ],
                    [<MapPin />, t("Location", "स्थान"), location(detail)],
                    [<Check />, t("Patient", "मरीज़"), patient[lang]],
                  ].map(([icon, label, text], i) => (
                    <div className="detailRow" key={i}>
                      <dt>
                        {icon}
                        {label}
                      </dt>
                      <dd>{text}</dd>
                    </div>
                  ))}
                </dl>
                {detail.state === "confirmed" && (
                  <div className="manageVisit">
                    <button
                      onClick={() =>
                        begin({ intent: "reschedule", visit: detail.id })
                      }
                    >
                      <CalendarClock size={17} />
                      {t("Reschedule", "समय बदलें")}
                    </button>
                    <button
                      onClick={() =>
                        begin({ intent: "cancel", visit: detail.id })
                      }
                    >
                      <CalendarX2 size={17} />
                      {t("Cancel visit", "मुलाकात रद्द करें")}
                    </button>
                    <div className="detailFollow">
                      <button
                        onClick={() =>
                          begin({ intent: "reminder", visit: detail.id })
                        }
                      >
                        <BellRing size={16} />
                        {t("Reminder", "संदेश")}
                      </button>
                      <button
                        onClick={() =>
                          begin({ intent: "pickup", visit: detail.id })
                        }
                      >
                        <Ticket size={17} />
                        {t("Pickup pass", "पिकअप पास")}
                      </button>
                    </div>
                    <button
                      className="checkLink"
                      onClick={() =>
                        begin({ intent: "check", visit: detail.id })
                      }
                    >
                      <Clock3 size={17} />
                      {account.checks?.[detail.id]
                        ? checkLabel(account.checks[detail.id].status)
                        : t("Check appointment time", "मुलाकात का समय जाँचें")}
                    </button>
                    {detail.clinician !== "scan" && (
                      <button
                        className="swapLink"
                        onClick={() =>
                          begin({ intent: "swap", visit: detail.id })
                        }
                      >
                        <ArrowLeftRight size={17} />
                        {t("Private swap", "निजी अदला-बदली")}
                      </button>
                    )}
                    {detail.service === "review" && (
                      <button
                        className="busLink"
                        onClick={() => begin({ intent: "trip" })}
                      >
                        <BusFront size={17} />
                        {t("Plan around my bus", "बस के अनुसार योजना बनाएँ")}
                      </button>
                    )}
                  </div>
                )}
              </>
            ) : (
              <>
                <p role="alert">
                  {t(
                    "Couldn’t load this appointment.",
                    "अपॉइंटमेंट का विवरण नहीं मिला।",
                  )}
                </p>
                <button className="textLink" onClick={() => open(wanted)}>
                  {t("Try again", "फिर कोशिश करें")}
                </button>
              </>
            )}
          </Modal>
        )}
      </div>
    </CareProvider>
  );
}

function Arrival({
  visit,
  trip,
}: {
  visit: Visit;
  trip: import("./TimeCheck").TripInfo;
}) {
  const { t, time } = useLocale();
  if (trip.margin == null) return null;
  const departure = new Date(
    visit.starts.slice(0, 10) + "T" + trip.bus + ":00+05:30",
  );
  const eta = new Date(
    departure.getTime() - (trip.margin + (trip.boarding ?? 10)) * 60000,
  );
  const points = [
    [t("Gate 2", "गेट 2"), new Date(eta.getTime() - trip.ride * 60000)],
    [t("Bus stop", "बस स्टॉप"), eta],
    [t("Bus leaves", "बस प्रस्थान"), departure],
  ] as const;
  return (
    <aside className="routeSlip">
      <div>
        <BusFront size={18} />
        <b>{t("Estimated journey", "अनुमानित यात्रा")}</b>
        <span>
          {trip.margin} {t("min to spare", "मिनट अतिरिक्त")}
        </span>
      </div>
      <ol>
        {points.map(([label, when]) => (
          <li key={label}>
            <span>{label}</span>
            <strong>{time(when.toISOString())}</strong>
          </li>
        ))}
      </ol>
      <small>
        {trip.ride} {t("min ride", "मिनट यात्रा")} · {trip.boarding ?? 10}{" "}
        {t("min for boarding", "मिनट चढ़ने के लिए")}
      </small>
    </aside>
  );
}
