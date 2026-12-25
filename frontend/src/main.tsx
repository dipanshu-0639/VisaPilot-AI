import {lazy,Suspense} from "react";
const Planner=lazy(()=>import("./Planner"));
import {
  Controls,
  Dashboard,
  Alerts,
  ProfileEditor,
  useBoard,
  useProfile,
} from "./Dashboard";
import { PanelsTopLeft } from "lucide-react";
import {Journey,JourneyNav,useJourney} from "./Journey";
import Verification from "./Verification";
import Passport from "./Passport";
import Landscape from "./Landscape";
import {
  GraduationCap,
  BriefcaseBusiness,
  Handshake,
  TicketsPlane,
  Trash2,
  ChevronLeft,
  ChevronDown,
  CalendarDays,
  Pencil,
  LayoutDashboard,
  Sparkles,
  X,
} from "lucide-react";
import {
  type ReactNode,
  useRef,
  useState,
  useEffect,
  type FormEvent,
} from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Plane,
  MapPin,
  LogOut,
  Plus,
  Download,
  ClipboardCheck,
  History,
  FolderOpen,
  ChevronRight,
  ShieldCheck,
  MessageCircle,
  Send,
} from "lucide-react";
import "@fontsource-variable/manrope";
import "./style.css";
import Explore from "./Explore";
import Scene from "./Scene";

import { api, type Trip } from "./shared/api";
type Entry = {
  trip_arrival: string | null;
  trip_departure: string | null;
  id: string;
  created_at: string;
  trip_destination: string;
  source_mode: string;
  document_type?: string;
  form_type?: string;
  preparedness_points?: number;
  recommendations?: string[];
};
type Turn = {
  question: string;
  answer: string;
  sources: { url: string; ids?: string[] }[];
  category?: string;
  provider?: string;
  summary?: string;
  checked?: string;
  suggestions?: string[];
  fallback?: string;
};
type Session = { token: string; email: string; until: number };
const destinations = ["Japan", "Singapore", "Thailand", "UAE"];
const date = (v: string | null) =>
  v
    ? new Date(v.slice(0, 10) + "T00:00:00").toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "Open";
const err = (e: unknown) => (e instanceof Error ? e.message : "Request failed");
function Brand() {
  return (
    <div className="brand">
      <span>
        <Plane size={22} />
      </span>
      VisaPilot
    </div>
  );
}
function Login({
  back, choice, enter,
  expired,
}: {
  back: () => void; choice: string;
  enter: (s: Session) => void;
  expired: boolean;
}) {
  const [signup, set] = useState(false),
    [show, reveal] = useState(false),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  const [slide, move] = useState(Math.max(0,destinations.indexOf(choice)));
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    wait(true);
    warn("");
    try {
      if (signup) {
        await api("auth/register", "", data);
        set(false);
      }
      const r = await api("auth/login", "", data);
      enter({
        email: String(data.email),
        token: r.access_token,
        until: Date.now() + r.expires_in * 1000,
      });
    } catch (e) {
      warn(err(e));
    } finally {
      wait(false);
    }
  }
  return (
    <main className="login">
      <section className="poster">
        {slide === 0 ? <Scene /> : <Landscape place={destinations[slide]} />}
        <div className="postText">
          <div className="flex gap-2 items-center">
            <MapPin size={16} />
            {
              [
                "Mount Fuji, Japan",
                "Marina Bay, Singapore",
                "Krabi, Thailand",
                "Dubai, UAE",
              ][slide]
            }
          </div>
          <h2 className="mt-3">
            Every trip starts
            <br />
            with a plan.
          </h2>
          <div className="dots">
            {destinations.map((d, i) => (
              <button
                key={d}
                aria-label={d}
                className={slide === i ? "lit" : ""}
                onClick={() => move(i)}
              />
            ))}
          </div>
        </div>
      </section>
      <section className="flex flex-col justify-center px-6 py-10">
        <div className="mx-auto w-full max-w-[400px]">
          <button className="xpBack mb-6" onClick={back}><ChevronLeft/> {choice?"Back to destination":"Back to Explore"}</button>
          <Brand />
          {choice && <p className="mt-4 font-bold">New application · {choice}</p>}
          <h1 className="mt-12">
            {signup ? "Create your account" : "Welcome back"}
          </h1>
          <p className="muted mt-2">
            {signup
              ? "Keep your visa applications in one place."
              : "Sign in to continue planning your trip."}
          </p>
          {expired && (
            <p role="status">Your session expired. Please sign in again.</p>
          )}
          <form onSubmit={submit} className="grid gap-5 mt-8">
            <label>
              Email address
              <input
                name="email"
                type="email"
                placeholder="you@example.com"
                autoComplete="email"
                required
              />
            </label>
            <label>
              Password
              <div className="relative">
                <input
                  name="password"
                  placeholder="Enter your password"
                  type={show ? "text" : "password"}
                  minLength={15}
                  maxLength={128}
                  required
                  autoComplete={signup ? "new-password" : "current-password"}
                  style={{ paddingRight: 50 }}
                />
                <button
                  className="absolute right-4 top-4"
                  type="button"
                  aria-label="Toggle password visibility"
                  onClick={() => reveal(!show)}
                >
                  {show ? <EyeOff size={19} /> : <Eye size={19} />}
                </button>
              </div>
              {signup && <small>Use 15–128 characters.</small>}
            </label>
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={busy}>
              {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}
              <ArrowRight size={18} />
            </button>
          </form>
          <p className="text-center mt-6 text-sm">
            {signup ? "Already registered?" : "New to VisaPilot?"}{" "}
            <button
              disabled={busy}
              className="link"
              onClick={() => {
                set(!signup);
                warn("");
              }}
            >
              {signup ? "Sign in" : "Create account"}
            </button>
          </p>
          <div className="flex gap-2 justify-center items-center mt-12 text-xs text-slate-500">
            <ShieldCheck size={16} /> Local workspace · Use sample data only
          </div>
        </div>
      </section>
    </main>
  );
}
function Hero({
  place,
  children,
  move,
}: {
  place: string;
  children: ReactNode;
  move?: (n: number) => void;
}) {
  return (
    <section
      className="hero"
      onPointerMove={(e) => {
        const el = e.currentTarget;
        el.style.setProperty(
          "--dx",
          ((e.clientX - el.getBoundingClientRect().left) / el.clientWidth -
            0.5) *
            12 +
            "px",
        );
      }}
    >
      <Landscape place={place} />
      <div className="scrim" />
      <div className="heroText">{children}</div>
      {move && (
        <div className="arrows">
          {[-1, 1].map((i) => (
            <button
              key={i}
              aria-label={i === 1 ? "Next destination" : "Previous destination"}
              onClick={() => move(i)}
            >
              {i === 1 ? <ChevronRight /> : <ChevronLeft />}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
function Modal({
  close,
  children,
}: {
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="modalBody">
        <button className="cross" aria-label="Close" onClick={close}>
          <X size={20} />
        </button>
        {children}
      </div>
    </dialog>
  );
}
function Chat({ token, initial }: { token: string; initial: string }) {
  const [country, choose] = useState(initial),
    [turns, update] = useState<Turn[]>([]),
    [sid, keep] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState(false),
    [saved, save] = useState(false),
    [sessions, list] = useState<
      {
        title?: string;
        destination: string;
        session_id: string;
        created_at: string;
      }[]
    >([]),
    [input, type] = useState(""),
    [gemini, useAI] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [turns, busy]);
  async function refresh() {
    const all = [];
    while (true) {
      const page = await api("chat/saved?limit=50&offset=" + all.length, token);
      all.push(...page);
      if (page.length < 50) break;
    }
    list(all);
  }
  useEffect(() => {
    refresh().catch((e) => warn(err(e)));
  }, []);
  function reset() {
    keep("");
    update([]);
    warn("");
    type("");
    save(false);
  }
  async function resume(id: string) {
    if (!id) {
      reset();
      return;
    }
    wait(true);
    warn("");
    try {
      const all: Turn[] = [];
      let page;
      do {
        page = await api(
          "chat/saved/" + id + "?limit=50&offset=" + all.length,
          token,
        );
        all.push(...page.turns);
      } while (page.turns.length === 50);
      choose(page.destination);
      save(true);
      keep(id);
      update(all);
      type("");
    } catch (e) {
      warn(err(e));
    } finally {
      wait(false);
    }
  }
  async function manage(remove: boolean) {
    const title = remove
      ? null
      : window
          .prompt(
            "Name this conversation (1–60 characters)",
            sessions.find((s) => s.session_id === sid)?.title || country,
          )
          ?.trim();
    if (
      remove
        ? !window.confirm("Permanently delete this saved conversation?")
        : title == null
    )
      return;
    if (!remove && (!title || title.length > 60)) {
      warn("Choose a name between 1 and 60 characters.");
      return;
    }
    wait(true);
    warn("");
    try {
      await api(
        "chat/saved/" + sid,
        token,
        remove ? undefined : { title },
        remove ? "DELETE" : "PATCH",
      );
      if (remove) {
        reset();
        save(false);
      }
      await refresh();
    } catch (e) {
      warn(err(e));
    } finally {
      wait(false);
    }
  }
  async function ask(question: string) {
    if (!question.trim() || busy) return;
    wait(true);
    warn("");
    try {
      const r = await api(saved ? "chat/saved" : "chat", token, {
        destination: country,
        question,
        session_id: sid || undefined,
        semantic: false,
        gemini,
      });
      keep(r.session_id);
      update([...turns, { ...r, question }]);
      type("");
      if (saved) await refresh();
    } catch (e) {
      warn(err(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section className="panel chat">
      <div className="row">
        <h2>Visa guide</h2>
        <button className="secondary" disabled={busy} onClick={reset}>
          <Plus size={16} />
          New chat
        </button>
      </div>
      <div className="flex gap-3 my-4 flex-wrap">
        <select
          className="flex-1 min-w-32!"
          aria-label="Chat destination"
          disabled={busy || !!sid}
          value={country}
          onChange={(e) => choose(e.target.value)}
        >
          {destinations.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
        <select
          className="flex-2 min-w-48!"
          aria-label="Saved conversations"
          disabled={busy}
          value={saved ? sid : ""}
          onChange={(e) => resume(e.target.value)}
        >
          <option value="">Open saved chat</option>
          {sessions.map((s) => (
            <option key={s.session_id} value={s.session_id}>
              {s.title ? s.title + " · " : ""}
              {s.destination} · {new Date(s.created_at).toLocaleString()}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-wrap gap-4">
        <label className="check">
          <input
            disabled={busy || !!sid}
            type="checkbox"
            checked={saved}
            onChange={(e) => save(e.target.checked)}
          />
          Save conversation
        </label>
        <label className="check">
          <input
            type="checkbox"
            disabled={busy}
            checked={gemini}
            onChange={(e) => useAI(e.target.checked)}
          />
          Use Gemini
        </label>
        {saved && sid && (
          <div className="manage11">
            <button
              className="link"
              disabled={busy}
              onClick={() => manage(false)}
            >
              <Pencil size={14} /> Rename
            </button>
            <button
              className="link"
              disabled={busy}
              onClick={() => manage(true)}
            >
              <Trash2 size={14} /> Delete
            </button>
          </div>
        )}
      </div>
      <small>
        {saved ? "Stored in PostgreSQL until deleted." : "Temporary chat."}{" "}
        Leave out personal information. Verify guidance with official sources.
      </small>
      <div
        className="messages"
        role="log"
        aria-label="Visa guide replies"
        ref={box}
      >
        {!turns.length && !busy && (
          <div className="prompts">
            <div className="compass11">
              <Sparkles size={22} />
            </div>
            <h2>What brings you to {country}?</h2>
            <span>Choose a purpose or ask a question below.</span>
            <div className="routes11">
              {(
                [
                  ["Tourism", "Tourist visa documents?", Plane],
                  ["Study", "Student visa?", GraduationCap],
                  ["Work", "Work visa?", BriefcaseBusiness],
                  ["Business", "Business visit?", Handshake],
                  ["Transit", "Transit visa?", TicketsPlane],
                ] as const
              ).map(([label, q, Icon]) => (
                <button type="button" key={label} onClick={() => ask(q)}>
                  <Icon size={22} />
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((t, i) => (
          <article key={i}>
            <b>{t.question}</b>
            <div className="by11">
              <Sparkles size={16} />
              {t.category || "Visa guide"} ·{" "}
              {t.provider === "gemini" ? "Gemini" : "Local guide"}
              {t.checked && " · Checked " + t.checked}
            </div>
            {t.summary ? (
              <>
                <p>{t.summary}</p>
                <details className="mb-3">
                  <summary className="link cursor-pointer">
                    Read the supporting evidence
                  </summary>
                  <p>{t.answer}</p>
                </details>
              </>
            ) : (
              <p>
                {t.answer
                  .replace(/^.*?\| Tourism from India .*?\n+/i, "")
                  .replace(/^Gemini summary\n/i, "")}
              </p>
            )}
            {t.fallback && <small className="block mb-2">{t.fallback}</small>}
            {t.sources
              .filter((s) => s.url.startsWith("https://"))
              .map((s, n) => (
                <a
                  key={n}
                  className="link mr-4"
                  href={s.url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {s.ids?.join(" ") || "Source " + (n + 1)}{" "}
                  {s.url.split("/")[2]} ↗
                </a>
              ))}
          </article>
        ))}
        {busy && <p className="animate-pulse">Checking your guide…</p>}
      </div>
      {turns.length > 0 && (
        <div className="follow11">
          {(
            turns[turns.length - 1].suggestions || [
              "Tourist visa documents?",
              "Student visa?",
              "Work visa?",
            ]
          ).map((q) => (
            <button
              disabled={busy}
              type="button"
              key={q}
              onClick={() => ask(q)}
            >
              {q}
            </button>
          ))}
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          ask(input);
        }}
      >
        <input
          name="question"
          aria-label="Question"
          required
          maxLength={600}
          disabled={busy}
          value={input}
          onChange={(e) => type(e.target.value)}
          placeholder="Ask about your visa…"
        />
        <button className="primary" disabled={busy} aria-label="Send question">
          <Send size={18} />
        </button>
      </form>
    </section>
  );
}
function Details({
  initialProfile,
  jump,
  updated,
  trip,
  token,
  edit,
  move,
  ask,
}: {
  jump: { id: string; tab: string } | null;
  initialProfile: string;
  updated: () => void;
  trip: Trip;
  move?: (i: number) => void;
  ask: () => void;
  token: string;
  edit: () => void;
}) {
  const base = "applications/" + trip.id;
  const [entries, put] = useState<Entry[]>([]),
    [busy, wait] = useState(true),
    [msg, note] = useState(""),
    [error, warn] = useState("");
  async function load() {
    const h = await api(base + "/history", token);
    put(
      [...h.documents, ...h.forms, ...h.readiness].sort(
        (a, b) => Date.parse(b.created_at) - Date.parse(a.created_at),
      ),
    );
  }
  useEffect(() => {
    load()
      .catch((e) => warn(err(e)))
      .finally(() => wait(false));
  }, []);
  async function samplePdf() {
    wait(true);
    warn("");
    note("");
    try {
      {
        const blob = await api(
          base + "/forms",
          token,
          { mode: "sample", worksheet: false },
          "POST",
          true,
        );
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = trip.destination + "-sample.pdf";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
        note("Sample PDF generated. Check your downloads.");
      }
      updated();
      await load();
    } catch (e) {
      warn(err(e));
    } finally {
      wait(false);
    }
  }
  const [live, latest] = useState<Entry | null>(null);
  const journey=useJourney(trip,initialProfile,jump?.id===trip.id&&jump.tab==="Guide")
  const step=journey.plan.step
  const [tab, change] = useState("Overview"),
    [checks, mark] = useState<number[]>([]),
    [filter, focus] = useState("All");
  useEffect(() => {
    if (jump?.id === trip.id) change(jump.tab);
  }, [jump]);
  const report =
    live ||
    entries.find(
      (x) =>
        x.preparedness_points != null &&
        x.trip_destination === trip.destination &&
        x.trip_arrival === trip.arrival &&
        x.trip_departure === trip.departure,
    );
  const score = report?.preparedness_points;
  const locked = trip.status === "archived" || !trip.arrival || !trip.departure;
  const guided=tab==="Guide"&&!locked
  const remaining = trip.arrival
    ? Math.ceil(
        (Date.parse(trip.arrival + "T00:00:00") -
          new Date().setHours(0, 0, 0, 0)) /
          86400000,
      )
    : null;
  const logs = entries.filter(
    (x) =>
      filter === "All" ||
      (filter === "Forms"
        ? x.form_type
        : filter === "Documents"
          ? x.document_type
          : x.preparedness_points != null),
  );
  return (
    <div className="workspace">
      <div className="maincol">
        <Hero place={trip.destination} move={move}>
          <span className="eyebrow">
            <i />
            {trip.status.replace("_", " ")} · Tourist visa
          </span>
          <h1>{trip.destination}</h1>
          <div className="flex gap-2 items-center">
            <CalendarDays size={17} />
            {date(trip.arrival)} – {date(trip.departure)}
          </div>
          <button className="glass" onClick={edit}>
            <Pencil size={15} /> Edit trip
          </button>
        </Hero>
        <div className="tabs">
          {["Overview", ...(locked?[]:["Guide"]), "Passport", "Checklist", "History"].map((t) => (
            <button
              key={t}
              className={tab === t ? "active" : ""}
              onClick={() => change(t)}
            >
              {t}
            </button>
          ))}
        </div>
        {error && <p role="alert">{error}</p>}
        {msg && <p role="status">{msg}</p>}
        {guided&&<Journey state={journey} trip={trip} report={report} edit={edit}/>}
        <div hidden={tab !== "Overview" && !(guided&&(step===6||step===7))}>
          <Verification guideStep={guided?step:undefined}
            trip={trip}
            token={token}
            api={api}
            sample={samplePdf}
            locked={locked}
            busy={busy}
            checklist={() => change("Checklist")}
            complete={(r) => {
              updated();
              mark([]);
              note("");
              warn("");
              latest({
                id: r.operation_id,
                created_at: new Date().toISOString(),
                trip_arrival: trip.arrival,
                trip_departure: trip.departure,
                trip_destination: trip.destination,
                source_mode: r.passport_source === "image" ? "scan" : "sample",
                preparedness_points: r.preparedness_points,
                recommendations: [
                  ...new Set([
                    ...r.actions.map((x) =>
                      x.includes("--photo")
                        ? "Check a separate portrait image."
                        : x.replaceAll("_", " "),
                    ),
                    ...r.manual_checks,
                    "Inspect all originals manually.",
                  ]),
                ],
              });
              load().catch(() =>
                warn("Results are ready. Reload to refresh History."),
              );
            }}
          />
        </div>
        {guided&&step===8&&<button className="secondary mb-4" disabled={busy} onClick={samplePdf}><Download size={16}/>Download sample PDF</button>}
        {guided&&<div hidden={step!==5&&step!==8}>
          <Passport api={api} token={token} trip={trip} refresh={async()=>{updated();await load()}}/>
        </div>}
        {guided&&<JourneyNav state={journey} finish={()=>{change("Overview");window.scrollTo(0,0)}}/>}
        {tab === "Overview" || tab==="Guide" ? null : tab === "Passport" ? (
          <Passport
            api={api}
            token={token}
            trip={trip}
            refresh={async () => {
              updated();
              await load();
            }}
          />
        ) : tab === "Checklist" ? (
          <section className="panel appear">
            <h2>Review checklist</h2>
            <p className="muted">
              Based on the latest check for these trip dates. Tick off reminders
              for this visit only.
            </p>
            {report?.recommendations?.map((r, i) => (
              <label
                key={i}
                className={"task " + (checks.includes(i) ? "done" : "")}
              >
                <input
                  type="checkbox"
                  checked={checks.includes(i)}
                  onChange={() =>
                    mark(
                      checks.includes(i)
                        ? checks.filter((n) => n !== i)
                        : [...checks, i],
                    )
                  }
                />
                {r}
              </label>
            ))}
            {!report ? (
              <button className="link mt-4" onClick={() => change("Overview")}>
                Run your first check →
              </button>
            ) : (
              <small>
                {checks.length} of {report.recommendations?.length} reviewed ·
                Ticking reminders does not change your score.
              </small>
            )}
          </section>
        ) : (
          <section className="panel appear">
            <div className="row">
              <h2>Recent history</h2>
              <select
                className="compact"
                value={filter}
                aria-label="Filter history"
                onChange={(e) => focus(e.target.value)}
              >
                {["All", "Forms", "Documents", "Checks"].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
            {logs.map((x) => (
              <details className="log" key={x.id}>
                <summary>
                  {x.document_type?.replaceAll("_", " ") ||
                    x.form_type ||
                    "Readiness · " + x.preparedness_points + "/100"}{" "}
                  <small>
                    {date(x.created_at)} · {x.source_mode}
                  </small>
                </summary>
                {x.trip_destination} · {date(x.trip_arrival)} –{" "}
                {date(x.trip_departure)}
                {x.recommendations?.map((r) => (
                  <p key={r}>{r}</p>
                ))}
              </details>
            ))}
            {!logs.length && <p className="muted">No matching activity yet.</p>}
            <small>Showing up to 20 entries per category.</small>
          </section>
        )}
      </div>
      <aside>
        <section className="panel gauge">
          <div className="row">
            <h2>Visa readiness</h2>
            <ClipboardCheck size={20} />
          </div>
          <div className="dial">
            <svg viewBox="0 0 168 168">
              <circle cx="84" cy="84" r="72" />
              <circle
                className="progress"
                cx="84"
                cy="84"
                r="72"
                pathLength="100"
                strokeDasharray="100"
                strokeDashoffset={100 - (score || 0)}
              />
            </svg>
            <div>
              <strong>{score ?? "–"}</strong>
              <small>out of 100</small>
            </div>
          </div>
          <p className="muted">
            {score == null
              ? "Run a readiness check to see your score."
              : "Checklist points only · " + report?.source_mode + " data"}
          </p>
          <button
            className="link"
            onClick={() => {
              change("Checklist");
              document
                .querySelector(".tabs")
                ?.scrollIntoView({ block: "nearest" });
            }}
          >
            Review checklist <ArrowRight size={16} />
          </button>
          <div className="stat">
            <CalendarDays size={20} />
            {remaining === null
              ? "Dates pending"
              : remaining < 0
                ? "Arrival date passed"
                : remaining === 0
                  ? "Arrival today"
                  : remaining + " days to arrival"}
          </div>
        </section>
        <section className="guide">
          <Sparkles size={23} />
          <h2>Ask VisaPilot</h2>
          <p>Explore documents, fees and timelines for {trip.destination}.</p>
          <button onClick={ask}>
            Open visa guide <ArrowRight size={16} />
          </button>
        </section>
      </aside>
    </div>
  );
}
function Home({ session, logout, choice, dates }: { dates: string[]; choice: string; session: Session; logout: () => void }) {
  const [seed,setSeed]=useState({id:"",profile:""})
  const [initialDates,clearDates]=useState(dates)
  const { token, email } = session;
  const [trips, list] = useState<Trip[]>([]),
    [id, select] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState(true),
    [mode, view] = useState(choice ? "new" : "home"),
    [chat, toggle] = useState(false);
  useEffect(()=>{if(mode==="home")clearDates([])},[mode])
  const [planning, plan] = useState(false);
  const [dash, display] = useState(true),
    [popup, show] = useState(""),
    [revision, bump] = useState(0),
    [jump, request] = useState<{ id: string; tab: string } | null>(null);
  const profile = useProfile(token, api),
    board = useBoard(trips, token, api, revision);
  function go(id: string, tab = "Overview", editing = false) {
    plan(false);
    select(id);
    request({ id, tab });
    display(false);
    toggle(false);
    show("");
    warn("");
    view(editing ? "edit" : "home");
    window.scrollTo(0, 0);
  }
  const active = trips.find((t) => t.id === id),
    edit = mode === "edit" ? active : undefined;
  useEffect(() => {
    async function load() {
      const all: Trip[] = [];
      while (true) {
        const page: Trip[] = await api(
          "applications?limit=100&offset=" + all.length,
          token,
        );
        all.push(...page);
        if (page.length < 100) break;
      }
      list(all);
      select(all[0]?.id || "");
    }
    load()
      .catch((e) => warn(err(e)))
      .finally(() => wait(false));
  }, []);
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    warn("");
    try {
      const useGuide=!edit&&(e.nativeEvent as SubmitEvent).submitter?.getAttribute("data-guide")==="yes"
      const data = Object.fromEntries(new FormData(e.currentTarget));
      if (data.departure < data.arrival)
        throw Error("Departure must be on or after arrival.");
      const t: Trip = await api(
        "applications" + (edit ? "/" + edit.id : ""),
        token,
        data,
        edit ? "PATCH" : "POST",
      );
      list(edit ? trips.map((x) => (x.id === t.id ? t : x)) : [t, ...trips]);

      if(!edit)setSeed({id:t.id,profile:initialDates[2]||""})
      go(t.id,useGuide?"Guide":"Overview");
    } catch (e) {
      warn(err(e));
    } finally {
      wait(false);
    }
  }
  const [search, query] = useState(""),
    [stage, filter] = useState("All"),
    [place, dest] = useState(choice || "Japan"),
    [picker, open] = useState(false),
    [guide, topic] = useState("");
  function start(d: string) {
    dest(d);
    view("new");
    warn("");
  }
  function ask() {
    plan(false);
    if (!guide) topic(active?.destination || place);
    display(false);
    toggle(true);
  }
  const filtered = trips.filter(
    (t) =>
      (stage === "All" || t.status === stage) &&
      t.destination.toLowerCase().includes(search.trim().toLowerCase()),
  );
  return (
    <>
      <header>
        <nav className="container11">
          <Brand />
          <div className="navlinks">
            <button
              className={dash ? "on" : ""}
              onClick={() => {
                plan(false);
                toggle(false);
                display(true);
              }}
            >
              <PanelsTopLeft size={17} />
              Dashboard
            </button>
            <button
              className={!planning && !chat && !dash ? "on" : ""}
              onClick={() => {
                display(false);
                plan(false);
                toggle(false);
              }}
            >
              <LayoutDashboard size={17} />
              Workspace
            </button>
            <button
              className={planning ? "on" : ""}
              onClick={() => {
                display(false);
                toggle(false);
                plan(true);
              }}
            >
              <CalendarDays size={17} />
              Planner
            </button>
            <button className={chat ? "on" : ""} onClick={ask}>
              <MessageCircle size={17} />
              Visa guide
            </button>
          </div>
          <div className="account">
            <Controls
              name={profile.info?.display_name || email}
              count={board.alerts.length}
              show={show}
            />
            <button title="Sign out" aria-label="Sign out" onClick={logout}>
              <LogOut size={18} />
            </button>
          </div>
        </nav>
      </header>
      <main className="container11 board">
        <div hidden={!chat}>
          {guide && <Chat key={guide} token={token} initial={guide} />}
        </div>
        <div hidden={!dash}>
          {error && mode === "home" && <p role="alert">{error}</p>}
          {busy && !active ? (
            <p role="status">Loading your trips…</p>
          ) : (
            <Dashboard
              board={board}
              go={go}
              start={start}
              name={profile.info?.display_name || ""}
            />
          )}
        </div>
        <div hidden={!planning}>
          {(planning || trips.length > 0) && (
            <Suspense fallback={<p role="status">Loading trip planner…</p>}>
            <Planner
              trips={trips}
              token={token}
              api={api}
              active={id}
              start={() => start("Japan")}
              edit={(x: string) => go(x, "Overview", true)}
            />
            </Suspense>
          )}
        </div>
        <div hidden={chat || dash || planning}>
          <div className="row heading">
            <div>
              <h1>My applications</h1>
              <p className="muted">Manage your trips and visa documents.</p>
            </div>
            <button
              className="primary"
              disabled={busy}
              onClick={() => start("Japan")}
            >
              <Plus size={18} />
              New application
            </button>
          </div>
          {error && mode === "home" && <p role="alert">{error}</p>}
          {busy && !active ? (
            <p role="status">Loading your trips…</p>
          ) : active ? (
            <>
              <button
                className="pick"
                onClick={() => {
                  open(true);
                  query("");
                  filter("All");
                }}
              >
                <FolderOpen size={17} />
                {active.destination} · {date(active.arrival)}{" "}
                <ChevronDown size={17} />
              </button>
              <Details initialProfile={seed.id===active.id?seed.profile:""}
                jump={jump}
                updated={() => bump((v) => v + 1)}
                key={
                  active.id +
                  active.destination +
                  active.arrival +
                  active.departure +
                  active.status
                }
                trip={active}
                token={token}
                edit={() => view("edit")}
                ask={() => {
                  topic(active.destination);
                  display(false);
                  toggle(true);
                }}
                move={
                  trips.length > 1
                    ? (i: number) =>
                        select(
                          trips[
                            (trips.indexOf(active) + i + trips.length) %
                              trips.length
                          ].id,
                        )
                    : undefined
                }
              />
            </>
          ) : (
            <>
              <Hero
                place={place}
                move={(i) =>
                  dest(destinations[(destinations.indexOf(place) + i + 4) % 4])
                }
              >
                <span className="eyebrow">Plan your first trip</span>
                <h1>{place}</h1>
                <button className="glass" onClick={() => start(place)}>
                  Start application <ArrowRight size={16} />
                </button>
              </Hero>
              <h2 className="mt-8 mb-4">Explore destinations</h2>
              <div className="destinations">
                {destinations.map((d) => (
                  <button
                    className={d === place ? "chosen" : ""}
                    key={d}
                    onClick={() => dest(d)}
                  >
                    <div>
                      <Landscape place={d} />
                    </div>
                    {d}
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
      </main>
      {popup && (
        <Modal close={() => show("")}>
          {popup === "profile" ? (
            <ProfileEditor
              profile={profile}
              email={email}
              close={() => show("")}
            />
          ) : (
            <Alerts board={board} go={go} />
          )}
        </Modal>
      )}
      {picker && (
        <Modal close={() => open(false)}>
          <h2>Switch application</h2>
          <div className="flex gap-2 my-4">
            <input
              autoFocus
              placeholder="Search destinations"
              value={search}
              onChange={(e) => query(e.target.value)}
            />
            <select
              className="compact"
              aria-label="Filter status"
              value={stage}
              onChange={(e) => filter(e.target.value)}
            >
              {["All", "draft", "in_review", "ready", "archived"].map((s) => (
                <option key={s} value={s}>
                  {s.replace("_", " ")}
                </option>
              ))}
            </select>
          </div>
          {filtered.map((t) => (
            <button
              key={t.id}
              className={"trip w-full mb-2 " + (t.id === id ? "selected" : "")}
              onClick={() => {
                select(t.id);
                open(false);
              }}
            >
              <div className="grow">
                {t.destination} · {t.status.replace("_", " ")}
                <small>
                  {date(t.arrival)} – {date(t.departure)}
                </small>
              </div>
              <ChevronRight size={17} />
            </button>
          ))}
          {!filtered.length && <p>No matching trips.</p>}
        </Modal>
      )}
      {mode !== "home" && (
        <Modal
          close={() => {
            if (!busy) {
              view("home");
              warn("");
            }
          }}
        >
          <form className="grid gap-5" onSubmit={save}>
            {error && <p role="alert">{error}</p>}
            <h2>{edit ? "Edit trip" : "New application"}</h2>
            <label>
              Destination
              <select
                name="destination"
                defaultValue={edit?.destination || place}
              >
                {destinations.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
            <div className="grid sm:grid-cols-2 gap-4">
              <label>
                Arrival
                <input
                  type="date"
                  name="arrival"
                  defaultValue={edit?.arrival || initialDates[0] || ""}
                  required
                />
              </label>
              <label>
                Departure
                <input
                  type="date"
                  name="departure"
                  defaultValue={edit?.departure || initialDates[1] || ""}
                  required
                />
              </label>
            </div>
            {edit && (
              <label>
                Planning status
                <select name="status" defaultValue={edit.status}>
                  {["draft", "in_review", "ready", "archived"].map((s) => (
                    <option key={s} value={s}>
                      {s.replace("_", " ")}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {!edit&&<p className="muted">Step 1 of 8 · Save your trip to start the guide. You can resume from Workspace → Guide.</p>}
            <div className="flex gap-4 flex-wrap">
              {!edit&&<button disabled={busy} type="submit" data-guide="yes" className="primary">Save &amp; continue <ArrowRight size={16}/></button>}
              <button disabled={busy} className={edit?"primary":"secondary"}>
                {edit?"Save trip":"Save trip only"}
              </button>
              <button
                disabled={busy}
                type="button"
                onClick={() => {
                  view("home");
                  warn("");
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
function App() {
  const [dates,selectDates]=useState<string[]>([])
  const previous=useRef("")
  const [login, showLogin] = useState(location.hash === "#signin");
  const [choice, choose] = useState("");
  useEffect(() => {
    function sync() {
      showLogin(location.hash === "#signin");
      window.scrollTo(0,0);
    }
    window.addEventListener("hashchange",sync);
    return () => window.removeEventListener("hashchange",sync);
  }, []);
  const [session, set] = useState<Session | null>(null),
    [expired, flag] = useState(false);
  useEffect(() => {
    if (!session) return;
    function expire() {
      flag(true);
      choose("");
      showLogin(true);
      set(null);
    }
    const timer = setTimeout(expire, session.until - Date.now());
    window.addEventListener("expired", expire);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("expired", expire);
    };
  }, [session]);
  if(session) return <Home dates={dates} session={session} choice={choice} logout={()=>{
    choose(""); showLogin(false); set(null); window.scrollTo(0,0);
  }} />;
  return <>
    <div hidden={login}>
      <Explore brand={<Brand/>} login={(d,a="",b="",profile="")=>{previous.current=location.hash; selectDates([a,b,profile]);choose(d);location.hash="signin";}}/>
    </div>
    {login && <Login choice={choice} back={()=>{
      history.replaceState(null,"",location.pathname+location.search+(choice?previous.current:""));
      showLogin(false); window.scrollTo(0,0);
    }}
      expired={expired}
      enter={(s) => {
        history.replaceState(null,"",location.pathname+location.search);
        flag(false);
        set(s);
        window.scrollTo(0,0);
      }}
    />}
  </>;
}
createRoot(document.getElementById("root")!).render(<App />);
