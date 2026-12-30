// Static pins carry their individual source. OSM-derived records © OpenStreetMap contributors, ODbL.
import pins from "./hospitalPins.json";
import type { Facility } from "./Hospitals";
export type Point = [number, number];
export type Place = {
  id: string;
  point: Point;
  name: string;
  hindi: string;
  address: string;
  source: string;
  facility?: Facility;
  specialty?: string;
};
export type Hit = Place & { km: number };
export type Filters = { care?: string; guide?: string; sector?: string };
export type Located = {
  origin: Point;
  accuracy: number;
  items: Place[];
  partial: boolean;
  at: number;
};
export type Road = { path: Point[]; km: number; minutes: number };
const rad = Math.PI / 180;
export function valid([lat, lon]: Point) {
  return (
    Number.isFinite(lat) &&
    Number.isFinite(lon) &&
    Math.abs(lat) < 85 &&
    Math.abs(lon) <= 180
  );
}
export function distance([lat, lon]: Point, [y, x]: Point) {
  const h =
    Math.sin(((y - lat) * rad) / 2) ** 2 +
    Math.cos(lat * rad) *
      Math.cos(y * rad) *
      Math.sin(((x - lon) * rad) / 2) ** 2;
  return 12742.018 * Math.asin(Math.sqrt(Math.min(1, h)));
}
export function lengthLabel(km: number, hi = false) {
  return km < 1
    ? Math.max(1, Math.round(km * 1000)) + (hi ? " मी" : " m")
    : km.toFixed(1) + (hi ? " किमी" : " km");
}
export function pin(f: Facility): Place | undefined {
  const data = (pins as Record<string, (string | number)[]>)[f.id];
  if (!data) return;
  return {
    id: f.id,
    name: f.name,
    hindi: f.hindi,
    point: [Number(data[0]), Number(data[1])],
    source: String(data[2]),
    address: f.address,
    facility: f,
  };
}
export function external(f: Facility | Place, search = false) {
  const place = "point" in f ? f : pin(f);
  const destination = place
    ? place.point.join(",")
    : f.name + ", " + f.address + ", India";
  return (
    "https://www.google.com/maps/" +
    (search ? "search/?api=1&query=" : "dir/?api=1&destination=") +
    encodeURIComponent(destination)
  );
}
export function osmUrl(p: Place) {
  const [lat, lng] = p.point;
  return `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=17/${lat}/${lng}`;
}
const services: Record<string, RegExp> = {
  "Eye care": /\beye\b|ophthal|netra|नेत्र|आँख|आंख/i,
  "Dental care": /dentist|dental|दंत/i,
  Cardiology: /cardiolog|cardiac|heart|हृदय/i,
  Paediatrics: /pa?ediatri|children|बाल रोग/i,
  Orthopaedics: /orthopa?edic|हड्डी/i,
  ENT: /\bent\b|ear.nose|otolaryng/i,
  "Women's health": /maternity|obstetrics|gyna?ecolog|women|महिला/i,
  "Mental health": /psychiatr|mental health/i,
  "Cancer care": /oncolog|cancer|कैंसर/i,
  Nephrology: /nephro|kidney/i,
  Ayurveda: /ayurved/i,
  Urology: /urolog/i,
  Multispeciality: /multi.?special/i,
  Dermatology: /dermatolog/i,
};
export function ranked(
  data: Located,
  catalog: Facility[],
  filters: Filters = {},
  radius = 10,
) {
  const nearby: Hit[] = [];
  for (const f of catalog) {
    const place = pin(f);
    if (!place) continue;
    const km = distance(data.origin, place.point);
    if (km <= radius) nearby.push({ ...place, km });
  }
  for (const p of data.items) {
    const km = distance(data.origin, p.point);
    if (km > radius) continue;
    if (nearby.some((a) => a.source === p.source || duplicate(a, p))) continue;
    nearby.push({ ...p, km });
  }
  const { guide, care, sector } = filters;
  return nearby
    .filter((p) => {
      const f = p.facility;
      if (guide === "exam" && !f?.exam) return false;
      if (sector === "public" && !f?.public) return false;
      if (sector === "private" && (f?.public !== false || f.directory))
        return false;
      if (!care) return true;
      return f
        ? f.care === care || f.services?.includes(care)
        : services[care]?.test(p.name + " " + p.specialty);
    })
    .sort((a, b) => a.km - b.km || a.id.localeCompare(b.id));
}
function duplicate(a: Place, b: Place) {
  const d = distance(a.point, b.point);
  if (d > 0.5) return false;
  const tokens = (s: string) =>
    s
      .toLowerCase()
      .split(/[^\p{L}\p{M}0-9]+/u)
      .filter(
        (x) =>
          x.length > 2 &&
          !/^(hospital[s]?|centre|center|medical|lucknow|the|clinic|eye|and|care|super|speciality|general|city|institute|health|dr|अस्पताल)$/.test(
            x,
          ),
      );
  const words = tokens(b.name);
  if (d < 0.025 && a.name.toLowerCase() === b.name.toLowerCase()) return true;
  return (
    tokens(a.name).some((token) => words.includes(token)) &&
    (d < 0.16 || tokens(a.name).filter((t) => words.includes(t)).length >= 2)
  );
}
type Element = {
  type: string;
  id: number;
  lat?: number;
  lon?: number;
  center?: { lat: number; lon: number };
  tags?: Record<string, string>;
};
function osmPlaces(elements: Element[]) {
  const out: Place[] = [];
  for (const el of elements) {
    const t = el?.tags;
    const pt = el?.center || el;
    if (
      !t ||
      t.amenity !== "hospital" ||
      !/^(node|way|relation)$/.test(el.type) ||
      !Number.isSafeInteger(el.id) ||
      !pt ||
      pt.lat === undefined ||
      pt.lon === undefined ||
      !valid([pt.lat, pt.lon]) ||
      t.disused === "yes" ||
      t.access === "private" ||
      t.healthcare === "veterinary"
    )
      continue;
    const name = t["name:en"] || t.name;
    if (
      typeof name !== "string" ||
      !name.trim() ||
      /veterinary|animal hospital|पशु चिकित्स/i.test(name)
    )
      continue;
    const address =
      t["addr:full"] ||
      [t["addr:street"], t["addr:suburb"], t["addr:city"]]
        .filter(Boolean)
        .join(", ");
    out.push({
      name: name.slice(0, 140),
      hindi: String(t["name:hi"] || name).slice(0, 140),
      point: [pt.lat, pt.lon],
      address: String(address).slice(0, 200),
      source: `https://www.openstreetmap.org/${el.type}/${el.id}`,
      id: "osm-" + el.type + el.id,
      specialty: String(t["healthcare:speciality"] || ""),
    });
  }
  return out;
}
// A shared 0.05-degree grid, independent of the specialty and the exact location.
// No patient ID, search term or credentials are sent to the map services.
const cache = new Map<string, { at: number; items: Place[] }>();
export async function queryArea([y, x]: Point, signal: AbortSignal) {
  const lat = Math.round(y * 20) / 20,
    lon = Math.round(x * 20) / 20;
  const dx = 0.03 + 0.091 / Math.cos(Math.min(85, Math.abs(lat) + 0.13) * rad);
  const bounds = [lat - 0.125, lon - dx, lat + 0.125, lon + dx]
    .map((n) => n.toFixed(4))
    .join(",");
  const existing = cache.get(bounds);
  if (existing && Date.now() - existing.at < 300000) return existing.items;
  const q = `[out:json][timeout:10];nwr["amenity"="hospital"]["name"](${bounds});out center 1500;`;
  const r = await fetch(
    "https://overpass-api.de/api/interpreter?data=" + encodeURIComponent(q),
    { credentials: "omit", referrerPolicy: "origin", signal },
  );
  if (!r.ok) throw Error("area");
  const result = await r.json();
  if (!Array.isArray(result.elements) || result.remark) throw Error("area");
  const items = osmPlaces(result.elements);
  cache.clear();
  cache.set(bounds, { at: Date.now(), items });
  return items;
}
export function clearArea() {
  cache.clear();
}
let lastRoad = 0;
export async function road(
  from: Point,
  to: Point,
  signal: AbortSignal,
): Promise<Road> {
  if (Date.now() - lastRoad < 1100) throw Error("busy");
  lastRoad = Date.now();
  const coord = ([lat, lon]: Point) => lon.toFixed(5) + "," + lat.toFixed(5);
  const url =
    "https://routing.openstreetmap.de/routed-car/route/v1/driving/" +
    coord(from) +
    ";" +
    coord(to) +
    "?overview=full&geometries=geojson";
  const r = await fetch(url, {
    credentials: "omit",
    referrerPolicy: "origin",
    signal,
  });
  if (!r.ok) throw Error("offline");
  const data = await r.json(),
    route = data.routes?.[0];
  if (
    data.code !== "Ok" ||
    !Number.isFinite(route?.distance) ||
    !Number.isFinite(route?.duration) ||
    route.distance < 0 ||
    route.duration < 0
  )
    throw Error("no route");
  const path: Point[] = route.geometry.coordinates.map(([x, y]: Point) => [
    y,
    x,
  ]);
  if (
    path.length < 2 ||
    !path.every(valid) ||
    distance(from, path[0]) > 1 ||
    distance(to, path[path.length - 1]) > 1
  )
    throw Error("unreliable");
  return {
    path,
    km: route.distance / 1000,
    minutes: Math.max(1, Math.round(route.duration / 60)),
  };
}
