import Expenses from "./Expenses";
import { useState, useEffect } from "react";
import {
  Download,
  Save,
  MapPin,
  Sunrise,
  Sun,
  Sunset,
  CalendarDays,
} from "lucide-react";
import DayMap, { type Day } from "./kmap/DayMap";
const photos = import.meta.glob("./kmap/*.jpg", {
  eager: true,
  import: "default",
}) as Record<string, string>;
import "./planner.css";
import type { Trip, Api } from "./shared/api";
export type Props = {
  trips: Trip[];
  active: string;
  token: string;
  api: Api;
  start: () => void;
  edit: (x: string) => void;
};
const slots = ["morning", "afternoon", "evening"] as const;
type Plan = {
  arrival: string;
  departure: string;
  destination: string;
  source: string;
  budget: number;
  pace: string;
  interest: string;
  gemini: boolean;
  stay: string;
  tip: string;
  days: Day[];
  allocation: Record<string, number>;
};
const cash = (n: number) => "₹" + n.toLocaleString("en-IN");
const date = (s: string, i = 0) =>
  new Date(Date.parse(s) + i * 86400000).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
export default function Planner(p: Props) {
  const [costs, showCosts] = useState(false);
  const [id, pick] = useState(""),
    [dirty, change] = useState(false);
  const t =
    p.trips.find((t) => t.id === id) ||
    p.trips.find((t) => t.id === p.active) ||
    p.trips[0];
  useEffect(() => {
    if (t && !id) pick(t.id);
  }, [t, id]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  if (!t)
    return (
      <section>
        <h1>Travel planner</h1>
        <button className="primary" onClick={p.start}>
          New application
        </button>
      </section>
    );
  const n =
    t.arrival && t.departure
      ? 1 + (Date.parse(t.departure) - Date.parse(t.arrival)) / 86400000
      : 0;
  return (
    <section className="jp">
      <div className="jt">
        <div>
          <h1>Travel planner</h1>
          <p>
            {costs
              ? "Track purchases against your saved itinerary budget."
              : "Build a day-by-day itinerary for your trip."}
          </p>
        </div>
        <select
          aria-label="Choose trip"
          value={t.id}
          onChange={(e) => {
            if (!dirty || confirm("Discard unsaved itinerary changes?")) {
              pick(e.target.value);
              change(false);
            }
          }}
        >
          {p.trips.map((x) => (
            <option key={x.id} value={x.id}>
              {x.destination} · {x.arrival || "No dates"} ·{" "}
              {x.status.replace("_", " ")}
            </option>
          ))}
        </select>
      </div>
      <div className="lTabs">
        <button aria-pressed={!costs} onClick={() => showCosts(false)}>
          Itinerary
        </button>
        <button aria-pressed={costs} onClick={() => showCosts(true)}>
          Expenses
        </button>
      </div>
      {costs && (
        <Expenses
          key={[t.id, t.arrival, t.departure, t.destination].join()}
          trip={t}
          api={p.api}
          token={p.token}
          back={() => showCosts(false)}
          dirty={dirty}
        />
      )}
      <div hidden={costs}>
        {n > 0 && n <= 31 ? (
          <Editor
            key={[t.id, t.arrival, t.departure, t.destination].join()}
            {...p}
            t={t}
            n={n}
            dirty={dirty}
            change={change}
          />
        ) : (
          <article>
            Choose arrival and departure dates covering 1–31 days.{" "}
            <button className="primary" onClick={() => p.edit(t.id)}>
              Edit trip
            </button>
          </article>
        )}
      </div>
    </section>
  );
}
function Editor({
  t,
  n,
  api,
  token,
  dirty,
  change,
}: Props & {
  t: Trip;
  n: number;
  dirty: boolean;
  change: (b: boolean) => void;
}) {
  const path = "applications/" + t.id + "/itinerary";
  const [budget, B] = useState(String(n * 6000)),
    [pace, P] = useState("Balanced"),
    [interest, I] = useState("Culture"),
    [gemini, G] = useState(false);
  const [plan, set] = useState<Plan | null>(null),
    [idx, D] = useState(0),
    [busy, wait] = useState("Loading…"),
    [msg, say] = useState("");
  useEffect(() => {
    let live = true;
    change(false);
    api(path, token)
      .then((a) => {
        if (!live || !a) return;
        if (
          a.arrival !== t.arrival ||
          a.departure !== t.departure ||
          a.destination !== t.destination
        ) {
          say("Trip changed. Saving a new itinerary replaces the old one.");
          return;
        }
        set(a);
        B(String(a.budget));
        P(a.pace);
        I(a.interest);
        say("Saved itinerary loaded.");
      })
      .catch((e) => live && say(e.message))
      .finally(() => live && wait(""));
    return () => {
      live = false;
    };
  }, []);
  const valid = plan && plan.days.every((d) => slots.every((k) => d[k].trim()));
  async function action(kind: string) {
    if (kind === "generate" && dirty && !confirm("Replace your unsaved draft?"))
      return;
    wait(kind === "generate" ? "Building your itinerary…" : "Working…");
    say("");
    try {
      if (kind === "generate") {
        const a = await api(path, token, {
          destination: t.destination,
          arrival: t.arrival,
          departure: t.departure,
          budget: Number(budget),
          interest,
          pace,
          gemini,
        });
        const { notice, ...draft } = a;
        set(draft);
        D(0);
        change(true);
        if (a.source === "Local fallback")
          say(
            (notice || "Gemini unavailable.") + " A local draft was created.",
          );
        else if (a.source === "Gemini")
          say("Gemini generated all " + n + " days. Review before saving.");
      } else if (plan) {
        const { allocation, ...data } = plan;
        if (kind === "save") {
          set(await api(path, token, data, "PUT"));
          change(false);
          say("Itinerary saved.");
        } else {
          const url = URL.createObjectURL(
            await api(path + "/pdf", token, data, "POST", true),
          );
          const a = document.createElement("a");
          a.href = url;
          a.download = t.destination + "-itinerary.pdf";
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 30000);
        }
      }
    } catch (e) {
      say((e as Error).message);
    } finally {
      wait("");
    }
  }
  return (
    <div className="jg">
      <div>
        <article>
          <div className="jhero">
            <img alt="" src={photos["./kmap/" + t.destination + ".jpg"]} />
            <div>
              <strong>{t.destination}</strong>
              <br />
              {date(t.arrival!)} – {date(t.departure!)} · {n}{" "}
              {n === 1 ? "day" : "days"}
            </div>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              action("generate");
            }}
          >
            <label>
              Trip budget in INR
              <input
                type="number"
                min="1"
                max="100000000"
                required
                value={budget}
                onChange={(e) => B(e.target.value)}
              />
            </label>
            <div className="jt">
              <label>
                Interests
                <select value={interest} onChange={(e) => I(e.target.value)}>
                  {["Culture", "Nature", "Food"].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <label>
                Pace
                <select value={pace} onChange={(e) => P(e.target.value)}>
                  {["Relaxed", "Balanced", "Packed"].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              <input
                type="checkbox"
                checked={gemini}
                onChange={(e) => G(e.target.checked)}
              />{" "}
              Use Gemini
            </label>
            <small>
              {gemini
                ? "Shares destination, month, duration, budget and preferences. Local fallback if unavailable."
                : "Local suggestions use a fixed set of places. Longer trips may repeat stops."}
            </small>
            <button disabled={!!busy} className="primary">
              {plan ? "Regenerate draft" : "Generate itinerary"}
            </button>
          </form>
        </article>
      </div>
      <div>
        <article>
          <div className="jt">
            <h2>
              <CalendarDays size={20} /> Trip calendar
            </h2>
            <small>
              {plan
                ? plan.source + " · " + (dirty ? "Unsaved" : "Saved")
                : "Preview"}
            </small>
          </div>
          <div className="jdays">
            {Array.from({ length: n }, (_, i) => (
              <button key={i} aria-pressed={idx === i} onClick={() => D(i)}>
                Day {i + 1}
                <br />
                {date(t.arrival!, i)}
              </button>
            ))}
          </div>
          <p role="status">{busy || msg}</p>
          {plan ? (
            <>
              <h2>
                Day {idx + 1} · {date(t.arrival!, idx)}
              </h2>
              <DayMap
                index={idx}
                day={plan.days[idx]}
                country={plan.destination}
                busy={!!busy}
                onChange={(day) => {
                  set({
                    ...plan,
                    days: plan.days.map((d, i) => (i === idx ? day : d)),
                  });
                  change(true);
                  say("");
                }}
              />
              {slots.map((k, j) => {
                const Icon = [Sunrise, Sun, Sunset][j];
                return (
                  <label className="jslot" key={k}>
                    <Icon size={18} /> {k}
                    <textarea
                      value={plan.days[idx][k]}
                      disabled={!!busy}
                      maxLength={180}
                      onChange={(e) => {
                        set({
                          ...plan,
                          days: plan.days.map((d, i) =>
                            i === idx
                              ? {
                                  ...d,
                                  [k]: e.target.value,
                                  pins: { ...d.pins, [k]: undefined },
                                }
                              : d,
                          ),
                        });
                        change(true);
                        say("");
                      }}
                    />
                  </label>
                );
              })}
              <small>
                {valid
                  ? "Save replaces this trip’s previous plan. Leave personal details out."
                  : "Fill all time slots before saving."}
              </small>
              <div className="jactions">
                <button
                  className="primary"
                  disabled={!!busy || !valid || !dirty}
                  onClick={() => action("save")}
                >
                  <Save size={17} /> Save itinerary
                </button>
                <button
                  className="secondary"
                  disabled={!!busy || !valid}
                  onClick={() => action("pdf")}
                >
                  <Download size={17} /> Download PDF
                </button>
              </div>
            </>
          ) : (
            <div className="jempty">
              <MapPin />
              <h2>
                {date(t.arrival!, idx)} in {t.destination}
              </h2>
              <p>
                Choose your budget and interests, then generate a draft to edit
                each day.
              </p>
            </div>
          )}
        </article>
        {plan && (
          <article>
            <div className="jt">
              <h2>Suggested budget</h2>
              <strong>{cash(plan.budget)}</strong>
            </div>
            <p>
              {plan.interest} · {plan.pace} ·{" "}
              {cash(Math.round(plan.budget / n))} per day
            </p>
            <div className="jbar">
              {Object.values(plan.allocation).map((v, i) => (
                <span
                  key={i}
                  style={{
                    width: (v / plan.budget) * 100 + "%",
                    background: ["#06796c", "#51b9ac", "#e9b45d", "#8d98dc"][i],
                  }}
                />
              ))}
            </div>
            {Object.entries(plan.allocation).map(([k, v]) => (
              <div className="jt" key={k}>
                {k}
                <b>{cash(v)}</b>
              </div>
            ))}
            <small>
              Planning split only. Excludes flights. Verify prices and opening
              times. Regenerate to apply new preferences.
            </small>
            <h3>Where to stay</h3>
            <p>{plan.stay}</p>
            <h3>Local tip</h3>
            <p>{plan.tip}</p>
          </article>
        )}
      </div>
    </div>
  );
}
