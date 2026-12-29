import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  Bookmark,
  CalendarPlus,
  Check,
  Copy,
  Download,
  Navigation2,
  Pencil,
  Trash2,
  X,
  ArrowUpRight,
} from "lucide-react";
import { api, useLocale } from "./shared";
import { hosted } from "./dictation";
import type { Facility } from "./Hospitals";

type Plan = { id: string; at: string; lead: number; done: number[] };
type List = { saved: string[]; plans: Plan[] };
type Directory = { catalog: Facility[]; online: string[] };
type Care = List &
  Directory & {
    loading: boolean;
    failed: boolean;
    temporary: boolean;
    retry: () => void;
    save: (id: string, flag: boolean) => void;
    update: (plan: Plan, remove?: boolean) => void;
  };
const Context = createContext<Care | null>(null);
export function useCare() {
  const data = useContext(Context);
  if (!data) throw Error("Missing patient");
  return data;
}
const localTime = (at: string) => new Date(at + ":00+05:30");
const istDate = (time: number) =>
  new Date(time + 19800000).toISOString().slice(0, 10);
const idOK = (value: unknown): value is string =>
  typeof value === "string" && /^[a-z0-9-]{1,80}$/.test(value);
const alarms = [0, 30, 60, 120, 1440];
function storage() {
  return hosted ? window.localStorage : window.sessionStorage;
}
function read(key: string): List {
  try {
    const list = JSON.parse(storage().getItem(key) || "null");
    if (Array.isArray(list?.saved) && Array.isArray(list?.plans)) {
      return {
        saved: list.saved.filter(idOK),
        plans: list.plans.filter(
          (p: Plan) =>
            p &&
            idOK(p.id) &&
            /^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(p.at) &&
            Number.isFinite(+localTime(p.at)) &&
            alarms.includes(p.lead) &&
            Array.isArray(p.done) &&
            p.done.every((x) => Number.isInteger(x) && x >= 0 && x < 3),
        ),
      };
    }
  } catch {
    /* blocked browser storage */
  }
  return { saved: [], plans: [] };
}
export function CareProvider({
  children,
  profile,
}: {
  children: ReactNode;
  profile: string;
}) {
  const key = "mv-care-v1-" + profile;
  const [list, setList] = useState(() => read(key));
  const current = useRef(list);
  const [temporary, setTemporary] = useState(false);
  const [data, setData] = useState<Directory>({ catalog: [], online: [] });
  const [attempt, setAttempt] = useState(0),
    [status, setStatus] = useState("loading");
  useEffect(() => {
    let active = true;
    setStatus("loading");
    api<Directory>("hospitals")
      .then((d) => {
        if (active) {
          setData(d);
          setStatus("ready");
        }
      })
      .catch(() => {
        if (active) setStatus("error");
      });
    function sync(e: StorageEvent) {
      if (e.key === key || e.key === null) {
        current.current = read(key);
        setList(current.current);
      }
    }
    window.addEventListener("storage", sync);
    return () => {
      active = false;
      window.removeEventListener("storage", sync);
    };
  }, [attempt, key]);
  function commit(next: List) {
    current.current = next;
    setList(next);
    try {
      storage().setItem(key, JSON.stringify(next));
      setTemporary(false);
    } catch {
      setTemporary(true);
    }
  }
  function save(id: string, flag: boolean) {
    const set = new Set(current.current.saved);
    if (flag) set.add(id);
    else set.delete(id);
    commit({ ...current.current, saved: [...set] });
  }
  function update(plan: Plan, remove = false) {
    const plans = current.current.plans.filter((p) => p.id !== plan.id);
    if (!remove) plans.push(plan);
    commit({
      ...current.current,
      plans: plans.sort((a, b) => a.at.localeCompare(b.at)),
    });
  }
  return (
    <Context.Provider
      value={{
        ...list,
        ...data,
        save,
        update,
        temporary,
        loading: status === "loading",
        failed: status === "error",
        retry: () => setAttempt((n) => n + 1),
      }}
    >
      {children}
    </Context.Provider>
  );
}

export function mapLink(f: Facility) {
  if (!f.address || f.area?.[0] === f.city) return;
  return (
    "https://www.google.com/maps/dir/?api=1&destination=" +
    encodeURIComponent(f.name + ", " + f.address + ", India")
  );
}
export function Directions({ f, leave }: { f: Facility; leave?: () => void }) {
  const { t } = useLocale();
  const url = mapLink(f);
  return url ? (
    <a
      href={url}
      className="careLink"
      rel="noreferrer noopener"
      target="_blank"
      onClick={leave}
    >
      <Navigation2 size={16} />
      {t("Directions", "दिशा")}
    </a>
  ) : null;
}
export function Save({
  f,
  compact = false,
}: {
  f: Facility;
  compact?: boolean;
}) {
  const { t, lang } = useLocale(),
    { saved, save } = useCare();
  const on = saved.includes(f.id),
    label = on
      ? t("Remove from saved", "सूची से हटाएँ")
      : t("Save hospital", "अस्पताल सहेजें");
  return (
    <button
      type="button"
      aria-pressed={on}
      aria-label={label + " · " + (lang === "hi" ? f.hindi : f.name)}
      title={label}
      className={compact ? "careSave" : "careLink"}
      onClick={() => save(f.id, !on)}
    >
      <Bookmark size={compact ? 19 : 16} fill={on ? "currentColor" : "none"} />
      {!compact && (on ? t("Saved", "सहेजा") : t("Save", "सहेजें"))}
    </button>
  );
}
function calendar(p: Plan, f: Facility, hi: boolean) {
  const utc = (d: Date) =>
    d.toISOString().replaceAll("-", "").replaceAll(":", "").replace(".000", "");
  const escape = (s: string) =>
    s
      .replaceAll("\\", "\\\\")
      .replaceAll(",", "\\,")
      .replaceAll(";", "\\;")
      .replace(/[\r\n]+/g, "\\n");
  // Fold by octets without splitting a multi-byte Devanagari character.
  function fold(line: string) {
    const bytes = new TextEncoder();
    let count = 0,
      result = "";
    for (const ch of line) {
      const size = bytes.encode(ch).length;
      if (count + size > 75) {
        result += "\r\n ";
        count = 1;
      }
      result += ch;
      count += size;
    }
    return result;
  }
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Medivo//Visit Planner//EN",
    "CALSCALE:GREGORIAN",
    "BEGIN:VEVENT",
    "UID:" + p.id + "-" + p.at.replace(/\D/g, "") + "@medivo.local",
    "DTSTAMP:" + utc(new Date()),
    "DTSTART:" + utc(localTime(p.at)),
    "STATUS:TENTATIVE",
    "CLASS:PRIVATE",
    "SUMMARY:" +
      escape(hi ? "मुलाकात की योजना · " + f.hindi : "Planned visit · " + f.name),
    "LOCATION:" + escape(f.address),
    "DESCRIPTION:" +
      escape(
        hi
          ? "निजी योजना। अस्पताल से पुष्टि करें।"
          : "Personal plan only. Confirm with the hospital.",
      ),
  ];
  if (p.lead)
    lines.push(
      "BEGIN:VALARM",
      "TRIGGER:-PT" + p.lead + "M",
      "ACTION:DISPLAY",
      "DESCRIPTION:" + escape(hi ? f.hindi : f.name),
      "END:VALARM",
    );
  lines.push("END:VEVENT", "END:VCALENDAR");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([lines.map(fold).join("\r\n") + "\r\n"], {
      type: "text/calendar;charset=utf-8",
    }),
  );
  a.download = "Medivo-" + f.id + "-" + p.at.slice(0, 10) + ".ics";
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
export function DeviceNote() {
  const { temporary } = useCare(),
    { t } = useLocale();
  return (
    <small className="deviceNote" role="status">
      {temporary
        ? t(
            "Storage blocked. Changes last only while this page stays open.",
            "स्टोरेज बंद है। बदलाव पेज बंद होने तक ही रहेंगे।",
          )
        : hosted
          ? t(
              "Stored in this browser for this profile. Anyone using this profile can see it.",
              "इस ब्राउज़र और प्रोफ़ाइल में सुरक्षित। प्रोफ़ाइल का उपयोग करने वाले इसे देख सकेंगे।",
            )
          : t("Saved in this tab only.", "इसी टैब में सहेजा गया।")}
    </small>
  );
}
export function VisitPlan({
  f,
  initial = false,
  date = "",
  arrival = "",
}: {
  f: Facility;
  initial?: boolean;
  date?: string;
  arrival?: string;
}) {
  const { t, lang, day, time } = useLocale(),
    { plans, update } = useCare();
  const plan = plans.find((p) => p.id === f.id);
  const [editing, edit] = useState(initial && !plan);
  const [confirm, ask] = useState(false);
  const [when, setWhen] = useState(""),
    [hour, setHour] = useState(""),
    [lead, alarm] = useState(60);
  const [error, fail] = useState(false),
    [downloaded, setDownloaded] = useState(false);
  const today = istDate(Date.now());
  function start() {
    const suggested =
      date &&
      (date > today ||
        (date === today &&
          arrival &&
          +localTime(date + "T" + arrival) > Date.now()))
        ? date
        : istDate(Date.now() + 86400000);
    setWhen(plan?.at.slice(0, 10) || suggested);
    setHour(plan?.at.slice(11) || arrival || "09:00");
    alarm(plan?.lead ?? 60);
    fail(false);
    ask(false);
    edit(true);
  }
  useEffect(() => {
    if (initial && !plan) start();
  }, [initial]);
  if (editing)
    return (
      <form
        className="planForm"
        onSubmit={(e) => {
          e.preventDefault();
          const at = when + "T" + hour;
          if (
            !Number.isFinite(+localTime(at)) ||
            +localTime(at) <= Date.now()
          ) {
            fail(true);
            return;
          }
          update({ id: f.id, at, lead, done: plan?.done ?? [] });
          edit(false);
          setDownloaded(false);
        }}
      >
        <strong>{t("Plan a visit", "मुलाकात की योजना")}</strong>
        <p>
          {t(
            "Personal reminder only. Confirm the visit and timing with the hospital.",
            "यह निजी रिमाइंडर है। अस्पताल से मुलाकात और समय की पुष्टि करें।",
          )}
        </p>
        <div className="planInputs">
          <label>
            {t("Date", "तारीख़")}
            <input
              type="date"
              min={today}
              required
              value={when}
              onChange={(e) => setWhen(e.target.value)}
            />
          </label>
          <label>
            {t("Arrival · IST", "पहुँचने का समय · IST")}
            <input
              type="time"
              required
              value={hour}
              onChange={(e) => setHour(e.target.value)}
            />
          </label>
        </div>
        <label>
          {t("Calendar reminder", "कैलेंडर रिमाइंडर")}
          <select value={lead} onChange={(e) => alarm(+e.target.value)}>
            {alarms.map((x, i) => (
              <option key={x} value={x}>
                {
                  [
                    t("None", "कोई नहीं"),
                    t("30 minutes before", "30 मिनट पहले"),
                    t("1 hour before", "1 घंटे पहले"),
                    t("2 hours before", "2 घंटे पहले"),
                    t("1 day before", "1 दिन पहले"),
                  ][i]
                }
              </option>
            ))}
          </select>
        </label>
        {error && (
          <small role="alert">
            {t("Choose a future arrival time.", "आने वाला समय चुनें।")}
          </small>
        )}
        <DeviceNote />
        <div className="careActions">
          <button type="submit" className="carePrimary">
            {t("Save plan", "योजना सहेजें")}
          </button>
          <button
            type="button"
            className="careLink"
            onClick={() => edit(false)}
          >
            {t("Cancel", "रद्द करें")}
          </button>
        </div>
      </form>
    );
  if (!plan)
    return (
      <button type="button" className="careLink" onClick={start}>
        <CalendarPlus size={16} />
        {t("Plan visit", "योजना बनाएँ")}
      </button>
    );
  const at = localTime(plan.at).toISOString();
  const tasks = [
    t("Confirm OPD hours and appointment", "समय व अपॉइंटमेंट की पुष्टि"),
    t("Pack ID and relevant reports", "पहचान पत्र और रिपोर्ट रखें"),
    t("Check the route and travel time", "रास्ता और यात्रा समय जाँचें"),
  ];
  return (
    <div className="planView">
      <strong>
        {day(at)} · {time(at)} IST
      </strong>
      <p>
        {t(
          "Personal plan · Hospital confirmation required",
          "निजी योजना · अस्पताल से पुष्टि ज़रूरी",
        )}
      </p>
      <details>
        <summary>
          {t("Visit checklist", "तैयारी सूची")} · {plan.done.length}/3
        </summary>
        {tasks.map((item, i) => (
          <label key={i}>
            <input
              type="checkbox"
              checked={plan.done.includes(i)}
              onChange={(e) =>
                update({
                  ...plan,
                  done: e.target.checked
                    ? [...plan.done, i]
                    : plan.done.filter((x) => x !== i),
                })
              }
            />
            {item}
          </label>
        ))}
      </details>
      <div className="careActions">
        <button
          type="button"
          className="careLink"
          onClick={() => {
            calendar(plan, f, lang === "hi");
            setDownloaded(true);
          }}
        >
          <Download size={16} />
          {t("Add to calendar", "कैलेंडर में जोड़ें")}
        </button>
        <button type="button" className="careLink" onClick={start}>
          <Pencil size={15} />
          {t("Edit", "बदलें")}
        </button>
        <button type="button" className="careLink" onClick={() => ask(true)}>
          <Trash2 size={15} />
          {t("Remove", "हटाएँ")}
        </button>
      </div>
      {downloaded && (
        <small role="status">
          {t(
            "Open the .ics file in your calendar to activate the reminder. Changes here won’t update the imported event.",
            "रिमाइंडर के लिए कैलेंडर में .ics फ़ाइल खोलें। बाद के बदलाव वहाँ अपने आप नहीं होंगे।",
          )}
        </small>
      )}
      {confirm && (
        <div className="careActions">
          <button
            type="button"
            className="carePrimary"
            onClick={() => {
              update(plan, true);
              ask(false);
            }}
          >
            {t("Remove plan from Medivo", "मेडिवो से योजना हटाएँ")}
          </button>
          <button className="careLink" type="button" onClick={() => ask(false)}>
            {t("Keep", "रखें")}
          </button>
        </div>
      )}
    </div>
  );
}
export function Tools({
  f,
  tool,
  leave,
  date,
  arrival,
}: {
  f: Facility;
  tool?: string;
  leave: () => void;
  date: string;
  arrival: string;
}) {
  const { t, lang } = useLocale(),
    { saved } = useCare();
  const [copy, status] = useState("");
  const info = [
    lang === "hi" ? f.hindi : f.name,
    f.address,
    f.phone,
    mapLink(f),
    Object.values(f.sources)[0],
  ]
    .filter(Boolean)
    .join("\n");
  async function copyText() {
    try {
      await navigator.clipboard.writeText(info);
      status("ok");
    } catch {
      status("manual");
    }
  }
  return (
    <>
      <div className="careActions detailActions">
        <Save f={f} />
        <Directions f={f} leave={leave} />
        <button className="careLink" type="button" onClick={copyText}>
          {copy === "ok" ? <Check size={16} /> : <Copy size={16} />}
          {copy === "ok"
            ? t("Copied", "कॉपी हुआ")
            : t("Copy details", "विवरण कॉपी करें")}
        </button>
        <VisitPlan
          key={f.id}
          f={f}
          initial={tool === "plan"}
          date={date}
          arrival={arrival}
        />
      </div>
      {copy === "manual" && (
        <textarea
          readOnly
          onFocus={(e) => e.currentTarget.select()}
          aria-label={t("Hospital details", "अस्पताल का विवरण")}
          value={info}
        />
      )}
      {saved.includes(f.id) && <DeviceNote />}
    </>
  );
}
export function Comparison({
  rows,
  open,
  remove,
  disabled,
}: {
  rows: Facility[];
  disabled?: boolean;
  open: (id: string) => void;
  remove?: (id: string) => void;
}) {
  const { t, lang } = useLocale(),
    { online } = useCare();
  return (
    <div
      className="careComparison"
      aria-label={t("Compare hospitals", "अस्पतालों की तुलना")}
    >
      {rows.map((f) => (
        <section key={f.id}>
          <div className="spread">
            <Save f={f} compact />
            {remove && (
              <button
                type="button"
                onClick={() => remove(f.id)}
                aria-label={t("Remove", "हटाएँ") + " " + f.name}
              >
                <X size={17} />
              </button>
            )}
          </div>
          <h4>{lang === "hi" ? f.hindi : f.name}</h4>
          <p>
            {f.area ? t(...f.area) : f.city} ·{" "}
            {f.public
              ? t("Government", "सरकारी")
              : f.directory
                ? t("Insurer listing", "बीमा सूची")
                : f.area
                  ? t("Private", "निजी")
                  : f.care}
          </p>
          <strong>{t("Services", "सेवाएँ")}</strong>
          <p>{t(...f.notes)}</p>
          <strong>{t("Booking", "बुकिंग")}</strong>
          <p>
            {online.includes(f.id)
              ? t("Official link", "आधिकारिक लिंक")
              : t("Check with hospital", "अस्पताल से पूछें")}
          </p>
          <strong>{t("Phone", "फ़ोन")}</strong>
          <p>{f.phone || t("Unverified", "अपुष्ट")}</p>
          <button
            type="button"
            className="careLink"
            disabled={disabled}
            onClick={() => open(f.id)}
          >
            {t("View details", "विवरण")}
            <ArrowUpRight size={15} />
          </button>
        </section>
      ))}
    </div>
  );
}
