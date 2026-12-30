import { local } from "./hospitalLabels";
export { local } from "./hospitalLabels";
import { Comparison, Tools } from "./CareKit";
import { useState } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  ChevronRight,
  Clock3,
  Hospital,
  MapPin,
  Mic,
  Phone,
  Search,
} from "lucide-react";
import { useLocale } from "./shared";
import "./hospitals.css";

type Hours = [string, string];
export type Facility = {
  id: string;
  name: string;
  area?: [string, string];
  exam?: boolean;
  public?: boolean;
  directory?: boolean;
  services?: string[];
  hindi: string;
  city: string;
  care: string;
  address: string;
  location: string;
  phone: string;
  contact: [string, string];
  notes: [string, string];
  checked: string;
  sources: Record<string, string>;
  week: (Hours | null)[] | null;
  summer: Hours | null;
  extra: Hours | null;
  scope?: "opd" | "registration" | "clinic" | "confirm";
  untilLast?: string;
  counter: Hours | null;
  tokens: Hours[] | null;
};
type Plan = {
  status: string;
  window?: Hours;
  windows?: Hours[];
  tokenClose?: string;
  minutes?: number;
  nextDate?: string;
  nextWindow?: Hours;
};
export type HospitalAnswer = {
  kind: "hospitals";
  stage: string;
  booking?: boolean;
  tool?: string;
  guide?: "list" | "exam" | "fallback";
  area?: string;
  sector?: string;
  nearby?: boolean;
  pick?: number;
  follow?: boolean;
  route?: boolean;
  portal?: BookingRoute | null;
  catalog: Facility[];
  chain?: string;
  ids: string[];
  city: string;
  care: string;
  today: string;
  date: string;
  arrival: string;
  plan?: Plan;
  pending?: unknown;
};
export type OpdInput = { opd_date: string; opd_time: string };

export function HospitalLaunch({ open }: { open: () => void }) {
  const { t } = useLocale();
  return (
    <button className="facilityLaunch" onClick={open}>
      <span className="hospitalMark">
        <Hospital size={24} />
      </span>
      <span>
        <strong>{t("Find a hospital", "अस्पताल खोजें")}</strong>
        <small>
          {t(
            "Official booking options and published hours",
            "आधिकारिक बुकिंग और ओपीडी पंजीकरण का समय देखें",
          )}
        </small>
      </span>
      <span className="sourceStamp">
        <BadgeCheck size={17} />
        {t("View sources", "स्रोत देखें")}
      </span>
      <ChevronRight size={20} />
    </button>
  );
}
function clock(time: string) {
  const [h, m] = time.split(":");
  return String(+h % 12 || 12) + ":" + m + (+h < 12 ? " am" : " pm");
}
function range(w: Hours) {
  return clock(w[0]) + " – " + clock(w[1]);
}
const bookingHosts = {
  provider: [
    "www.eyeqindia.com",
    "www.asgeyehospital.com",
    "www.dragarwal.com",
    "www.maxhealthcare.in",
    "care.medanta.org",
  ],
  ors: "ors.gov.in",
  doctors: "www.manipalhospitals.com",
  request: [
    "bansaraeyecare.com",
    "dorikahospital.com",
    "parthadental.com",
    "www.asgeyehospital.com",
    "www.centreforsight.net",
    "www.childandeyehospitaldeoghar.com",
    "www.dragarwal.com",
  ],
  enquiry: [
    "nirmalhospitals.com",
    "timeshospital.in",
    "vyashospital.in",
    "www.bchtezpur.org",
    "www.nrias.ac.in",
    "www.vinayakhospitaldeoghar.com",
  ],
  call: ["redkarhospital.com"],
  app: "www.aiimsbilaspur.edu.in",
  preregister: "aravind.org",
  state: "onlinehmis.wbhealth.gov.in",
};
type BookingRoute = {
  kind: keyof typeof bookingHosts;
  url: string;
  source: string;
  state: string | null;
  checked: string;
};

export function portalDestination(answer: HospitalAnswer) {
  const route = answer.portal;
  if (!route || answer.ids.length !== 1 || !URL.canParse(route.url)) return;
  const url = new URL(route.url);
  if (
    url.protocol === "https:" &&
    [bookingHosts[route.kind]].flat().includes(url.host) &&
    !url.username &&
    !url.password
  )
    return url.href;
}

function BookingOption({
  answer,
  facility,
  leave,
}: {
  answer: HospitalAnswer;
  facility: Facility;
  leave: () => void;
}) {
  const { t } = useLocale();
  const route = answer.portal;
  const url = portalDestination(answer);
  if (!route || !url || facility.id !== answer.ids[0])
    return (
      <p className="counterOnly">
        {t(
          "Online booking link unverified. Check with the hospital before visiting.",
          "ऑनलाइन बुकिंग लिंक की पुष्टि नहीं हुई। आने से पहले अस्पताल से पूछें।",
        )}
      </p>
    );
  const group = facility.name.startsWith("AIIMS") ? "AIIMS" : route.state;
  const [title, detail, action] = {
    provider: [
      t("Hospital appointment page", "अस्पताल का अपॉइंटमेंट पेज"),
      t(
        "Select the Lucknow branch. Wait for confirmation from the provider.",
        "लखनऊ की शाखा चुनें। अस्पताल से पुष्टि का इंतज़ार करें।",
      ),
      t("Open hospital site", "अस्पताल की साइट खोलें"),
    ],
    ors: [
      t("Government OPD booking", "सरकारी ओपीडी बुकिंग"),
      t(
        "Choose " +
          group +
          " on ORS, then this hospital, department and an available date.",
        "ORS पर " + group + " चुनें। फिर यह अस्पताल, विभाग और उपलब्ध तारीख चुनें।",
      ),
      t("Open ORS", "ORS खोलें"),
    ],
    doctors: [
      t("Book with Manipal", "मणिपाल में बुकिंग"),
      t(
        "Choose a Jaipur doctor to check appointment options.",
        "अपॉइंटमेंट देखने के लिए जयपुर का डॉक्टर चुनें।",
      ),
      t("Choose a doctor", "डॉक्टर चुनें"),
    ],
    call: [
      t("Book by phone", "फ़ोन पर बुक करें"),
      t(
        "Call the appointment desk to confirm the department and day.",
        "विभाग और दिन पूछने के लिए अपॉइंटमेंट डेस्क पर कॉल करें।",
      ),
      t("Appointment desk", "अपॉइंटमेंट डेस्क"),
    ],
    enquiry: [
      t("Contact the hospital", "अस्पताल से संपर्क करें"),
      t(
        "Ask about appointments directly. Online booking is unverified.",
        "अपॉइंटमेंट के लिए अस्पताल से पूछें। ऑनलाइन बुकिंग की पुष्टि नहीं हुई है।",
      ),
      t("Open contact page", "संपर्क पेज खोलें"),
    ],
    request: [
      t("Request an appointment", "अपॉइंटमेंट का अनुरोध"),
      t(
        "Use the provider’s appointment option. Wait for confirmation from the hospital.",
        "वेबसाइट पर अपॉइंटमेंट का विकल्प चुनें। अस्पताल से पुष्टि का इंतज़ार करें।",
      ),
      t("Open branch page", "शाखा का पेज खोलें"),
    ],
    app: [
      t("Book in Swasthya", "स्वास्थ्य ऐप में बुकिंग"),
      t(
        "Get the official AIIMS Bilaspur app to book your visit.",
        "अपॉइंटमेंट के लिए एम्स बिलासपुर का आधिकारिक ऐप लें।",
      ),
      t("Get the app", "ऐप देखें"),
    ],
    preregister: [
      t("New patient registration", "नए मरीज़ का पंजीकरण"),
      t(
        "Pre-register with Aravind’s Dhrishti app. This step does not reserve a time.",
        "अरविंद के दृष्टि ऐप से पहले पंजीकरण करें। इससे समय आरक्षित नहीं होता।",
      ),
      t("View Dhrishti", "दृष्टि ऐप देखें"),
    ],
    state: [
      t("West Bengal OPD tickets", "पश्चिम बंगाल ओपीडी टिकट"),
      t(
        "After sign-in, check whether SSKM and your department are listed.",
        "लॉग इन के बाद देखें कि एसएसकेएम और आपका विभाग सूची में हैं या नहीं।",
      ),
      t("Check state portal", "राज्य पोर्टल देखें"),
    ],
  }[route.kind];
  return (
    <section className="bookingOption" aria-label={title}>
      <h4>
        <BadgeCheck size={19} />
        {title}
      </h4>
      <p>{detail}</p>
      <div>
        <a
          className="portalButton"
          href={url}
          onClick={leave}
          rel="noreferrer noopener"
          referrerPolicy="no-referrer"
        >
          {action} <ArrowUpRight size={18} />
        </a>
        <span>{new URL(url).hostname.replace(/^www\./, "")}</span>
      </div>
      <small>
        {t(
          "Your Medivo call ends here. Enter any OTP only on the official site or app.",
          "मेडिवो कॉल यहीं खत्म होगी। ओटीपी सिर्फ़ आधिकारिक साइट या ऐप पर डालें।",
        )}
      </small>
    </section>
  );
}

export function HospitalPanel({
  answer: a,
  disabled,
  submit,
  mic,
  leave,
}: {
  answer: HospitalAnswer;
  disabled: boolean;
  submit: (key: string, details: OpdInput) => void;
  mic: () => void;
  leave: () => void;
}) {
  const { t, lang, date } = useLocale();
  const hi = lang === "hi";
  const translate = (text: string) => (hi && local[text] ? local[text] : text);
  const [city, setCity] = useState(a.city),
    [care, setCare] = useState(a.care),
    [query, setQuery] = useState(a.stage === "browse" ? a.chain || "" : "");
  const [timed, setTimed] = useState(false);
  const [area, setArea] = useState(a.area || "");
  const [exam, setExam] = useState(a.guide === "exam");
  const [sector, setSector] = useState(a.sector || "");
  const lucknow = city === "Lucknow";
  const areas = [
    ...new Map(
      a.catalog
        .filter((r) => r.city === city && r.area && r.area[0] !== city)
        .map((r) => [r.area![0], t(...r.area!)]),
    ).entries(),
  ].sort((a, b) => a[1].localeCompare(b[1], hi ? "hi" : "en"));
  function clearLocal() {
    setArea("");
    setExam(false);
    setSector("");
  }
  function localChange() {
    setTimed(false);
    change();
  }

  const [details, setDetails] = useState(a.ids.length === 1 ? a.ids[0] : "");
  const [day, setDay] = useState(a.date || a.today),
    [arrival, setArrival] = useState(a.arrival);
  const [initial, setInitial] = useState(a.ids.length > 0);
  const [edited, setEdited] = useState(false);
  const pretty = (value: string) =>
    date(value + "T12:00:00+05:30", {
      day: "numeric",
      weekday: "short",
      month: "short",
      year: "numeric",
    });
  const f = a.catalog.find((r) => r.id === details);
  const hoursLabel =
    f?.scope === "clinic"
      ? t("Branch hours", "शाखा का समय")
      : f?.scope === "opd" || f?.scope === "confirm"
        ? t("OPD hours", "ओपीडी का समय")
        : t("OPD registration", "ओपीडी पंजीकरण");
  const summer = !!(
    f?.summer &&
    day.slice(5) >= "05-15" &&
    day.slice(5) <= "07-14"
  );
  // The first three rows must match spoken option numbers, also after “more”.
  const byId = new Map(a.catalog.map((row) => [row.id, row]));
  const rows = initial ? a.ids.flatMap((id) => byId.get(id) || []) : a.catalog;
  const results = rows.filter(
    (r) =>
      (!area ||
        r.area?.[0] === area ||
        (area === "Gomti Nagar" && r.area?.[0] === "Gomti Nagar Extension")) &&
      (!exam || r.exam) &&
      (!sector ||
        (sector === "public"
          ? r.public
          : r.public === false && !r.directory)) &&
      (!city || r.city === city) &&
      (!care || r.care === care || r.services?.includes(care)) &&
      (!timed || r.week || r.counter || r.untilLast) &&
      [
        r.name,
        r.hindi,
        r.city,
        local[r.city],
        r.address,
        r.location,
        ...(r.area || []),
        ...(r.services || []),
        r.exam ? "eye test vision test refraction आँखों की जाँच चश्मा आई टेस्ट" : "",
        r.id,
        r.care,
        local[r.care],
      ]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase().trim()),
  );
  const p = !edited && f?.id === a.ids[0] ? a.plan : undefined;
  const change = () => {
    setInitial(false);
    setEdited(true);
  };
  function all() {
    clearLocal();
    setCity("");
    setCare("");
    setDetails("");
    setQuery("");
    setInitial(false);
    setTimed(false);
    setEdited(true);
  }
  function displayName(r: Facility) {
    return hi ? r.hindi : r.name;
  }
  const title = (s: string, n: number) => {
    if (f?.scope === "clinic" || f?.scope === "opd") {
      switch (s) {
        case "early":
          return t(n + " min before opening", "खुलने से " + n + " मिनट पहले");
        case "within":
          return t(n + " min before closing", "बंद होने से " + n + " मिनट पहले");
        case "late":
          return n
            ? t(n + " min after closing", "बंद होने के " + n + " मिनट बाद")
            : t(
                "At closing time. Arrive earlier.",
                "बंद होने का समय है। पहले पहुँचें।",
              );
        case "unlisted":
          return t("No hours listed for this day", "इस दिन का समय उपलब्ध नहीं है");
        default:
          return hoursLabel;
      }
    }
    switch (s) {
      case "early":
        return t(
          n + " min before registration opens",
          "पंजीकरण शुरू होने से " + n + " मिनट पहले",
        );
      case "within":
        return t(
          n + " min before registration closes",
          "पंजीकरण बंद होने से " + n + " मिनट पहले",
        );
      case "late":
        return n === 0
          ? t(
              "At closing time. Arrive earlier.",
              "पंजीकरण बंद होने का समय है। पहले पहुँचें।",
            )
          : t(
              n + " min after registration closes",
              "पंजीकरण बंद होने के " + n + " मिनट बाद",
            );
      case "holiday":
        return t(
          "OPD closed for a national holiday",
          "राष्ट्रीय अवकाश पर ओपीडी बंद है",
        );
      case "token_cutoff":
        return t(
          "Token distribution has ended for this shift",
          "इस पाली के टोकन बंद हो गए हैं",
        );
      case "unlisted":
        return t(
          "No registration listed for this day",
          "इस दिन का पंजीकरण समय उपलब्ध नहीं है",
        );
      default:
        return t("Published registration window", "प्रकाशित पंजीकरण समय");
    }
  };
  return (
    <section
      className="hospitalPanel clinicResult"
      aria-label={t("Hospital finder", "अस्पताल खोजें")}
    >
      <div className="finderTop">
        <span>
          <BadgeCheck size={18} />
          {t("Hospital sources", "अस्पताल के स्रोत")}
        </span>
        <button
          type="button"
          className="lightLink finderMic"
          onClick={mic}
          disabled={disabled}
        >
          <Mic size={16} />
          {t("Use voice", "बोलें")}
        </button>
      </div>
      {f ? (
        <>
          <button className="lightLink" onClick={all}>
            <ArrowLeft size={16} />
            {t("All hospitals", "सभी अस्पताल")}
          </button>
          <h3>{displayName(f)}</h3>
          {f.area && (
            <div className="careSummary">
              <strong>
                {t(...f.area)} ·{" "}
                {f.public
                  ? t("Government", "सरकारी")
                  : f.directory
                    ? t("Insurer directory", "बीमा कंपनी की सूची")
                    : t("Hospital website", "अस्पताल की वेबसाइट")}
              </strong>
              <p>{t(...f.notes)}</p>
              {!!f.services?.length && (
                <div className="careFact">
                  {f.services.map((service) => (
                    <span key={service}>{translate(service)}</span>
                  ))}
                </div>
              )}
            </div>
          )}
          <p className="hospitalAddress">
            <MapPin size={17} />
            {f.address}
          </p>
          {f.phone && (
            <a
              className="facilityNumber"
              onClick={leave}
              href={"tel:" + f.phone.replaceAll(" ", "")}
            >
              <Phone size={15} />
              {t(...f.contact)} · {f.phone}
            </a>
          )}
          <Tools
            key={f.id}
            tool={a.tool}
            f={f}
            leave={leave}
            date={day}
            arrival={arrival}
          />
          {(!f.directory || a.portal) && (
            <BookingOption answer={a} facility={f} leave={leave} />
          )}
          <div className="opdBlock">
            <h4>
              <CalendarClock size={19} />
              {hoursLabel} · IST
            </h4>
            {f.week ? (
              <>
                <div className="opdWeek">
                  {summer && (
                    <small className="seasonHours">
                      {t(
                        "Summer hours · 15 May – 14 July",
                        "गर्मियों का समय · 15 मई – 14 जुलाई",
                      )}
                    </small>
                  )}
                  <div>
                    <b>{t("Mon–Fri", "सोम–शुक्र")}</b>
                    <span>
                      {range(summer ? f.summer! : f.week[0]!)}
                      {f.extra && (
                        <>
                          <br />
                          {range(f.extra)}
                        </>
                      )}
                    </span>
                  </div>
                  <div>
                    <b>{t("Sat", "शनि")}</b>
                    <span>{range(summer ? f.summer! : f.week[5]!)}</span>
                  </div>
                  {f.week[6] && (
                    <div>
                      <b>{t("Sun", "रवि")}</b>
                      <span>{range(f.week[6])}</span>
                    </div>
                  )}
                  {f.tokens && (
                    <div className="tokenHours">
                      <b>{t("Tokens · Mon–Fri", "टोकन · सोम–शुक्र")}</b>
                      <span>
                        {f.tokens.map((w) => (
                          <span key={w[0]}>{range(w)}</span>
                        ))}
                      </span>
                    </div>
                  )}
                </div>
                {!f.area && <p>{t(...f.notes)}</p>}
                {!f.area && !!f.services?.length && (
                  <div className="careFact">
                    {f.services.map((service) => (
                      <span key={service}>{translate(service)}</span>
                    ))}
                  </div>
                )}
                <form
                  className="opdForm"
                  onSubmit={(e) => {
                    e.preventDefault();
                    submit(f.id, { opd_date: day, opd_time: arrival });
                  }}
                >
                  <label>
                    {t("Visit date", "जाने की तारीख़")}
                    <input
                      type="date"
                      required
                      value={day}
                      min={a.today}
                      max="9998-12-31"
                      onChange={(e) => {
                        setDay(e.target.value);
                        setEdited(true);
                      }}
                    />
                  </label>
                  <label>
                    {t("Arrival time", "पहुँचने का समय")}
                    <input
                      type="time"
                      required
                      value={arrival}
                      onChange={(e) => {
                        setArrival(e.target.value);
                        setEdited(true);
                      }}
                    />
                  </label>
                  <button className="checkArrival" disabled={disabled}>
                    {t("Check arrival", "समय जाँचें")}
                    <ChevronRight size={17} />
                  </button>
                </form>
                {p && a.date && !a.pending && a.stage !== "invalid" && (
                  <div role="status" className={"arrivalReport " + p.status}>
                    <strong>
                      {p.status === "within" ? (
                        <CheckCircle2 size={18} />
                      ) : (
                        <Clock3 size={18} />
                      )}
                      {title(p.status, p.minutes ?? 0)}
                    </strong>
                    <p>
                      {pretty(a.date)}
                      {a.arrival ? " · " + clock(a.arrival) : ""}
                    </p>
                    {p.window && (
                      <p>
                        {hoursLabel} ·{" "}
                        {p.status === "hours" && p.windows
                          ? p.windows.map(range).join(" / ")
                          : range(p.window)}
                      </p>
                    )}
                    {p.tokenClose && (
                      <p>
                        {t("Tokens closed at", "टोकन बंद हुए")}{" "}
                        {clock(p.tokenClose)}
                      </p>
                    )}
                    {p.nextDate && p.nextWindow && (
                      <p>
                        {t("Next regular window", "अगला सामान्य समय")} ·{" "}
                        {pretty(p.nextDate)} · {range(p.nextWindow)}
                      </p>
                    )}
                    <p>
                      {t(
                        "Check holidays and queues with the hospital. Entry is not guaranteed.",
                        "छुट्टी और कतार अस्पताल से जाँचें। प्रवेश की गारंटी नहीं है।",
                      )}
                    </p>
                  </div>
                )}
              </>
            ) : f.untilLast ? (
              <>
                <div className="opdWeek">
                  <div>
                    <b>{t("From", "शुरुआत")}</b>
                    <span>
                      {clock(f.untilLast)} ·{" "}
                      {t("Until the last patient", "अंतिम मरीज़ तक")}
                    </span>
                  </div>
                </div>
                <strong className="unpublished">
                  {t("Confirm the day by phone", "दिन की पुष्टि फ़ोन पर करें")}
                </strong>
              </>
            ) : f.counter ? (
              <>
                <div className="opdWeek">
                  <div>
                    <b>{t("General OPD", "सामान्य ओपीडी")}</b>
                    <span>{range(f.counter)}</span>
                  </div>
                </div>
                <strong className="unpublished">
                  {t("Confirm your department’s day", "विभाग के दिन की पुष्टि करें")}
                </strong>
                {!f.area && <p>{t(...f.notes)}</p>}
                {!f.area && !!f.services?.length && (
                  <div className="careFact">
                    {f.services.map((service) => (
                      <span key={service}>{translate(service)}</span>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <>
                <strong className="unpublished">
                  {t(
                    f.scope === "confirm"
                      ? "Call for OPD hours"
                      : "Registration hours unverified",
                    f.scope === "confirm"
                      ? "ओपीडी का समय फ़ोन पर पूछें"
                      : "पंजीकरण समय की पुष्टि नहीं हुई",
                  )}
                </strong>
                {!f.area && <p>{t(...f.notes)}</p>}
              </>
            )}
          </div>
          <div className="hospitalSources">
            <small>
              {t("Sources checked", "स्रोत जाँचे गए")} · {pretty(f.checked)}
            </small>
            {a.portal &&
              a.portal.source !== a.portal.url &&
              !Object.values(f.sources).includes(a.portal.source) && (
                <a
                  href={a.portal.source}
                  onClick={leave}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {t("Booking source", "बुकिंग का स्रोत")}
                  <ArrowUpRight size={14} />
                </a>
              )}
            {Object.entries(f.sources).map(([name, url]) => (
              <a
                key={url}
                onClick={leave}
                href={url}
                target="_blank"
                rel="noopener noreferrer"
              >
                {name}
                <ArrowUpRight size={14} />
              </a>
            ))}
          </div>
        </>
      ) : a.tool === "compare" && !edited ? (
        <>
          <button className="lightLink" onClick={all}>
            <ArrowLeft size={16} />
            {t("All hospitals", "सभी अस्पताल")}
          </button>
          <h3>{t("Compare hospitals", "अस्पतालों की तुलना")}</h3>
          <Comparison
            rows={rows}
            disabled={disabled}
            open={(id) => {
              if (!disabled) submit(id, { opd_date: "", opd_time: "" });
            }}
          />
        </>
      ) : (
        <>
          <h3>
            {lucknow
              ? exam
                ? t("Eye tests in Lucknow", "लखनऊ में आँखों की जाँच")
                : t("Lucknow hospitals", "लखनऊ के अस्पताल")
              : t("Hospital finder", "अस्पताल खोजें")}
          </h3>
          <p>
            {a.stage === "missing" && !edited
              ? t(
                  "No verified match. Browse the directory below.",
                  "मिलान नहीं मिला। नीचे सूची देखें।",
                )
              : a.stage === "readonly" && !edited
                ? t(
                    "No booking was made. Contact the hospital directly.",
                    "बुकिंग नहीं हुई। अस्पताल से संपर्क करें।",
                  )
                : lucknow
                  ? a.guide === "fallback" && !edited
                    ? t(
                        "Test availability unverified here. Call these centres before visiting.",
                        "यहाँ जाँच की पुष्टि नहीं हुई। आने से पहले केंद्र से पूछें।",
                      )
                    : exam
                      ? t(
                          "These providers list eye exams or refraction. Choose by area or hospital type.",
                          "इन अस्पतालों में आँखों या चश्मे के नंबर की जाँच होती है। इलाका या अस्पताल का प्रकार चुनें।",
                        )
                      : t(
                          "Hospital websites, government listings and an insurer directory. Confirm services before travel.",
                          "अस्पताल की वेबसाइट, सरकारी स्रोत और बीमा कंपनी की सूची। जाने से पहले सेवा की पुष्टि करें।",
                        )
                  : t(
                      "Choose a hospital for appointment options and published hours.",
                      "अपॉइंटमेंट और प्रकाशित समय देखने के लिए अस्पताल चुनें।",
                    )}
          </p>
          <div className="directoryFilters">
            <label>
              {t("City", "शहर")}
              <select
                aria-label={t("City", "शहर")}
                value={city}
                onChange={(e) => {
                  clearLocal();
                  if (e.target.value === "Lucknow") setTimed(false);
                  setCity(e.target.value);
                  change();
                }}
              >
                <option value="">{t("All cities", "सभी शहर")}</option>
                {[...new Set(a.catalog.map((r) => r.city))]
                  .sort((a, b) =>
                    translate(a).localeCompare(translate(b), hi ? "hi" : "en"),
                  )
                  .map((c) => (
                    <option value={c} key={c}>
                      {translate(c)}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              {t("Care", "विभाग")}
              <select
                aria-label={t("Care", "विभाग")}
                value={care}
                onChange={(e) => {
                  if (e.target.value !== "Eye care") setExam(false);
                  setCare(e.target.value);
                  change();
                }}
              >
                <option value="">{t("All types", "सभी विभाग")}</option>
                {[
                  ...new Set(
                    a.catalog.flatMap((r) => [r.care, ...(r.services || [])]),
                  ),
                ].map((c) => (
                  <option value={c} key={c}>
                    {translate(c)}
                  </option>
                ))}
              </select>
            </label>
            {city && areas.length > 0 && (
              <label>
                {t("Area", "इलाका")}
                <select
                  value={area}
                  aria-label={t("Area", "इलाका")}
                  onChange={(e) => {
                    setArea(e.target.value);
                    localChange();
                  }}
                >
                  <option value="">{t("All areas", "सभी इलाके")}</option>
                  {areas.map(([key, value]) => (
                    <option value={key} key={key}>
                      {value}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {lucknow && (
              <>
                <label>
                  {t("Hospital type", "अस्पताल का प्रकार")}
                  <select
                    value={sector}
                    aria-label={t("Hospital type", "अस्पताल का प्रकार")}
                    onChange={(e) => {
                      setSector(e.target.value);
                      localChange();
                    }}
                  >
                    <option value="">{t("All listings", "सभी केंद्र")}</option>
                    <option value="public">{t("Government", "सरकारी")}</option>
                    <option value="private">
                      {t("Private · direct sources", "निजी · प्रत्यक्ष स्रोत")}
                    </option>
                  </select>
                </label>
              </>
            )}
            <label className="facilitySearch">
              <Search size={18} />
              <input
                aria-label={t("Hospital or locality", "अस्पताल या इलाका")}
                type="search"
                placeholder={t("Hospital or locality", "अस्पताल या इलाका")}
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  change();
                }}
              />
            </label>
          </div>
          {(lucknow ||
            (city && a.catalog.some((x) => x.city === city && x.exam))) && (
            <label className="hoursToggle">
              <input
                type="checkbox"
                checked={exam}
                onChange={(e) => {
                  setExam(e.target.checked);
                  if (e.target.checked) setCare("Eye care");
                  change();
                }}
              />
              {t("Confirmed eye test services only", "सिर्फ़ पुष्ट नेत्र जाँच सेवाएँ")}
            </label>
          )}
          {!lucknow && (
            <label className="hoursToggle">
              <input
                type="checkbox"
                checked={timed}
                onChange={(e) => {
                  setTimed(e.target.checked);
                  change();
                }}
              />
              {t("Published hours only", "केवल प्रकाशित समय")}
            </label>
          )}
          <div className="matchCount">
            <span role="status">
              {results.length} /{" "}
              {city
                ? a.catalog.filter((r) => r.city === city).length
                : a.catalog.length}{" "}
              {t("locations", "स्थान")}
            </span>
            <button onClick={all}>{t("Clear filters", "फ़िल्टर हटाएँ")}</button>
          </div>
          <div className="branchList">
            {results.map((r, index) => (
              <button
                key={r.id}
                disabled={disabled}
                className="branch"
                onClick={() =>
                  submit(r.id, {
                    opd_date: edited ? "" : a.date,
                    opd_time: !edited && a.date ? a.arrival : "",
                  })
                }
              >
                <span>
                  <strong>
                    {(a.stage === "localities" || a.stage === "choose") &&
                      initial &&
                      index < 3 &&
                      !a.nearby && (
                        <span className="spokenChoice">{index + 1}</span>
                      )}
                    {displayName(r)}
                  </strong>
                  <small>
                    {r.area && city ? t(...r.area) : translate(r.city)} ·{" "}
                    {translate(r.care)}
                    {r.public && t(" · Government", " · सरकारी")}
                  </small>
                  {r.exam && (
                    <em>
                      <CheckCircle2 size={14} />
                      {r.id === "lko-kgmu"
                        ? t("Refraction · Mon to Sat", "चश्मे का नंबर · सोम से शनि")
                        : t("Eye exams listed", "नेत्र जाँच उपलब्ध")}
                    </em>
                  )}
                  {r.directory && (
                    <small className="directoryLabel">
                      {t(
                        "Insurer directory · confirm services",
                        "बीमा कंपनी की सूची · सेवा की पुष्टि करें",
                      )}
                    </small>
                  )}
                  {(r.week || r.counter || r.untilLast) && (
                    <em>
                      <CalendarClock size={14} />
                      {r.scope
                        ? r.scope === "clinic"
                          ? t("View branch hours", "शाखा का समय")
                          : t("View OPD hours", "ओपीडी का समय")
                        : r.counter
                          ? t("View counter hours", "काउंटर का समय")
                          : t("Plan OPD visit", "ओपीडी का समय जाँचें")}
                    </em>
                  )}
                </span>
                <ChevronRight size={18} />
              </button>
            ))}
            {!results.length && (
              <p>
                {t(
                  "No matching listing. Try another city or clear filters.",
                  "यहाँ कोई मिलान नहीं है। दूसरा शहर चुनें या फ़िल्टर हटाएँ।",
                )}
              </p>
            )}
          </div>
        </>
      )}
      <p className="directoryNote">
        {t(
          "Only the hospital can confirm your appointment.",
          "अपॉइंटमेंट की पुष्टि सिर्फ़ अस्पताल कर सकता है।",
        )}
      </p>
    </section>
  );
}
