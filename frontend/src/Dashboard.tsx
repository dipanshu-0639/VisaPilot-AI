import { useState, useEffect, useRef, type FormEvent } from "react";
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Files,
  FolderOpen,
  Bell,
  Sun,
  Moon,
  Plus,
  ChevronRight,
  RefreshCw,
  Clock3,
} from "lucide-react";
import Landscape from "./Landscape";
import "./dashboard.css";
import type { Trip, Api } from "./shared/api";
type EventRow = {
  trip_destination: string;
  trip_arrival: string;
  trip_departure: string;
  source_mode: string;
  preparedness_points?: number;
  recommendations?: string[];
  form_type?: string;
};
type RecordSet = { forms: EventRow[]; readiness: EventRow[] };
type Profile = { display_name: string | null; nationality_code: string | null };
type Go = (id: string, tab?: string, editing?: boolean) => void;
const day = 86400000;
function today() {
  const d = new Date();
  return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
}
const fmt = (v: string | null) =>
  v
    ? new Date(v).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
      })
    : "Dates needed";
const status = (v: string) =>
  v === "in_review" ? "In review" : v[0].toUpperCase() + v.slice(1);
const current = (t: Trip) => (x: EventRow) =>
  x.trip_destination === t.destination &&
  x.trip_arrival === t.arrival &&
  x.trip_departure === t.departure;

async function readTrip(t: Trip, api: Api, token: string) {
  const result: RecordSet = { forms: [], readiness: [] };
  const need = new Set(["forms", "readiness"] as const);
  for (let offset = 0; need.size; offset += 100) {
    const page: RecordSet = await api(
      "applications/" + t.id + "/history?limit=100&offset=" + offset,
      token,
    );
    for (const kind of need) {
      result[kind].push(...page[kind].filter(current(t)));
      if (
        page[kind].length < 100 ||
        result[kind].some((x) => x.source_mode !== "sample")
      )
        need.delete(kind);
    }
  }
  return result;
}
function summarize(t: Trip, h: RecordSet | null | undefined, now: number) {
  const report = h?.readiness.find((x) => x.source_mode === "scan");
  const sample = h?.readiness.find((x) => x.source_mode === "sample");
  const form = ["Japan", "Singapore"].includes(t.destination)
    ? h?.forms.some((x) => x.source_mode === "reviewed")
    : ["in_review", "ready"].includes(t.status);
  const days = t.arrival ? (Date.parse(t.arrival) - now) / day : null;
  const past = !!t.departure && Date.parse(t.departure) < now;
  const live = t.status !== "archived" && !past;
  const dates = !!(t.arrival && t.departure);
  const done =
    Number(dates) +
    Number(!!report) +
    Number(!!form) +
    Number(t.status === "ready");
  const notes = report?.recommendations || [];
  const alerts: string[] = [];
  if (live) {
    if (!dates) alerts.push("Add travel dates to unlock checks.");
    if (days !== null && days >= 0 && days <= 30)
      alerts.push(
        days === 0
          ? "Arrival is today."
          : `Arrival in ${days} day${days === 1 ? "" : "s"}.`,
      );
    if (h && dates && !report)
      alerts.push(
        sample
          ? "Only a sample check is on file. Run a passport check."
          : "Run your first passport check.",
      );
    if (notes.some((x) => /supporting|outstanding/.test(x)))
      alerts.push("Review missing or unconfirmed documents.");
    if (notes.some((x) => /portrait/.test(x)))
      alerts.push("Check your portrait photo.");
    if (notes.some((x) => /inconsisten/.test(x)))
      alerts.push("Review document mismatches.");
    if (report && (report.preparedness_points ?? 0) < 100 && !alerts.length)
      alerts.push("Review remaining checklist items.");
  }
  return {
    t,
    days,
    live,
    done,
    alerts,
    form,
    report,
    sample,
    dates,
    known: !!h,
    past,
  };
}
type Item = ReturnType<typeof summarize>;
export function useBoard(
  trips: Trip[],
  token: string,
  api: Api,
  version: number,
) {
  const [data, set] = useState<Record<string, RecordSet | null>>({});
  const [now, clock] = useState(today);
  const [loading, wait] = useState(false);
  const [retry, reload] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => clock(today()), 60000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    let stop = false,
      next = 0;
    wait(true);
    async function work() {
      while (next < trips.length && !stop) {
        const t = trips[next++];
        let row: RecordSet | null = null;
        try {
          row = await readTrip(t, api, token);
        } catch {}
        if (!stop) set((old) => ({ ...old, [t.id]: row }));
      }
    }
    Promise.all(Array.from({ length: 3 }, work)).then(() => {
      if (!stop) wait(false);
    });
    return () => {
      stop = true;
    };
  }, [trips, version, retry, token, api]);
  const items = trips
    .map((t) => {
      const h = data[t.id];
      return summarize(
        t,
        h && {
          forms: h.forms.filter(current(t)),
          readiness: h.readiness.filter(current(t)),
        },
        now,
      );
    })
    .sort(
      (a, b) =>
        Number(b.live) - Number(a.live) ||
        (a.t.arrival || "9999").localeCompare(b.t.arrival || "9999"),
    );
  return {
    items,
    loading,
    refresh: () => reload((n) => n + 1),
    alerts: items.filter((i) => i.alerts.length),
  };
}
type Board = ReturnType<typeof useBoard>;
export function Alerts({ board, go }: { board: Board; go: Go }) {
  return (
    <>
      <h2>Trip reminders</h2>
      <p className="muted">
        Based on saved checks and arrivals in the next 30 days.
      </p>
      {board.loading && <p role="status">Checking trips…</p>}
      {!board.alerts.length && !board.loading && (
        <p className="iNote">No current reminders.</p>
      )}
      {board.items.some((i) => !i.known) && !board.loading && (
        <button className="link iNote" onClick={board.refresh}>
          Retry unavailable checks
        </button>
      )}
      {board.alerts.map(({ t, alerts, report }) => (
        <button
          className="iAlert"
          key={t.id}
          onClick={() => go(t.id, report ? "Checklist" : "Overview")}
        >
          <strong>
            {t.destination} · {fmt(t.arrival)}
          </strong>
          {alerts.map((a) => (
            <span key={a}>{a}</span>
          ))}
          <ChevronRight size={17} />
        </button>
      ))}
    </>
  );
}
export function useProfile(token: string, api: Api) {
  const [info, set] = useState<Profile | null>(null),
    [error, warn] = useState("");
  async function load() {
    warn("");
    try {
      set(await api("profile", token));
    } catch {
      warn("Profile unavailable. Try again.");
    }
  }
  useEffect(() => {
    load();
  }, [token]);
  return {
    info,
    error,
    load,
    async save(data: Profile) {
      set(await api("profile", token, data, "PATCH"));
    },
  };
}
export function ProfileEditor({
  profile,
  email,
  close,
}: {
  profile: ReturnType<typeof useProfile>;
  email: string;
  close: () => void;
}) {
  const [busy, wait] = useState(false),
    [error, warn] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    warn("");
    const form = new FormData(e.currentTarget);
    try {
      await profile.save({
        display_name: String(form.get("display_name")).trim() || null,
        nationality_code:
          String(form.get("nationality_code")).trim().toUpperCase() || null,
      });
      close();
    } catch {
      warn("Could not save. Check your profile and try again.");
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <h2>Your profile</h2>
      <p className="muted iEmail">{email}</p>
      {profile.info ? (
        <form className="iForm" onSubmit={submit}>
          <label>
            Display name
            <input
              name="display_name"
              maxLength={100}
              defaultValue={profile.info.display_name || ""}
            />
          </label>
          <label>
            Nationality code
            <input
              name="nationality_code"
              placeholder="IND"
              maxLength={3}
              pattern="[A-Za-z]{3}"
              title="Three letters, for example IND"
              defaultValue={profile.info.nationality_code || ""}
            />
          </label>
          <small>
            Both fields are optional. Clear a field to remove it. Profile
            changes do not alter your applications or passport details.
          </small>
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : "Save profile"}
          </button>
        </form>
      ) : profile.error ? (
        <button className="link iNote" onClick={profile.load}>
          {profile.error}
        </button>
      ) : (
        <p role="status">Loading profile…</p>
      )}
    </>
  );
}
export function Controls({
  name,
  count,
  show,
}: {
  name: string;
  count: number;
  show: (v: string) => void;
}) {
  const [dark, theme] = useState(() => {
    try {
      return localStorage.getItem("vp-theme") === "dark";
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.classList.toggle("night", dark);
    return () => document.documentElement.classList.remove("night");
  }, [dark]);
  return (
    <>
      <button
        aria-label={dark ? "Light mode" : "Dark mode"}
        onClick={() => {
          theme(!dark);
          try {
            localStorage.setItem("vp-theme", dark ? "light" : "dark");
          } catch {}
        }}
      >
        {dark ? <Sun size={19} /> : <Moon size={19} />}
      </button>
      <button
        className="iBell"
        aria-label={"Trip reminders, " + count + " trips"}
        onClick={() => show("alerts")}
      >
        <Bell size={19} />
        {count > 0 && <b>{count}</b>}
      </button>
      <button
        className="iAvatar"
        title="Edit profile"
        aria-label="Edit profile"
        onClick={() => show("profile")}
      >
        {name.slice(0, 2).toUpperCase()}
      </button>
    </>
  );
}
function Timeline({ item, go }: { item: Item; go: Go }) {
  const { t, report, form, dates, known } = item;
  const supports = ["Japan", "Singapore"].includes(t.destination);
  const rows = [
    { label: "Confirm trip dates", ok: dates, delay: 45, tab: "Overview" },
    { label: "Check documents", ok: !!report, delay: 30, tab: "Overview" },
    {
      label: supports ? "Prepare a form draft" : "Move trip into review",
      ok: !!form,
      delay: 21,
      tab: "Passport",
    },
    {
      label: "Mark trip ready",
      ok: t.status === "ready",
      delay: 7,
      tab: "Checklist",
    },
  ];
  return (
    <section className="panel iPlan">
      <h2>Preparation timeline</h2>
      <p className="muted">
        {t.destination} · {fmt(t.arrival)}
      </p>
      {rows.map((r, n) => {
        const due = t.arrival ? Date.parse(t.arrival) - r.delay * day : null;
        const unknown = !known && (n === 1 || n === 2);
        return (
          <button
            key={r.label}
            onClick={() =>
              go(t.id, r.tab, n === 0 || n === 3 || (n === 2 && !supports))
            }
            className={r.ok ? "iOK" : ""}
          >
            {r.ok ? <CheckCircle2 size={20} /> : <Clock3 size={20} />}
            <span>
              {r.label}
              <small>
                {unknown
                  ? "Checking history"
                  : r.ok
                    ? "Completed"
                    : !due
                      ? "Set an arrival date"
                      : due < today()
                        ? "Review now"
                        : "By " + fmt(new Date(due).toISOString())}
              </small>
            </span>
            <ChevronRight size={16} />
          </button>
        );
      })}
      <small>
        Suggested planning dates only. Check official deadlines separately.
      </small>
    </section>
  );
}
export function Dashboard({
  board,
  go,
  start,
  name,
}: {
  board: Board;
  go: Go;
  start: (d: string) => void;
  name: string;
}) {
  const [filter, set] = useState("All"),
    [picked, pick] = useState("");
  const active = board.items.filter((i) => i.live),
    pending = active.filter((i) => i.known && !i.report),
    done = active.reduce((n, i) => n + i.done, 0);
  const filtered =
    filter === "Pending"
      ? pending
      : filter === "Active"
        ? active
        : filter === "Updates"
          ? board.alerts
          : board.items;
  const item =
    filtered.find((i) => i.live && i.t.id === picked) ||
    filtered.find((i) => i.live) ||
    active[0];
  const partial = active.some((i) => !i.known);
  const metrics = [
    ["All", "Applications", board.items.length, Files],
    [
      "Pending",
      "Pending checks",
      partial ? "–" : pending.length,
      ClipboardCheck,
    ],
    [
      "Active",
      "Tasks complete",
      partial ? "–" : done + " / " + active.length * 4,
      CheckCircle2,
    ],
    ["Updates", "Trips with alerts", board.alerts.length, Bell],
  ] as const;
  return (
    <div className="iBoard">
      <div className="row heading">
        <div>
          <h1>{name ? "Welcome back, " + name : "Trip dashboard"}</h1>
          <p className="muted">
            Plan your next trip and track your visa preparation.
          </p>
        </div>
        <button className="primary" onClick={() => start("Japan")}>
          <Plus size={17} />
          New application
        </button>
      </div>
      <div className="iStats">
        {metrics.map(([key, label, value, Icon]) => (
          <button
            key={key}
            aria-pressed={filter === key}
            onClick={() => set(key)}
          >
            <Icon size={21} />
            <span>
              {label}
              <strong>{value}</strong>
            </span>
          </button>
        ))}
      </div>
      <div className="iSub">
        <small>
          Tasks and checks cover active trips only. Sample runs are excluded.
        </small>
        <button
          aria-label="Refresh checks"
          disabled={board.loading}
          onClick={board.refresh}
        >
          <RefreshCw
            size={16}
            className={board.loading ? "animate-spin" : ""}
          />
        </button>
      </div>
      {partial && !board.loading && (
        <p role="alert">
          Some histories are unavailable. Refresh checks to retry.
        </p>
      )}
      <div className="iColumns">
        <div>
          <div className="row">
            <h2>
              {
                {
                  All: "Your trips",
                  Pending: "Pending checks",
                  Active: "Active trips",
                  Updates: "Trips with alerts",
                }[filter]
              }
            </h2>
            <small>{filtered.length} shown</small>
          </div>
          <div className="iTrips">
            {filtered.map((i) => {
              const { t, report, sample, days } = i;
              return (
                <article
                  className={"iTrip " + (item === i ? "iChosen" : "")}
                  key={t.id}
                >
                  <button
                    className="iArt"
                    onClick={() => go(t.id)}
                    aria-label={"Open " + t.destination + " " + fmt(t.arrival)}
                  >
                    <Landscape place={t.destination} />
                    <span>{status(t.status)}</span>
                    <strong>{t.destination}</strong>
                  </button>
                  <div className="iInside">
                    <div>
                      <CalendarDays size={15} />
                      {fmt(t.arrival)}
                      {t.departure ? " – " + fmt(t.departure) : ""}
                    </div>
                    <div className="iProgress">
                      <span>
                        {!i.known
                          ? "History pending"
                          : report
                            ? "Readiness"
                            : sample
                              ? "Sample only"
                              : "No check yet"}
                      </span>
                      <b>
                        {(report || sample)?.preparedness_points != null
                          ? (report || sample)?.preparedness_points + " / 100"
                          : "—"}
                      </b>
                    </div>
                    <progress
                      aria-label="Checklist points"
                      value={(report || sample)?.preparedness_points ?? 0}
                      max={100}
                    />
                    <small>
                      {i.live
                        ? (days === null
                            ? "Set trip dates"
                            : days === 0
                              ? "Arriving today"
                              : days < 0
                                ? "Trip underway"
                                : days + " days to arrival") +
                          (i.known ? " · " + i.done + "/4 tasks" : "")
                        : i.past
                          ? "Past trip"
                          : "Archived"}
                    </small>
                    {filter === "Updates" &&
                      i.alerts.map((a) => <small key={a}>{a}</small>)}
                    <div className="iLinks">
                      {i.live && (
                        <button
                          onClick={() => {
                            pick(t.id);
                            if (innerWidth < 900)
                              document
                                .querySelector(".iPlan")
                                ?.scrollIntoView({ block: "start" });
                          }}
                        >
                          Timeline
                        </button>
                      )}
                      <button className="link" onClick={() => go(t.id)}>
                        Open trip <ArrowRight size={15} />
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
          {!filtered.length && (
            <div className="panel iEmpty">
              <FolderOpen />
              <h3>
                {board.loading
                  ? "Checking trips…"
                  : board.items.length
                    ? "No trips in this view"
                    : "Choose a destination to start"}
              </h3>
              {board.items.length ? (
                <button className="link" onClick={() => set("All")}>
                  Show all applications
                </button>
              ) : (
                <div className="iTrips">
                  {["Japan", "Singapore", "Thailand", "UAE"].map((d) => (
                    <button className="iArt" key={d} onClick={() => start(d)}>
                      <Landscape place={d} />
                      <strong>{d}</strong>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
        {item && (
          <div>
            <Timeline item={item} go={go} />
            <section className="panel iAttention">
              <h2>Next steps</h2>
              {item.alerts.length ? (
                item.alerts.map((a) => <p key={a}>{a}</p>)
              ) : (
                <p>
                  {item.known
                    ? "Review your original documents before travel."
                    : "Loading the latest checks…"}
                </p>
              )}
              <button
                className="link"
                onClick={() =>
                  go(item.t.id, item.report ? "Checklist" : "Overview")
                }
              >
                Review {item.t.destination} <ArrowRight size={16} />
              </button>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
