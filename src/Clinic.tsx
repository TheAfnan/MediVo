import { useState, useEffect } from "react";
import {
  MapPin,
  ChevronRight,
  BookOpenCheck,
  ArrowLeft,
  Stethoscope,
  CalendarCheck2,
  Check,
  CornerDownRight,
  FileText,
  ShieldCheck,
  ArrowRight,
  Milestone,
  Building2,
} from "lucide-react";
import { api, useLocale, Busy } from "./shared";

type Pair = [string, string];
type Row = {
  service: string;
  name: Pair;
  department: Pair;
  clinic: Pair;
  area: Pair;
  room: number;
  providers: Record<string, Pair>;
  revision: number;
};
type Visit = {
  service: string;
  room: number;
  starts: string;
  state: string;
  clinician: string;
};
export type Answer = {
  kind: string;
  rows?: Row[];
  guide?: {
    source: Pair;
    revision: number;
    desk: number;
    bring: [string, string, string];
  };
  visits?: Visit[];
};
type HistoryRow = {
  id: string;
  intent: string;
  service: string;
  active: boolean;
  updated: string;
  version: number;
};
type EventRow = { version: number; events: [string, string][] };
const serviceNames: Record<string, Pair> = {
  scan: ["Eye scan", "आँखों का स्कैन"],
  review: ["Eye review", "आँखों की दोबारा जाँच"],
  consult: ["Eye consultation", "नेत्र परामर्श"],
  eye: ["Eye care", "नेत्र विभाग"],
  dental: ["Dental check-up", "दाँतों की जाँच"],
};
const goals: Record<string, Pair> = {
  hospitals: ["Hospital finder", "अस्पताल खोजें"],
  pickup: ["Pickup pass", "पिकअप पास"],
  follow: ["Visit options", "मुलाकात के विकल्प"],
  check: ["Appointment time", "मुलाकात का समय"],
  swap: ["Private swap", "निजी अदला-बदली"],
  cancel: ["Cancel visit", "मुलाकात रद्द करें"],
  directory: ["Clinic search", "क्लिनिक की खोज"],
  prep: ["Visit guide", "मुलाकात निर्देश"],
  status: ["My appointments", "मेरी अपॉइंटमेंट"],
  history: ["Visit history", "पिछली मुलाकातें"],
  reschedule: ["Reschedule visit", "समय बदलना"],
  book: ["New appointment", "नई अपॉइंटमेंट"],
  trip: ["Travel planning", "यात्रा की योजना"],
  reminder: ["Reminder", "रिमाइंडर"],
};
const toolLabel: Record<string, Pair> = {
  hospitals: ["Hospital sources", "अस्पताल के स्रोत"],
  reminder: ["Reminder", "रिमाइंडर"],
  pickup: ["Pickup pass", "पिकअप पास"],
  identity: ["Identity", "पहचान"],
  recovery: ["Call recovery", "कॉल बहाली"],
  repeat: ["Time check", "समय जाँच"],
  matching: ["Private matching", "निजी मिलान"],
  availability: ["Availability", "खाली समय"],
  travel: ["Travel window", "यात्रा का समय"],
  calendar: ["Clinic calendar", "क्लिनिक कैलेंडर"],
  verification: ["Saved status", "सहेजी गई स्थिति"],
  intake: ["Request", "अनुरोध"],
  directory: ["Clinic directory", "क्लिनिक सूची"],
  guide: ["Visit guide", "मुलाकात निर्देश"],
  visits: ["Visit records", "मुलाकात रिकॉर्ड"],
  staff: ["Staff review", "स्टाफ़ समीक्षा"],
  approval: ["Approval", "सहमति"],
  checkpoint: ["Saved progress", "सहेजी गई प्रगति"],
};
const outcomes: Record<string, Pair> = {
  reminder_cancelled: ["Reminder cancelled", "संदेश रद्द हुआ"],
  failed: ["Delivery failed", "डिलीवरी असफल"],
  active: ["Ready to share", "साझा करने के लिए तैयार"],
  scheduled: ["Scheduled", "तय हुआ"],
  delivered: ["Test inbox delivery", "टेस्ट इनबॉक्स में पहुँचा"],
  used: ["Viewed once", "एक बार देखा"],
  superseded: ["Appointment changed", "मुलाकात बदली"],
  helper: ["Choose a helper", "सहायक चुनें"],
  lead: ["Reminder time", "संदेश का समय"],
  resumed: ["Resumed securely", "कॉल फिर शुरू हुई"],
  matched: ["Time confirmed", "समय सही है"],
  correct: ["Correction given", "सही समय बताया"],
  swap: ["Private swap", "निजी अदला-बदली"],
  joined: ["Search requested", "खोज का अनुरोध"],
  offered: ["New time proposed", "नया समय प्रस्तावित"],
  preferences: ["Check your time range", "समय सीमा जाँचें"],
  window: ["Choose a time range", "समय सीमा चुनें"],
  vacancy: ["Opening available", "खाली समय उपलब्ध"],
  closed: ["Request closed", "अनुरोध बंद"],
  review: ["Staff review", "स्टाफ़ समीक्षा"],
  scheduling: ["Check the schedule", "समय की जाँच"],
  checked: ["Checked", "जाँच पूरी"],
  approved: ["Approved", "अनुमोदित"],
  required: ["Waiting for consent", "सहमति की प्रतीक्षा"],
  accepted: ["Confirmed by you", "आपकी सहमति"],
  revoked: ["Consent cleared", "नई सहमति चाहिए"],
  declined: ["Declined", "अस्वीकृत"],
  pending: ["Check saved status", "स्थिति की जाँच"],
  service: ["Choose a service", "सेवा चुनें"],
  date: ["Choose a day", "दिन चुनें"],
  choose: ["Choose a visit", "मुलाकात चुनें"],
  times: ["Select a time", "समय चुनें"],
  offer: ["Review proposal", "समय जाँचें"],
  confirmed: ["Visit booked", "मुलाकात तय हुई"],
  rescheduled: ["Time changed", "समय बदला"],
  cancelled: ["Visit cancelled", "मुलाकात रद्द हुई"],
  kept: ["Current visit fits", "मौजूदा समय ठीक है"],
  timeout: [
    "Response lost, checked the same operation",
    "जवाब नहीं मिला। उसी बदलाव की जाँच हुई",
  ],
  directory: ["Look up a clinic", "क्लिनिक की खोज"],
  staff: ["Staff review needed", "स्टाफ़ समीक्षा चाहिए"],
  draft: ["Draft only", "केवल मसौदा"],
  clarify: ["Waiting for details", "जानकारी की प्रतीक्षा"],
  visits: ["Check your visits", "मुलाकात की पुष्टि"],
  retry: ["Unavailable, retry once", "उपलब्ध नहीं, एक और प्रयास"],
  offline: ["Unavailable after retry", "दूसरे प्रयास के बाद भी उपलब्ध नहीं"],
  found: ["Listing found", "जानकारी मिली"],
  choose_doctor: ["Confirm doctor", "डॉक्टर की पुष्टि करें"],
  choose_service: ["Confirm service", "सेवा की पुष्टि करें"],
  unmatched: ["No match", "नाम नहीं मिला"],
  current: ["Current revision verified", "वर्तमान संस्करण सत्यापित"],
  verified: ["Record verified", "रिकॉर्ड सत्यापित"],
  none: ["No matching visit", "मुलाकात नहीं मिली"],
  waiting: ["Request sent", "अनुरोध भेजा गया"],
  not_required: ["No change requested", "कोई बदलाव नहीं हुआ"],
  answered: ["Answer ready", "जवाब तैयार है"],
  expired: ["Expired", "समय सीमा समाप्त"],
  missing: ["Source missing", "स्रोत नहीं मिला"],
  conflict: ["Conflicting records", "अलग-अलग जानकारी मिली"],
  unapproved: ["Unapproved content", "अस्वीकृत जानकारी"],
};

export function Activity({
  task,
  back,
  resume,
  expire,
}: {
  task?: string;
  back: () => void;
  resume: (id: string) => void;
  expire: () => void;
}) {
  const { t, time } = useLocale();
  const [tasks, setTasks] = useState<HistoryRow[]>();
  const [events, setEvents] = useState<EventRow[]>();
  const [error, setError] = useState(false);
  useEffect(() => {
    let valid = true;
    const get = task
      ? api<EventRow[]>("voice/tasks/" + task + "/trace").then((entries) => {
          if (valid) setEvents(entries);
        })
      : api<HistoryRow[]>("voice/tasks").then((entries) => {
          if (valid) setTasks(entries);
        });
    get.catch((e) => {
      if (valid) {
        if (e.message === "signed_out") expire();
        else setError(true);
      }
    });
    return () => {
      valid = false;
    };
  }, [task]);
  return (
    <section className="taskPage">
      <button className="lightLink" onClick={back} autoFocus>
        <ArrowLeft size={17} />
        {t("Back to conversation", "बातचीत पर वापस")}
      </button>
      <h3>
        {task
          ? t("How Medivo checked", "मेडिवो ने कैसे जाँच की")
          : t("Recent requests", "हाल के अनुरोध")}
      </h3>
      <p>
        {task
          ? t(
              "Steps for this request only. Most recent first.",
              "केवल इस अनुरोध के चरण। सबसे नया पहले।",
            )
          : t(
              "Resume a request within 30 minutes of your last message.",
              "अपने आखिरी संदेश के 30 मिनट के अंदर अनुरोध फिर खोलें।",
            )}
      </p>
      {error ? (
        <p role="alert">
          {t(
            "Couldn’t load this. Please reopen the assistant.",
            "जानकारी नहीं मिली। सहायक फिर खोलें।",
          )}
        </p>
      ) : !tasks && !events ? (
        <Busy />
      ) : null}
      {tasks?.length === 0 && (
        <p>
          {t(
            "Your next request will appear here.",
            "आपका अगला अनुरोध यहाँ दिखेगा।",
          )}
        </p>
      )}
      {tasks?.map((v) => (
        <button key={v.id} className="taskChoice" onClick={() => resume(v.id)}>
          <div>
            <strong>
              {t(
                ...(goals[v.intent] ||
                  (["Staff review", "स्टाफ़ समीक्षा"] as Pair)),
              )}
            </strong>
            {serviceNames[v.service] && (
              <span> · {t(...serviceNames[v.service])}</span>
            )}
            <small>
              {time(v.updated)} IST {v.active && t(" · Current", " · वर्तमान")}
            </small>
          </div>
          <ChevronRight size={19} />
        </button>
      ))}
      {events?.map((r) => (
        <section key={r.version} className="eventGroup">
          <h4>
            {t("Turn", "चरण")} {r.version}
          </h4>
          <ol>
            {r.events.map(([tool, result], i) => (
              <li key={i}>
                <i>
                  <Check size={13} />
                </i>
                <b>{t(...toolLabel[tool])}</b>
                <span>
                  {outcomes[result] ? t(...outcomes[result]) : result}
                </span>
              </li>
            ))}
          </ol>
        </section>
      ))}
    </section>
  );
}

export function Clinic({
  answer,
  mode,
  ask,
  disabled,
}: {
  answer: Answer;
  mode: string;
  ask: (text: string) => void;
  disabled: boolean;
}) {
  const { t, time, date } = useLocale();
  const { guide, rows = [], visits = [], kind } = answer;
  const primary = rows[0];
  const alt = mode === "en" ? 0 : 1;
  const phrase = (en: string, hi: string, mix: string) =>
    mode === "mix" ? mix : mode === "hi" ? hi : en;
  const action = (r: Row) =>
    ask(
      phrase(
        "What should I bring for my " + r.name[0] + "?",
        r.name[1] + " के लिए क्या लेकर आऊँ?",
        r.name[0] + " ke liye kya laana hai?",
      ),
    );
  const choose = (r: Row) =>
    ask(
      phrase(
        "Find " + r.name[0],
        r.name[1] + " कहाँ है?",
        r.name[0] + " kahan hai?",
      ),
    );
  const selectDoctor = kind === "choose_doctor";
  const showGuide = kind === "choose_service";
  const choices = rows.length > 1;
  return (
    <aside className="notes clinicResult" aria-live="polite">
      <div className="resultTag">
        {guide ? (
          <BookOpenCheck />
        ) : kind === "visits" ? (
          <CalendarCheck2 />
        ) : (
          <Building2 />
        )}
        {guide
          ? t("Visit guide", "मुलाकात निर्देश")
          : kind === "visits"
            ? t("Your visits", "आपकी मुलाकातें")
            : t("Clinic directory", "क्लिनिक सूची")}
      </div>
      {primary && (
        <>
          <h3>
            {guide
              ? primary.name[alt]
              : new Set(rows.map((v) => v.clinic[0])).size > 1
                ? t("Clinics in Jaipur", "जयपुर के क्लिनिक")
                : primary.clinic[alt]}
          </h3>
          {new Set(rows.map((v) => v.clinic[0])).size === 1 && (
            <div className="clinicLocation">
              <MapPin size={16} />
              <span>
                {guide ? primary.clinic[alt] + " · " : ""}
                {primary.area[alt]}
              </span>
            </div>
          )}
        </>
      )}
      {guide && primary && (
        <>
          <div className="wayfinding">
            <div>
              <Milestone size={22} />
              <small>{t("Check in", "पंजीकरण")}</small>
              <strong>
                {t("Desk", "डेस्क")} {guide.desk}
              </strong>
            </div>
            <ArrowRight size={18} />
            <div>
              <Building2 size={21} />
              <small>{t("Visit", "मुलाकात")}</small>
              <strong>
                {t("Room", "कमरा")} {primary.room}
              </strong>
            </div>
          </div>
          <div className="bring">
            <FileText size={20} />
            {guide.bring[mode === "mix" ? 2 : alt]}
          </div>
        </>
      )}
      {!guide &&
        rows.map((r) => (
          <div className="clinicRow" key={r.service}>
            <button
              disabled={disabled}
              className="clinicPick"
              onClick={() =>
                selectDoctor
                  ? ask(Object.values(r.providers)[0][alt])
                  : showGuide || !choices
                    ? action(r)
                    : choose(r)
              }
            >
              <span>
                <strong>
                  {selectDoctor
                    ? Object.values(r.providers)[0][alt]
                    : r.name[alt]}
                </strong>
                <small>
                  {r.department[alt]} · {t("Room", "कमरा")} {r.room}
                </small>
              </span>
              <ChevronRight size={18} />
            </button>
            {!selectDoctor &&
              Object.values(r.providers).map((d) => (
                <button
                  disabled={disabled}
                  className="doctor"
                  key={d[0]}
                  onClick={() => ask(d[alt])}
                >
                  <Stethoscope size={15} />
                  {d[alt]}
                </button>
              ))}
          </div>
        ))}
      {kind === "unmatched" && (
        <div className="noListing">
          <h3>{t("No listing found", "नाम नहीं मिला")}</h3>
          <button
            className="lightLink"
            disabled={disabled}
            onClick={() =>
              ask(
                phrase(
                  "Show all clinics",
                  "सभी क्लिनिक दिखाइए",
                  "Saare clinics dikhao",
                ),
              )
            }
          >
            {t("Show all clinics", "सभी क्लिनिक देखें")} <ArrowRight size={16} />
          </button>
        </div>
      )}
      {visits.map((v) => (
        <div className="linkedVisit" key={v.starts}>
          <div>
            <CalendarCheck2 size={17} />
            {v.state === "confirmed"
              ? t("Confirmed visit", "तय मुलाकात")
              : t("Past visit", "पिछली मुलाकात")}
          </div>
          <strong>
            {date(v.starts, {
              day: "numeric",
              month: "short",
              year: "numeric",
            })}{" "}
            · {time(v.starts)} IST
          </strong>
          <small>
            {serviceNames[v.service][alt]} · {t("Room", "कमरा")} {v.room}
          </small>
          {v.state === "confirmed" && !guide && (
            <button
              disabled={disabled}
              className="lightLink"
              onClick={() =>
                ask(
                  phrase(
                    "What should I bring for my " +
                      serviceNames[v.service][0] +
                      "?",
                    serviceNames[v.service][1] + " के लिए क्या लाना है?",
                    serviceNames[v.service][0] + " ke liye kya laana hai?",
                  ),
                )
              }
            >
              {t("Visit guide", "मुलाकात निर्देश")}
              <CornerDownRight size={15} />
            </button>
          )}
        </div>
      ))}
      {answer.visits && visits.length === 0 && (
        <p className="noMatch">
          {t(
            "No matching visit in your records.",
            "आपके रिकॉर्ड में ऐसी मुलाकात नहीं मिली।",
          )}
        </p>
      )}
      {primary && !guide && !choices && (
        <button
          disabled={disabled}
          onClick={() => action(primary)}
          className="getGuide"
        >
          <BookOpenCheck size={17} />
          {t("Get visit instructions", "मुलाकात निर्देश देखें")}
        </button>
      )}
      {primary && (
        <div className="citation">
          <ShieldCheck size={16} />
          <div>
            {guide
              ? guide.source[alt]
              : t("Jaipur clinic directory", "जयपुर क्लिनिक सूची")}{" "}
            · {t("Rev.", "संस्करण")} {guide ? guide.revision : primary.revision}
            {!guide && (
              <small>
                {t(
                  "Directory listings only. Availability is unverified.",
                  "केवल सूची। उपलब्धता की पुष्टि नहीं हुई है।",
                )}
              </small>
            )}
          </div>
        </div>
      )}
    </aside>
  );
}
