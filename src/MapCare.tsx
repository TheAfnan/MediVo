import {
  useImperativeHandle,
  type Ref,
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  ArrowUpRight,
  Car,
  LocateFixed,
  Map as MapIcon,
  MapPin,
  Navigation2,
  RefreshCw,
  X,
} from "lucide-react";
import { Busy, Modal, useLocale } from "./shared";
import type { Facility, HospitalAnswer } from "./Hospitals";
import { useCare } from "./CareKit";
import {
  ranked,
  road,
  pin,
  osmUrl,
  external,
  distance,
  lengthLabel,
  type Hit,
  type Point,
  type Place,
  type Road,
  type Filters,
} from "./geo";
import { getPoint, type PositionState } from "./position";
import "./maps.css";
export type VoiceDrive = () => Promise<void>;
// A plain "directions" only selects a pin. Sharing the origin needs a
// separate, explicit instruction for the destination currently shown.
export function shareForRoute(words: string) {
  return /^(?:share (?:my )?location for (?:the )?(?:route|directions)|(?:meri )?location share kar ?ke (?:route|ra+sta) dikhao|(?:मेरी )?लोकेशन शेयर कर ?के (?:रूट|रास्ता) दिखाओ)$/iu.test(
    words
      .toLowerCase()
      .trim()
      .replace(/[।.!?]+$/u, "")
      .replace(/\s+/g, " "),
  );
}
const StreetMap = lazy(() => import("./StreetMap"));
function label(p: Place, hi: boolean) {
  return hi ? p.hindi : p.name;
}
const target = { target: "_blank", rel: "noopener noreferrer" };
const failureText = {
  denied: [
    "Location permission is off. Allow location in your browser’s site settings or search by city.",
    "लोकेशन बंद है। ब्राउज़र की साइट सेटिंग में अनुमति दें या शहर से खोजें।",
  ],
  timeout: [
    "Location timed out. Try again outdoors or search by city.",
    "लोकेशन मिलने में देर हुई। फिर कोशिश करें या शहर से खोजें।",
  ],
  unavailable: [
    "Couldn’t locate you. Turn on location services or search by city.",
    "लोकेशन नहीं मिली। लोकेशन चालू करें या शहर से खोजें।",
  ],
  idle: [
    "Use location to see hospitals around you.",
    "आसपास के अस्पताल देखने के लिए लोकेशन चालू करें।",
  ],
  locating: ["Waiting for your location…", "आपकी लोकेशन मिल रही है…"],
  searching: ["Checking nearby hospitals…", "नज़दीकी अस्पताल खोज रहे हैं…"],
};
export function nearbySpeech(
  state: PositionState,
  a: HospitalAnswer,
  lang: string,
) {
  const hi = lang !== "en",
    mix = lang === "mix";
  if (state.status !== "ready") return failureText[state.status][Number(hi)];
  const p = ranked(state.data, a.catalog, a)[a.pick ?? 0];
  if (!p)
    return hi
      ? "इस दूरी पर यह विकल्प नहीं मिला।"
      : "I couldn't find that option within ten kilometres.";
  const d =
    p.km < 1
      ? Math.max(1, Math.round(p.km * 1000)) + (hi ? " मीटर" : " metres")
      : p.km.toFixed(1) + (hi ? " किलोमीटर" : " kilometres");
  const name = label(p, hi);
  if (mix)
    return (
      name + " की स्ट्रेट लाइन डिस्टेंस करीब " + d + " है। रूट के लिए डायरेक्शन्स पर टैप करें।"
    );
  return hi
    ? name + " की सीधी दूरी लगभग " + d + " है। रास्ता देखने के लिए दिशा दबाएँ।"
    : name +
        " is about " +
        d +
        " away in a straight line. Tap Directions for the route.";
}
function MapView({
  places,
  active,
  choose,
  origin,
  voiceDrive,
  leave,
}: {
  places: Place[];
  active: Place;
  choose: (id: string) => void;
  origin?: Point;
  voiceDrive?: Ref<VoiceDrive>;
  leave?: () => void;
}) {
  const { t, lang } = useLocale(),
    hi = lang === "hi";
  const [route, setRoad] = useState<Road>();
  const [start, setStart] = useState(origin);
  const [busy, setBusy] = useState(false);
  const [failure, fail] = useState("");
  const ctrl = useRef<AbortController | null>(null);
  useEffect(() => () => ctrl.current?.abort(), []);
  async function drive() {
    const request = (ctrl.current = new AbortController());
    setBusy(true);
    fail("");
    let timer: number | undefined;
    try {
      const from = start ?? (await getPoint()).origin;
      if (request.signal.aborted || document.hidden) return;
      setStart(from);
      const timeout = new AbortController();
      request.signal.addEventListener("abort", () => timeout.abort(), {
        once: true,
      });
      timer = window.setTimeout(() => timeout.abort(), 12000);
      const result = await road(from, active.point, timeout.signal);
      if (!request.signal.aborted) setRoad(result);
    } catch (e) {
      if (request.signal.aborted) return;
      fail(
        e === "denied" || e === "timeout" || e === "unavailable"
          ? failureText[e][Number(hi)]
          : t(
              "No road route available here. Try Directions.",
              "सड़क का रास्ता नहीं मिला। दिशा बटन आज़माएँ।",
            ),
      );
    } finally {
      window.clearTimeout(timer);
      if (!request.signal.aborted) setBusy(false);
    }
  }
  useImperativeHandle(voiceDrive, () => async () => {
    if (!busy && !route && start) await drive();
  });
  const dest = external(active);
  return (
    <div className="geoView">
      <Suspense fallback={<Busy />}>
        <StreetMap
          places={places}
          origin={start}
          selected={active.id}
          choose={choose}
          route={route}
        />
      </Suspense>
      <div className="geoInfo">
        <div className="geoName">
          <MapPin size={17} />
          <strong>{label(active, hi)}</strong>
        </div>
        {active.address && <p>{active.address}</p>}
        {start && (
          <div className="geoMeasure">
            <span>
              {lengthLabel(distance(start, active.point), hi)} ·{" "}
              {t("straight line", "सीधी दूरी")}
            </span>
            {route && (
              <strong role="status">
                <Car size={16} />
                {lengthLabel(route.km, hi)} · ≈ {route.minutes}{" "}
                {t("min by car", "मिनट कार से")}
              </strong>
            )}
          </div>
        )}
        <div className="geoActions">
          <button
            type="button"
            className="geoPrimary"
            disabled={busy}
            onClick={() => (route ? setRoad(undefined) : void drive())}
          >
            <Car size={16} />
            {busy
              ? t("Finding route…", "रास्ता खोज रहे हैं…")
              : route
                ? t("Hide route", "रास्ता हटाएँ")
                : t("Show driving route", "कार का रास्ता")}
          </button>
          <a href={dest} {...target} onClick={leave}>
            <Navigation2 size={16} />
            {t("Directions", "दिशा")}
          </a>
        </div>
        {failure && <p role="alert">{failure}</p>}
        <small>
          {route
            ? t(
                "OSRM estimate without traffic. Confirm the entrance.",
                "OSRM अनुमान में ट्रैफ़िक शामिल नहीं है। प्रवेश द्वार जाँचें।",
              )
            : t(
                "Driving route shares your start and destination with OSM routing.",
                "कार का रास्ता देखने पर आपकी लोकेशन और पता OSM रूटिंग को भेजे जाते हैं।",
              )}
        </small>
        {voiceDrive && !route && (
          <small>
            {t(
              "Say “Share my location for directions” to show this drive.",
              "बोलें “लोकेशन शेयर करके रास्ता दिखाओ”।",
            )}
          </small>
        )}
        <div className="geoSources">
          <a {...target} href={osmUrl(active)}>
            OpenStreetMap <ArrowUpRight size={12} />
          </a>
          <a {...target} href={active.source}>
            {t("Pin source", "पिन का स्रोत")}
          </a>
          <a {...target} href="https://www.openstreetmap.org/fixthemap">
            {t("Fix the map", "सुधार सुझाएँ")}
          </a>
        </div>
      </div>
    </div>
  );
}
export function Directions({
  f,
  leave,
  initial = false,
}: {
  f: Facility;
  leave?: () => void;
  initial?: boolean;
}) {
  const { t } = useLocale();
  const { geo } = useCare();
  const [open, setOpen] = useState(initial);
  const p = pin(f);
  const origin =
    geo.state.status === "ready" ? geo.state.data.origin : undefined;
  return (
    <>
      <button
        type="button"
        className="careLink mapLaunch"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >
        <MapIcon size={16} />
        {t("Map", "नक्शा")}
      </button>
      <a
        href={external(f)}
        {...target}
        onClick={leave}
        className="careLink directionLink"
      >
        <Navigation2 size={16} />
        {t("Directions", "दिशा")}
      </a>
      {open && (
        <Modal
          title={t("Hospital map", "अस्पताल का नक्शा")}
          close={() => setOpen(false)}
        >
          <div className="geoDialog">
            {p ? (
              <MapView
                key={p.id + (origin?.join(",") || "")}
                places={[p]}
                active={p}
                choose={() => {}}
                origin={origin}
                leave={leave}
              />
            ) : (
              <div className="geoInfo">
                <div className="geoName">
                  <MapPin size={17} />
                  <strong>{f.name}</strong>
                </div>
                <p>{f.address}</p>
                <p>
                  {t(
                    "Exact pin unconfirmed. Check the branch address in the map results.",
                    "सटीक पिन की पुष्टि नहीं हुई। नक्शे में शाखा का पता ज़रूर जाँचें।",
                  )}
                </p>
                <div className="geoActions">
                  <a
                    className="geoPrimary"
                    {...target}
                    href={
                      "https://www.openstreetmap.org/search?query=" +
                      encodeURIComponent(
                        f.name.split(" · ")[0] + ", " + f.city + ", India",
                      )
                    }
                    onClick={leave}
                  >
                    OpenStreetMap <ArrowUpRight size={14} />
                  </a>
                  <a {...target} href={external(f, true)} onClick={leave}>
                    Google Maps <ArrowUpRight size={14} />
                  </a>
                </div>
              </div>
            )}
          </div>
        </Modal>
      )}
    </>
  );
}
const choices = [
  ["", "All hospitals", "सभी अस्पताल"],
  ["Eye care", "Eye care", "नेत्र रोग"],
  ["exam", "Listed eye tests", "पुष्ट नेत्र जाँच"],
  ["Dental care", "Dental care", "दाँत"],
  ["Cardiology", "Cardiology", "हृदय रोग"],
  ["Orthopaedics", "Orthopaedics", "हड्डी रोग"],
  ["Paediatrics", "Paediatrics", "बाल रोग"],
  ["ENT", "ENT", "कान नाक गला"],
  ["Women's health", "Women's health", "महिला स्वास्थ्य"],
  ["Dermatology", "Dermatology", "त्वचा रोग"],
  ["Cancer care", "Cancer care", "कैंसर"],
  ["Mental health", "Mental health", "मानसिक स्वास्थ्य"],
  ["Ayurveda", "Ayurveda", "आयुर्वेद"],
  ["Urology", "Urology", "मूत्र रोग"],
  ["Nephrology", "Nephrology", "गुर्दा रोग"],
  ["Multispeciality", "Multispeciality", "मल्टीस्पेशलिटी"],
];
export function NearPanel({
  close,
  show,
  initial = {},
  voice,
  voiceDrive,
  leave,
}: {
  close?: () => void;
  show: (id: string) => void;
  initial?: Filters;
  voice?: HospitalAnswer;
  voiceDrive?: Ref<VoiceDrive>;
  leave?: () => void;
}) {
  const { t, lang } = useLocale(),
    hi = lang === "hi";
  const { geo, catalog } = useCare(),
    { state } = geo;
  const [care, filter] = useState(
    initial.guide === "exam" ? "exam" : initial.care || "",
  );
  const [sector, setSector] = useState(initial.sector || "");
  const [radius, setRadius] = useState(10);
  const [choice, select] = useState<string>();
  const [limit, more] = useState(8);
  const top = useRef<HTMLDivElement>(null);
  const loading = state.status === "locating" || state.status === "searching";
  function reset() {
    select("");
    more(8);
  }
  const data = state.status === "ready" ? state.data : null;
  const hits = data
    ? ranked(
        data,
        voice?.catalog || catalog,
        {
          care: care === "exam" ? "Eye care" : care,
          guide: care === "exam" ? "exam" : "",
          sector,
        },
        radius,
      )
    : [];
  const rows = hits.slice(0, limit);
  const active = choice
    ? rows.find((h) => h.id === choice)
    : rows[choice === undefined ? (voice?.pick ?? 0) : 0];
  function selectHit(id: string) {
    select(id);
    if (top.current && top.current.getBoundingClientRect().y < 0)
      top.current.scrollIntoView({ block: "start" });
  }
  const summary = t(
    "Straight-line distances. Check services before travel.",
    "सीधी दूरी। जाने से पहले सेवाएँ जाँच लें।",
  );
  return (
    <section
      className={"geoPanel" + (voice ? " clinicResult geoVoice" : "")}
      aria-label={t("Nearby hospitals", "नज़दीकी अस्पताल")}
    >
      <div className="geoToolbar">
        <h2>
          <LocateFixed size={20} />
          {t("Near me", "मेरे आसपास")}
        </h2>
        <button
          disabled={loading}
          onClick={() => {
            reset();
            void geo.locate();
          }}
        >
          <RefreshCw size={15} />
          {data ? t("Refresh", "ताज़ा करें") : t("Use location", "लोकेशन दें")}
        </button>
        <button
          onClick={() => {
            geo.clear();
            close?.();
          }}
        >
          <X size={16} />
          {close ? t("Back to list", "सूची पर जाएँ") : t("Clear", "हटाएँ")}
        </button>
      </div>
      <p className="geoNote" role="status">
        {state.status === "ready" ? (
          <>
            {summary} {t("Location accuracy", "लोकेशन की सटीकता")} ±
            {lengthLabel(state.data.accuracy / 1000, hi)}.
            {state.data.accuracy > 1000 && (
              <b>
                {" "}
                {t(
                  "Approximate location. Try precise location for better results.",
                  "लोकेशन अनुमानित है। सटीक लोकेशन चालू करें।",
                )}
              </b>
            )}
            {state.data.partial && (
              <b>
                {" "}
                {t(
                  "Live map search is unavailable. Showing mapped directory entries only.",
                  "लाइव खोज उपलब्ध नहीं है। सिर्फ़ सूची के पिन दिख रहे हैं।",
                )}
              </b>
            )}
          </>
        ) : (
          failureText[state.status][Number(hi)]
        )}
      </p>
      {!data ? (
        <small>
          {t(
            "Your browser asks for permission. OpenStreetMap receives the map area. Your location isn’t saved.",
            "ब्राउज़र अनुमति माँगेगा। OpenStreetMap को नक्शे का इलाका मिलता है। लोकेशन सहेजी नहीं जाती।",
          )}
        </small>
      ) : (
        <>
          <div className="geoFilters">
            <select
              aria-label={t("Nearby care", "पास का विभाग")}
              value={care}
              onChange={(e) => {
                filter(e.target.value);
                reset();
              }}
            >
              {choices.map(([value, en, hn]) => (
                <option key={value} value={value}>
                  {t(en, hn)}
                </option>
              ))}
            </select>
            <select
              aria-label={t("Hospital ownership", "अस्पताल का प्रकार")}
              value={sector}
              onChange={(e) => {
                setSector(e.target.value);
                reset();
              }}
            >
              <option value="">{t("All types", "सभी प्रकार")}</option>
              <option value="public">{t("Government", "सरकारी")}</option>
              <option value="private">{t("Private", "निजी")}</option>
            </select>
            <div>
              {[2, 5, 10].map((r) => (
                <button
                  key={r}
                  aria-pressed={r === radius}
                  onClick={() => {
                    setRadius(r);
                    reset();
                  }}
                >
                  {r} {t("km", "किमी")}
                </button>
              ))}
            </div>
          </div>
          {!rows.length ? (
            <p className="geoEmpty">
              {t(
                "No matching mapped hospitals within",
                "इस दायरे में कोई मेल नहीं मिला ·",
              )}{" "}
              {radius}{" "}
              {t(
                "km. Try another filter or search by city.",
                "किमी। फ़िल्टर बदलें या शहर से खोजें।",
              )}
            </p>
          ) : (
            <div className="geoSplit">
              <div className="geoDetail" ref={top}>
                {active ? (
                  <MapView
                    key={active.id + data.at}
                    voiceDrive={voiceDrive}
                    places={rows}
                    active={active}
                    choose={selectHit}
                    origin={data.origin}
                    leave={leave}
                  />
                ) : (
                  <p>
                    {t(
                      "Choose an available hospital below.",
                      "नीचे उपलब्ध अस्पताल चुनें।",
                    )}
                  </p>
                )}
              </div>
              <div className="geoList">
                <div className="geoCount">
                  {hits.length}{" "}
                  {t("matches · Nearest first", "विकल्प · नज़दीकी पहले")}
                </div>
                {rows.map((p: Hit, i) => (
                  <article className="geoRow" data-id={p.id} key={p.id}>
                    <button
                      className="geoPick"
                      aria-pressed={p === active}
                      onClick={() => selectHit(p.id)}
                    >
                      <span>{i + 1}</span>
                      <strong>{label(p, hi)}</strong>
                      <b>{lengthLabel(p.km, hi)}</b>
                    </button>
                    <div className="geoRowActions">
                      {p.facility ? (
                        <button onClick={() => show(p.id)}>
                          {t("View details", "विवरण")}
                        </button>
                      ) : (
                        <a {...target} href={p.source}>
                          OpenStreetMap
                        </a>
                      )}
                      <a href={external(p)} {...target} onClick={leave}>
                        <Navigation2 size={14} />
                        {t("Directions", "दिशा")}
                      </a>
                    </div>
                  </article>
                ))}
                {hits.length > limit && (
                  <button className="loadCare" onClick={() => more(limit + 8)}>
                    {t("Show more", "और दिखाएँ")}
                  </button>
                )}
              </div>
            </div>
          )}
          <small>
            {t(
              "Medivo directory and community listings from",
              "मेडिवो की सूची और समुदाय की जानकारी ·",
            )}{" "}
            <a {...target} href="https://www.openstreetmap.org/copyright">
              © OpenStreetMap contributors
            </a>
            .{" "}
            {t(
              "Coverage varies. Only mapped branches are ranked.",
              "सभी जगहों की जानकारी उपलब्ध नहीं है। केवल पिन वाले अस्पतालों की दूरी दिखती है।",
            )}
          </small>
        </>
      )}
    </section>
  );
}
