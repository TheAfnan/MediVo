import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { Point, Place, Road } from "./geo";
import { useLocale } from "./shared";

export default function StreetMap({
  origin,
  places,
  selected,
  choose,
  route,
}: {
  origin?: Point;
  places: Place[];
  selected: string;
  choose: (id: string) => void;
  route?: Road;
}) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const { lang, t } = useLocale();
  const [failed, error] = useState(false);
  useEffect(() => {
    if (!host.current) return;
    const m = L.map(host.current, {
      scrollWheelZoom: false,
      attributionControl: false,
      zoomControl: false,
      maxZoom: 18,
    });
    map.current = m;
    L.control
      .zoom({
        position: "topright",
        zoomInTitle: t("Zoom in", "ज़ूम इन"),
        zoomOutTitle: t("Zoom out", "ज़ूम आउट"),
      })
      .addTo(m);
    L.control.attribution({ prefix: false }).addTo(m);
    const tiles = L.tileLayer(
      "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      {
        minZoom: 2,
        maxZoom: 18,
        referrerPolicy: "origin",
        attribution:
          '&copy; <a target="_blank" rel="noopener" href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      },
    ).addTo(m);
    let loaded = 0;
    tiles.on("tileload", () => {
      loaded++;
      error(false);
    });
    tiles.on("tileerror", () => {
      if (!loaded) error(true);
    });
    const resize = new ResizeObserver(() => m.invalidateSize());
    resize.observe(host.current);
    return () => {
      resize.disconnect();
      m.remove();
      map.current = null;
    };
  }, [lang]);
  const click = useRef(choose);
  click.current = choose;
  const signature = JSON.stringify([origin, places.map((p) => p.id), selected]);
  useEffect(() => {
    const m = map.current;
    if (!m) return;
    const group = L.layerGroup().addTo(m);
    const focus = places.find((p) => p.id === selected);
    if (route)
      L.polyline(route.path, {
        color: "#105ec9",
        weight: 5,
        opacity: 0.93,
      }).addTo(group);
    if (origin)
      L.marker(origin, {
        icon: L.divIcon({ className: "hereDot", iconSize: [20, 20] }),
        title: t("Your location", "आपकी लोकेशन"),
        interactive: false,
        keyboard: false,
        zIndexOffset: 200,
      }).addTo(group);
    places.forEach((p, i) => {
      if (route && p.id !== selected) return;
      const name = lang === "hi" ? p.hindi : p.name;
      const icon = L.divIcon({
        className: "placeDot" + (p.id === selected ? " focused" : ""),
        html: String(i + 1),
        iconSize: [32, 32],
        iconAnchor: [16, 16],
      });
      const marker = L.marker(p.point, {
        icon,
        title: name,
        alt: name,
        zIndexOffset: p.id === selected ? 1000 : 300,
      }).addTo(group);
      marker.getElement()?.setAttribute("aria-label", i + 1 + ". " + name);
      marker.on("click", () => click.current(p.id));
    });
    const bounds = L.latLngBounds(
      route ? route.path : places.map((p) => p.point),
    );
    if (origin) bounds.extend(origin);
    if (bounds.isValid())
      m.fitBounds(bounds, {
        padding: [38, 38],
        maxZoom: origin ? 16 : 17,
        animate: false,
      });
    if (
      focus &&
      !route &&
      origin &&
      places.length > 1 &&
      selected !== places[0].id
    ) {
      m.fitBounds([origin, focus.point], {
        padding: [42, 42],
        maxZoom: 16,
        animate: false,
      });
    }
    return () => {
      group.remove();
    };
  }, [signature, lang, route]);
  return (
    <div className="osmCanvas">
      <div
        className="osmFrame"
        ref={host}
        aria-label={t("Interactive hospital map", "अस्पतालों का नक्शा")}
        role="region"
      />
      {failed && (
        <span role="status">
          {t(
            "Map tiles unavailable. Use the address or Directions.",
            "नक्शा लोड नहीं हुआ। पता या दिशा देखें।",
          )}
        </span>
      )}
    </div>
  );
}
