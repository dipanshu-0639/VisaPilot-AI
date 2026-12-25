import { useEffect, useState, useRef } from "react";
import * as L from "leaflet";
import "leaflet/dist/leaflet.css";
import places from "./places.json";
import { MapPinned, ArrowUpRight, LocateFixed } from "lucide-react";
import "./maps.css";

const slots = ["morning", "afternoon", "evening"] as const;
type Slot = (typeof slots)[number];
type Point = [number, number];
export type Day = Record<Slot, string> & {
  pins?: Partial<Record<Slot, Point | null>>;
};
const city: Record<string, Point> = {
  Japan: [35.69, 139.74],
  UAE: [25.17, 55.24],
  Thailand: [13.747, 100.52],
  Singapore: [1.3, 103.84],
};
const norm = (v: string) =>
  " " +
  v
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim() +
  " ";
const catalog = places as unknown as Record<string, [string, number, number][]>;
function resolve(d: Day, s: Slot, c: string) {
  const value = d.pins?.[s];
  if (value !== undefined)
    return value ? { name: "Custom pin", p: value } : null;
  const hit = catalog[c].find(([n]) => norm(d[s]).includes(norm(n)));
  return hit ? { name: hit[0], p: [hit[1], hit[2]] as Point } : null;
}
export default function DayMap({
  day,
  country,
  busy,
  onChange,
  index,
}: {
  index: number;
  day: Day;
  country: string;
  busy: boolean;
  onChange: (d: Day) => void;
}) {
  const box = useRef<HTMLDivElement>(null),
    map = useRef<L.Map | null>(null);
  const [open, show] = useState(false),
    [placing, place] = useState<Slot | null>(null),
    [fail, failed] = useState(false),
    [speed, travel] = useState(25);
  const spots = slots.map((s, i) => ({ s, i, hit: resolve(day, s, country) }));
  const stops = spots.flatMap(({ i, s, hit }) =>
    hit ? [{ i, s, ...hit }] : [],
  );
  const points = stops.map((x) => x.p);
  const sig = JSON.stringify([index, stops]);
  useEffect(() => place(null), [index]);
  const km = points
    .slice(1)
    .reduce((n, p, i) => n + L.latLng(p).distanceTo(points[i]) / 1000, 0);
  function fit(m: L.Map) {
    if (points.length > 1)
      m.fitBounds(L.latLngBounds(points), {
        animate: false,
        padding: [42, 42],
        maxZoom: 16,
      });
    else
      m.setView(points[0] || city[country], points.length ? 14 : 11, {
        animate: false,
      });
  }
  function update(s: Slot, value: Point | null | undefined) {
    if (busy) return;
    const pins = { ...day.pins, [s]: value };
    onChange({ ...day, pins });
    place(null);
  }
  useEffect(() => {
    if (!open || !box.current) return;
    const m = L.map(box.current, {
      scrollWheelZoom: false,
      zoomAnimation: false,
      markerZoomAnimation: false,
      attributionControl: true,
    });
    map.current = m;
    m.attributionControl.setPrefix(false);
    const layer = L.tileLayer(
      "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      {
        maxZoom: 19,
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      },
    );
    layer.on("tileerror", () => failed(true)).addTo(m);
    const ro = new ResizeObserver(() => {
      if (box.current?.clientWidth) m.invalidateSize();
    });
    ro.observe(box.current);
    return () => {
      ro.disconnect();
      m.remove();
      map.current = null;
    };
  }, [open]);
  useEffect(() => {
    const m = map.current;
    if (!m) return;
    const group = L.layerGroup().addTo(m);
    if (points.length > 1)
      L.polyline(points, {
        color: "#075850",
        weight: 4,
        dashArray: "8 7",
      }).addTo(group);
    for (const x of stops) {
      const icon = L.divIcon({
        className: "kpin",
        html: String(x.i + 1),
        iconSize: [32, 32],
      });
      L.marker(x.p, { icon, title: x.name })
        .bindPopup(x.i + 1 + " · " + x.name)
        .addTo(group);
    }
    fit(m);
    return () => {
      group.remove();
    };
  }, [open, sig]);
  useEffect(() => {
    const m = map.current;
    if (!m || !placing || busy) return;
    const click = (e: L.LeafletMouseEvent) =>
      update(placing, [
        Math.min(85, Math.max(-85, +e.latlng.lat.toFixed(6))),
        +e.latlng.wrap().lng.toFixed(6),
      ]);
    m.on("click", click);
    return () => {
      m.off("click", click);
    };
  }, [placing, day, open, busy]);
  const args = new URLSearchParams({
    api: "1",
    destination: String(points.at(-1)),
    travelmode: speed === 25 ? "driving" : "walking",
  });
  if (points.length > 1) args.set("origin", String(points[0]));
  if (points.length > 2) args.set("waypoints", String(points[1]));
  return (
    <section className="kroute">
      <div className="ktop">
        <b>
          <MapPinned size={18} /> Day route · {points.length}/3
        </b>
        <button
          onClick={() => {
            show(!open);
            place(null);
            failed(false);
          }}
        >
          {open ? "Hide map" : "Show map"}
        </button>
      </div>
      {open ? (
        <>
          <div ref={box} className="kbox" data-placing={!!placing} />
          {fail && (
            <small>Some map tiles could not load. Check your connection.</small>
          )}
          <div className="ktop">
            <span aria-live="polite">
              {placing
                ? "Tap the map to place the " + placing + " pin."
                : "Tap a number to view a stop."}
            </span>
            <button onClick={() => map.current && fit(map.current)}>
              <LocateFixed size={15} /> Fit
            </button>
          </div>
        </>
      ) : (
        <small>
          Show map loads tiles from OpenStreetMap. Activity text stays in
          VisaPilot.
        </small>
      )}
      {spots.map(({ i, s, hit }) => (
        <div className="krow" key={s}>
          <i>{i + 1}</i>
          <span>
            {s} · {hit?.name || "Unpinned"}
          </span>
          {open && (
            <>
              <button
                disabled={busy}
                onClick={() => place(placing === s ? null : s)}
              >
                {placing === s ? "Cancel" : hit ? "Move" : "Pin"}
              </button>
              {(hit || day.pins?.[s] !== undefined) && (
                <button
                  disabled={busy}
                  onClick={() => update(s, hit ? null : undefined)}
                >
                  {hit ? "Clear" : "Reset"}
                </button>
              )}
            </>
          )}
        </div>
      ))}
      {points.length > 1 && (
        <>
          <div className="ktop">
            <strong>
              {km.toFixed(1)} km · ~{Math.ceil((60 * km) / speed)} min
            </strong>
            <select
              aria-label="Travel estimate"
              value={speed}
              onChange={(e) => travel(+e.target.value)}
            >
              <option value={25}>Drive</option>
              <option value={4.5}>Walk</option>
            </select>
          </div>
          <small>
            Straight lines between pins at {speed} km/h. Roads, traffic and
            unpinned stops excluded.
          </small>
        </>
      )}
      {!!points.length && (
        <a
          target="_blank"
          rel="noopener noreferrer"
          href={"https://www.google.com/maps/dir/?" + args}
        >
          Directions in Google Maps <ArrowUpRight size={16} />
        </a>
      )}
      <small>
        Check suggested pins. Save itinerary to store changes. Use public places
        only.
      </small>
    </section>
  );
}
