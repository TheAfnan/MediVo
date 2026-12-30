import { useState, useRef } from "react";
import {
  AudioLines,
  ArrowRight,
  Bookmark,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronRight,
  CirclePlus,
  Eye,
  HeartPulse,
  Hospital,
  LocateFixed,
  MapPin,
  Phone,
  Search,
  SlidersHorizontal,
  Stethoscope,
  X,
  Scale,
  Building2,
  Baby,
  Ear,
  BadgeCheck,
  Bone,
} from "lucide-react";
import { Comparison, DeviceNote, Save, useCare, VisitPlan } from "./CareKit";
import { Busy, Modal, useLocale } from "./shared";
import { local, type Facility } from "./Hospitals";
import "./care.css";
import { NearPanel, Directions } from "./MapCare";

export type Section = "find" | "saved" | "plans" | "demo";
export function CareNav({
  tab,
  go,
}: {
  tab: Section;
  go: (next: Section) => void;
}) {
  const { t } = useLocale(),
    { saved, plans } = useCare();
  return (
    <nav className="careNav" aria-label={t("Patient navigation", "मुख्य मेन्यू")}>
      {(
        [
          ["find", t("Find care", "अस्पताल"), Search, 0],
          ["saved", t("Saved", "सहेजे गए"), Bookmark, saved.length],
          ["plans", t("Visit plans", "मेरी योजनाएँ"), CalendarDays, plans.length],
          ["demo", t("Demo clinic", "डेमो क्लिनिक"), Stethoscope, 0],
        ] as const
      ).map(([id, title, Icon, count]) => (
        <button
          type="button"
          key={id}
          data-tab={id}
          aria-current={tab === id ? "page" : undefined}
          onClick={() => go(id)}
        >
          <Icon size={17} />
          {title}
          {count > 0 && <span>{count}</span>}
        </button>
      ))}
    </nav>
  );
}
const kinds = [
  ["Eye care", Eye],
  ["Cardiology", HeartPulse],
  ["Dental care", Stethoscope],
  ["Orthopaedics", Bone],
  ["Paediatrics", Baby],
  ["ENT", Ear],
] as const;
const priority = [
  "lko-kgmu",
  "lko-rml",
  "lko-sgpgi",
  "lko-aliganj",
  "lko-sam",
  "lko-medanta",
];
const clean = (s: string) =>
  s
    .toLowerCase()
    .normalize("NFC")
    .replace(/[^\p{L}\p{N}\p{M}]+/gu, " ")
    .trim();
const terms: Record<string, string> = {
  "Dental care": "dentist teeth दांत दाँत dental",
  Cardiology: "heart dil दिल हार्ट",
  Orthopaedics: "bone हड्डी",
  ENT: "ear nose throat ईएनटी",
  Paediatrics: "child children paediatric pediatric बच्चों",
  Dermatology: "skin त्वचा",
  "Eye care": "eyes आंख आँख netra aankh नेत्र eye",
};
function matches(f: Facility, search: string) {
  const words = clean(search).split(" ");
  const departments = [f.care, ...(f.services || [])];
  const corpus = clean(
    [
      f.name,
      f.hindi,
      f.address,
      f.city,
      local[f.city],
      ...(f.area || []),
      ...departments.flatMap((c) => [c, terms[c], local[c]]),
      f.exam
        ? "test checkup eyesight refraction chashma जांच जाँच टेस्ट आई चश्मा vision"
        : "",
      f.public ? "government sarkari govt सरकारी" : "",
      f.id === "lko-kgmu" ? "king george medical university" : "",
      f.id === "lko-rml" ? "lohia rmlims" : "",
      f.id,
    ].join(" "),
  );
  return words.every((word) => corpus.includes(word));
}
export function CareHome({
  tab,
  go,
  show,
  talk,
}: {
  tab: Section;
  go: (n: Section) => void;
  show: (id?: string) => void;
  talk: () => void;
}) {
  const { t, lang, date } = useLocale(),
    { loading, failed, catalog, online, saved, plans, retry, geo } = useCare();
  const [city, setCity] = useState("Lucknow"),
    [q, search] = useState(""),
    [kind, choose] = useState("");
  const [area, where] = useState(""),
    [sector, source] = useState(""),
    [book, booking] = useState(false),
    [exam, examOnly] = useState(false);
  const [more, expand] = useState(false),
    [limit, display] = useState(8),
    [compare, select] = useState<string[]>([]),
    [dialog, view] = useState(false);
  const [near, enableNear] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  const hi = lang === "hi",
    translate = (x: string) => (hi ? local[x] || x : x);
  const cities = [...new Set(catalog.map((f) => f.city))].sort();
  const items = catalog.filter((f) => !city || f.city === city);
  const areas = [
    ...new Map(
      items.flatMap((f) =>
        f.area && f.area[0] !== city
          ? [[f.area[0], t(...f.area)] as const]
          : [],
      ),
    ),
  ].sort((a, b) => a[1].localeCompare(b[1]));
  const options = [
    ...new Set(items.flatMap((f) => [f.care, ...(f.services || [])])),
  ].sort();
  function reset() {
    where("");
    source("");
    booking(false);
    examOnly(false);
    choose("");
    search("");
    display(8);
  }
  function toggle(id: string) {
    select((prev) =>
      prev.includes(id)
        ? prev.filter((k) => k !== id)
        : prev.length < 3
          ? [...prev, id]
          : prev,
    );
  }
  function byId(ids: string[]) {
    return ids.flatMap((id) => catalog.find((f) => f.id === id) || []);
  }
  function rank(f: Facility) {
    const n = priority.indexOf(f.id);
    return n === -1 ? priority.length : n;
  }
  const results =
    tab === "saved"
      ? byId(saved)
      : tab === "plans"
        ? byId(plans.map((p) => p.id))
        : items
            .filter(
              (f) =>
                (!area ||
                  f.area?.[0] === area ||
                  (area === "Gomti Nagar" &&
                    f.area?.[0] === "Gomti Nagar Extension")) &&
                (!sector ||
                  (sector === "gov"
                    ? f.public
                    : sector === "network"
                      ? f.directory
                      : f.public === false && !f.directory)) &&
                (!kind || f.care === kind || f.services?.includes(kind)) &&
                (!book || online.includes(f.id)) &&
                (!exam || f.exam) &&
                (!q || matches(f, q)),
            )
            .sort((a, b) => rank(a) - rank(b));
  const filters = [area, kind, sector, book, exam].filter(Boolean).length;
  function clear() {
    reset();
    if (tab !== "find") go("find");
  }
  function startNear() {
    enableNear(true);
    void geo.locate();
  }
  const controls = (
    <div className="careFilters">
      <div className="spread">
        <h3>
          <SlidersHorizontal size={18} />
          {t("Filters", "फ़िल्टर")}
        </h3>
        <button onClick={reset}>{t("Reset", "हटाएँ")}</button>
      </div>
      {areas.length > 0 && city && (
        <label>
          {t("Locality", "इलाका")}
          <select
            value={area}
            onChange={(e) => {
              where(e.target.value);
              display(8);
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
      <label>
        {t("Speciality", "विभाग")}
        <select
          value={kind}
          onChange={(e) => {
            choose(e.target.value);
            examOnly(false);
            display(8);
          }}
        >
          <option value="">{t("All specialities", "सभी विभाग")}</option>
          {options.map((c) => (
            <option key={c} value={c}>
              {translate(c)}
            </option>
          ))}
        </select>
      </label>
      {city === "Lucknow" && (
        <label>
          {t("Hospital type", "अस्पताल का प्रकार")}
          <select
            value={sector}
            onChange={(e) => {
              source(e.target.value);
              display(8);
            }}
          >
            <option value="">{t("All listings", "सभी अस्पताल")}</option>
            <option value="gov">{t("Government", "सरकारी")}</option>
            <option value="pvt">{t("Private providers", "निजी")}</option>
            <option value="network">
              {t("Insurer directory", "बीमा सूची")}
            </option>
          </select>
        </label>
      )}
      <label className="careTick">
        <input
          type="checkbox"
          checked={book}
          onChange={(e) => booking(e.target.checked)}
        />
        {t("Booking link available", "बुकिंग लिंक वाले")}
      </label>
      {items.some((f) => f.exam) && (
        <label className="careTick">
          <input
            type="checkbox"
            checked={exam}
            onChange={(e) => {
              examOnly(e.target.checked);
              if (e.target.checked) choose("Eye care");
            }}
          />
          {t("Confirmed eye tests", "पुष्ट नेत्र जाँच")}
        </label>
      )}
    </div>
  );
  return (
    <div className="careHome">
      {tab === "find" ? (
        <>
          <section className="careHero">
            <div className="heroCopy">
              <h1>
                {near ? (
                  t("Find care nearby", "आसपास अस्पताल खोजें")
                ) : (
                  <>
                    {" "}
                    {t("Find care in", "अस्पताल खोजें")}{" "}
                    <span className="careCity">
                      {city ? translate(city) : t("India", "भारत")}
                      <ChevronDown size={24} />
                      <select
                        value={city}
                        aria-label={t("Choose city", "शहर चुनें")}
                        onChange={(e) => {
                          reset();
                          setCity(e.target.value);
                        }}
                      >
                        <option value="">{t("All cities", "सभी शहर")}</option>
                        {(cities.length ? cities : [city]).map((s) => (
                          <option key={s} value={s}>
                            {translate(s)}
                          </option>
                        ))}
                      </select>
                    </span>
                  </>
                )}
              </h1>
              <button
                className="nearLaunch"
                aria-pressed={near}
                type="button"
                onClick={() => {
                  if (near) {
                    geo.clear();
                    enableNear(false);
                  } else startNear();
                }}
              >
                <LocateFixed size={18} />
                {near
                  ? t("Search by city", "शहर से खोजें")
                  : t("Near me", "मेरे आसपास")}
              </button>
              {near ? (
                <p className="nearExplain">
                  {t(
                    "OpenStreetMap uses your map area. Your location isn’t saved.",
                    "OpenStreetMap को आपका इलाका मिलता है। लोकेशन सहेजी नहीं जाती।",
                  )}
                </p>
              ) : (
                <form
                  className="careSearch"
                  role="search"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (
                      /^(near ?me|nearby|hospitals? near me|nearest hospitals?|मेरे आसपास|मेरे पास|mere aas ?paas)$/i.test(
                        q.trim(),
                      )
                    ) {
                      search("");
                      startNear();
                      return;
                    }
                    list.current?.scrollIntoView({ block: "start" });
                    list.current?.focus({ preventScroll: true });
                  }}
                >
                  <Search size={21} />
                  <input
                    type="search"
                    aria-label={t(
                      "Search hospitals and services",
                      "अस्पताल या सेवा खोजें",
                    )}
                    placeholder={t(
                      "Hospital, area or care",
                      "अस्पताल, विभाग या इलाका",
                    )}
                    value={q}
                    onChange={(e) => {
                      search(e.target.value);
                      display(8);
                    }}
                  />
                  <button aria-label={t("Show results", "नतीजे देखें")}>
                    <ArrowRight size={21} />
                  </button>
                </form>
              )}
              <div className="careVoice">
                <button className="voiceLaunch" onClick={talk}>
                  <AudioLines size={22} />
                  {t("Talk to Medivo", "मेडिवो से बात करें")}
                </button>
                <span>
                  {t("Hindi, English or Hinglish", "हिन्दी, अंग्रेज़ी या हिंग्लिश")}
                </span>
              </div>
            </div>
          </section>
          {!near && (
            <div
              className="careKinds"
              aria-label={t("Browse by speciality", "विभाग चुनें")}
            >
              {kinds
                .filter(([c]) => loading || options.includes(c))
                .map(([c, Icon]) => (
                  <button
                    key={c}
                    aria-pressed={c === kind}
                    onClick={() => {
                      choose(kind === c ? "" : c);
                      examOnly(false);
                      display(8);
                    }}
                  >
                    <Icon size={19} />
                    {translate(c)}
                  </button>
                ))}
              <button className="facilityLaunch" onClick={() => show()}>
                <Hospital size={18} />
                {t("All hospitals", "सभी अस्पताल")}
                <ChevronRight size={15} />
              </button>
            </div>
          )}
        </>
      ) : (
        <div className="collectionTitle">
          <div>
            <h1>
              {tab === "saved"
                ? t("Saved hospitals", "सहेजे गए अस्पताल")
                : t("Visit plans", "मुलाकात की योजनाएँ")}
            </h1>
            <DeviceNote />
          </div>
          <button className="carePrimary" onClick={clear}>
            <CirclePlus size={18} />
            {t("Find care", "अस्पताल खोजें")}
          </button>
        </div>
      )}
      <div className="careResults" ref={list} tabIndex={-1}>
        {tab === "find" && near ? (
          <NearPanel
            close={() => enableNear(false)}
            show={show}
            initial={{
              care: kind || (/eye|आँख|आंख/i.test(q) ? "Eye care" : ""),
              guide: exam || /eye test|नेत्र जाँच/i.test(q) ? "exam" : "",
              sector:
                sector === "gov" ? "public" : sector === "pvt" ? "private" : "",
            }}
          />
        ) : loading ? (
          <Busy />
        ) : failed ? (
          <div className="noCare" role="alert">
            {t("The directory didn’t load.", "सूची लोड नहीं हुई।")}
            <button className="carePrimary" onClick={retry}>
              {t("Retry", "फिर कोशिश करें")}
            </button>
          </div>
        ) : (
          <>
            {tab === "find" && (
              <div className="careHeading">
                <h2 aria-live="polite">
                  {t("Hospitals & clinics", "अस्पताल और क्लिनिक")}{" "}
                  <span>{results.length}</span>
                </h2>
                <button
                  className="openFilters"
                  aria-expanded={more}
                  onClick={() => expand(!more)}
                >
                  <SlidersHorizontal size={16} />
                  {t("Filters", "फ़िल्टर")}
                  {filters ? " · " + filters : ""}
                </button>
                <span className="careEvidence">
                  <BadgeCheck size={17} />
                  {t(
                    "Sources listed for every hospital",
                    "हर अस्पताल का स्रोत दिया गया है",
                  )}
                </span>
              </div>
            )}
            <div className={tab === "find" ? "careGrid" : "collectionGrid"}>
              {tab === "find" && (
                <aside className={more ? "filterRail expanded" : "filterRail"}>
                  {controls}
                  <p>
                    {t(
                      "Confirm services and registration times with the hospital before travelling.",
                      "यात्रा से पहले सेवाओं और पंजीकरण समय की पुष्टि करें।",
                    )}
                  </p>
                </aside>
              )}
              <div>
                {!results.length && (
                  <div className="noCare">
                    {tab === "plans" ? (
                      <CalendarDays />
                    ) : tab === "saved" ? (
                      <Bookmark />
                    ) : (
                      <Search />
                    )}
                    <h3>
                      {tab === "plans"
                        ? t("No visits planned", "अभी कोई योजना नहीं है")
                        : tab === "saved"
                          ? t(
                              "No saved hospitals yet",
                              "अभी कोई अस्पताल नहीं सहेजा",
                            )
                          : t("No matching hospitals", "कोई मिलान नहीं मिला")}
                    </h3>
                    <p>
                      {tab === "plans"
                        ? t(
                            "Open a hospital and choose Plan visit to set an arrival time.",
                            "अस्पताल खोलें और योजना बनाएँ चुनें।",
                          )
                        : tab === "saved"
                          ? t(
                              "Use the bookmark on a hospital to keep it here.",
                              "अस्पताल को यहाँ रखने के लिए बुकमार्क दबाएँ।",
                            )
                          : t(
                              "Try a different area or speciality.",
                              "दूसरा इलाका या विभाग चुनें।",
                            )}
                    </p>
                    <button className="carePrimary" onClick={clear}>
                      {tab === "find"
                        ? t("Clear filters", "फ़िल्टर हटाएँ")
                        : t("Find a hospital", "अस्पताल खोजें")}
                    </button>
                  </div>
                )}
                <div className="careRows">
                  {results
                    .slice(0, tab === "find" ? limit : results.length)
                    .map((f) => {
                      const name = hi ? f.hindi : f.name,
                        chosen = compare.includes(f.id);
                      const group = f.public
                        ? t("Government", "सरकारी")
                        : f.directory
                          ? t("Insurer directory", "बीमा सूची")
                          : f.area && !f.scope
                            ? t("Private", "निजी")
                            : t("Hospital listing", "अस्पताल सूची");
                      const contact = f.phone.replaceAll(" ", "");
                      return (
                        <article key={f.id} className="careRow" data-id={f.id}>
                          <div
                            className={
                              "careSymbol " +
                              (f.public
                                ? "public"
                                : f.care === "Eye care"
                                  ? "eye"
                                  : "private")
                            }
                          >
                            {f.care === "Eye care" ? (
                              <Eye />
                            ) : f.public ? (
                              <Building2 />
                            ) : (
                              <Hospital />
                            )}
                          </div>
                          <div className="careInfo">
                            <div className="rowTitle">
                              <button onClick={() => show(f.id)}>{name}</button>
                              <Save f={f} compact />
                            </div>
                            <div className="careMeta">
                              <MapPin size={15} />
                              {f.area && f.area[0] !== f.city
                                ? t(...f.area) + ", "
                                : ""}
                              {translate(f.city)}
                              <b>·</b>
                              {group}
                            </div>
                            <div className="careFact">
                              {f.exam ? (
                                <>
                                  <Check size={16} />
                                  {t("Eye tests listed", "नेत्र जाँच उपलब्ध")}
                                </>
                              ) : null}
                              {(tab === "find" && kind && kind !== f.care
                                ? [kind, f.care]
                                : f.exam
                                  ? [f.care]
                                  : [f.care, ...(f.services || [])].slice(0, 3)
                              ).map((c) => (
                                <span key={c}>{translate(c)}</span>
                              ))}
                            </div>
                            {tab === "find" && saved.includes(f.id) && (
                              <DeviceNote />
                            )}
                            {tab === "plans" && <VisitPlan f={f} />}
                            <div className="careLinks">
                              <label>
                                <input
                                  type="checkbox"
                                  checked={chosen}
                                  disabled={compare.length === 3 && !chosen}
                                  onChange={() => toggle(f.id)}
                                  aria-label={t("Compare ", "तुलना ") + name}
                                />
                                {t("Compare", "तुलना")}
                              </label>
                              {contact && (
                                <a className="careLink" href={"tel:" + contact}>
                                  <Phone size={15} />
                                  {t("Call", "कॉल")}
                                </a>
                              )}
                              <Directions f={f} />
                              <button
                                className="viewCare"
                                onClick={() => show(f.id)}
                              >
                                {t("View details", "विवरण")}
                                <ChevronRight size={16} />
                              </button>
                            </div>
                          </div>
                        </article>
                      );
                    })}
                </div>
                {tab === "find" && results.length > limit && (
                  <button
                    className="loadCare"
                    onClick={() => display((n) => n + 10)}
                  >
                    {t("Show more", "और दिखाएँ")}
                    <ChevronDown size={16} />
                  </button>
                )}
                {results.length > 0 && (
                  <small className="deviceNote">
                    {results.every(
                      (item) => item.checked === results[0].checked,
                    ) && (
                      <>
                        {t("Source check", "स्रोत जाँच")} ·{" "}
                        {date(results[0].checked + "T10:00:00+05:30", {
                          day: "numeric",
                          month: "short",
                          year: "numeric",
                        })}
                        .{" "}
                      </>
                    )}
                    {t(
                      "See each listing for its sources.",
                      "स्रोत के लिए विवरण खोलें।",
                    )}
                  </small>
                )}
              </div>
            </div>
          </>
        )}
      </div>
      {compare.length > 0 && (
        <div className="compareDock">
          <span>
            {compare.length}/3 {t("selected", "चुने गए")}
          </span>
          <button disabled={compare.length < 2} onClick={() => view(true)}>
            <Scale size={17} />
            {t("Compare", "तुलना")}
          </button>
          <button
            onClick={() => select([])}
            aria-label={t("Clear comparison", "तुलना हटाएँ")}
          >
            <X size={18} />
          </button>
        </div>
      )}
      {dialog && (
        <Modal
          title={t("Compare hospitals", "अस्पतालों की तुलना")}
          close={() => view(false)}
        >
          <Comparison
            rows={byId(compare)}
            open={(id) => {
              view(false);
              show(id);
            }}
            remove={(id) => {
              if (compare.length <= 2) view(false);
              toggle(id);
            }}
          />
        </Modal>
      )}
    </div>
  );
}
