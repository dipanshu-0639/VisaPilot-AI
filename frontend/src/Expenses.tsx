import { useEffect, useState, type FormEvent } from "react";
import {
  Plus,
  Trash2,
  Pencil,
  Sparkles,
  Download,
  Wallet,
  ArrowUpRight,
  ChartColumn,
} from "lucide-react";
import type { Props } from "./Planner";
import "./expenses.css";
const categories = ["Stay", "Meals", "Transport", "Activities", "Other"];
const colors = ["#008578", "#5975cb", "#db902d", "#b95d86", "#8298a3"];
const fmt = (n: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: n % 100 ? 2 : 0,
  }).format(n / 100);
const today = () => {
  const d = new Date();
  return new Date(+d - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
};
const blank = () => ({
  day: today(),
  label: "",
  amount: "",
  currency: "INR",
  category: "Meals",
  rate: "1",
});
type Input = ReturnType<typeof blank>;
type Row = Input & { id: string; paise: number };
type Data = {
  budget: number | null;
  spent: number;
  rows: Row[];
  totals: Record<string, number>;
};
const dayLabel = (s: string) =>
  new Date(s + "T12:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
  });
export default function Expenses({
  trip,
  api,
  token,
  back,
  dirty,
}: {
  trip: Props["trips"][number];
  api: Props["api"];
  token: string;
  back: () => void;
  dirty: boolean;
}) {
  const [data, set] = useState<Data>(),
    [form, write] = useState(blank),
    [id, edit] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState("Loading"),
    [cat, filter] = useState(""),
    [day, pick] = useState(""),
    [tip, advise] = useState("");
  const path = "applications/" + trip.id + "/expenses";
  async function run(name: string, fn: () => Promise<void>) {
    wait(name);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn((e as Error).message);
    } finally {
      wait("");
    }
  }
  function load() {
    run("Loading", async () => set(await api(path, token)));
  }
  useEffect(load, []);
  function reset() {
    write(blank());
    edit("");
  }
  function refresh(d: Data) {
    set(d);
    filter("");
    pick("");
    advise("");
  }
  function save(e: FormEvent) {
    e.preventDefault();
    if (
      !form.label.trim() ||
      Number(form.amount) * Number(form.rate) < 0.005 ||
      Number(form.amount) * Number(form.rate) > 100000000
    ) {
      warn(
        "Enter a description and a converted amount from ₹0.01 to ₹10,00,00,000.",
      );
      return;
    }
    run("Saving", async () => {
      refresh(
        await api(
          path + (id ? "/" + id : ""),
          token,
          form,
          id ? "PUT" : "POST",
        ),
      );
      reset();
    });
  }
  function remove(r: Row) {
    if (confirm("Delete “" + r.label + "” for " + fmt(r.paise) + "?"))
      run("Deleting", async () => {
        refresh(await api(path + "/" + r.id, token, undefined, "DELETE"));
        if (id === r.id) reset();
      });
  }
  function report(type: string) {
    run("Downloading", async () => {
      const url = URL.createObjectURL(
        await api(path + "/report/" + type, token, undefined, "GET", true),
      );
      const a = document.createElement("a");
      a.href = url;
      a.download = trip.destination + "-expenses." + type;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
    });
  }
  if (!data)
    return (
      <article>
        {error || "Loading expenses…"}
        {error && (
          <button className="primary" onClick={load}>
            Retry
          </button>
        )}
      </article>
    );
  const { spent, budget, totals, rows } = data;
  const daily: Record<string, number> = {};
  rows.forEach((r) => {
    daily[r.day] = (daily[r.day] || 0) + r.paise;
  });
  const days = Object.keys(daily).sort();
  const max = days.reduce((m, d) => Math.max(m, daily[d]), 1);
  const pct = budget ? (spent / budget) * 100 : 0;
  let pos = 0;
  const ring = categories
    .map((c, i) => {
      const start = pos;
      pos += (100 * (totals[c] || 0)) / (spent || 1);
      return colors[i] + " " + start + "% " + pos + "%";
    })
    .join(",");
  const selected = rows.filter(
    (r) => (!cat || r.category === cat) && (!day || r.day === day),
  );
  const disabled = !!busy;
  const field = (k: keyof Input, v: string) => write({ ...form, [k]: v });
  return (
    <div className="lex">
      <article
        className="lSummary"
        data-level={pct >= 100 ? "limit" : pct >= 80 ? "near" : "ok"}
      >
        <div className="lStats">
          {[
            ["Trip budget", budget, Wallet],
            ["Spent", spent, ArrowUpRight],
            ["Remaining", budget ? budget - spent : null, ChartColumn],
          ].map(([label, n, Icon]: any) => (
            <div key={label}>
              <span>
                <Icon size={17} /> {label}
              </span>
              <strong>{n === null ? "Unset" : fmt(n)}</strong>
            </div>
          ))}
        </div>
        {budget ? (
          <>
            <progress
              aria-label="Budget used"
              max={100}
              value={Math.min(100, pct)}
            />
            <div role="status">
              {pct >= 100
                ? spent > budget
                  ? "Over budget by " + fmt(spent - budget)
                  : "Budget reached"
                : pct >= 80
                  ? "Approaching budget · " + fmt(budget - spent) + " left"
                  : pct.toFixed(1) + "% of saved budget used"}
            </div>
          </>
        ) : (
          <button onClick={back}>Save an itinerary to set your budget →</button>
        )}
        {dirty && <small>Unsaved itinerary changes are excluded.</small>}
      </article>
      <div className="lGrid">
        <div>
          <article>
            <h2>Spending by category</h2>
            <div className="lBreak">
              <div
                className="lRing"
                style={{
                  background: spent
                    ? "conic-gradient(" + ring + ")"
                    : "var(--jl)",
                }}
              >
                <div>
                  <b>{rows.length}</b>purchases
                </div>
              </div>
              <div>
                {categories.map((c, i) => (
                  <button
                    key={c}
                    aria-pressed={cat === c}
                    onClick={() => {
                      filter(cat === c ? "" : c);
                      pick("");
                    }}
                  >
                    <i style={{ background: colors[i] }} />
                    {c}
                    <b>{fmt(totals[c] || 0)}</b>
                  </button>
                ))}
              </div>
            </div>
            <h3>Daily spending</h3>
            {days.length ? (
              <div className="lBars">
                {days.map((d) => (
                  <button
                    title={d + " · " + fmt(daily[d])}
                    aria-pressed={day === d}
                    key={d}
                    onClick={() => {
                      pick(d === day ? "" : d);
                      filter("");
                    }}
                  >
                    <b>{fmt(daily[d])}</b>
                    <i style={{ height: Math.max(4, (80 * daily[d]) / max) }} />
                    {dayLabel(d)}
                  </button>
                ))}
              </div>
            ) : (
              <p>Add a purchase to start your chart.</p>
            )}
            <small>
              Select a category or date to filter purchases below. Only days
              with expenses appear.
            </small>
          </article>
          <article>
            <div className="jt">
              <h2>Purchases</h2>
              {(cat || day) && (
                <button
                  onClick={() => {
                    pick("");
                    filter("");
                  }}
                >
                  Clear filter ×
                </button>
              )}
            </div>
            {(cat || day) && (
              <p>
                {cat || day} · {fmt(selected.reduce((s, r) => s + r.paise, 0))}
              </p>
            )}
            {!selected.length && <p>No purchases here yet.</p>}
            {selected.map((r) => (
              <div key={r.id} className="lItem">
                <div>
                  <b>{r.label}</b>
                  <small>
                    {r.day} · {r.category}
                  </small>
                </div>
                <div>
                  <b>{fmt(r.paise)}</b>
                  {r.currency !== "INR" && (
                    <small>
                      {r.currency} {r.amount} × {r.rate}
                    </small>
                  )}
                </div>
                <button
                  disabled={disabled}
                  aria-label={"Edit " + r.label}
                  onClick={() => {
                    const { paise, id, ...input } = r;
                    edit(id);
                    write(input);
                    warn("");
                    document
                      .getElementById("lForm")
                      ?.scrollIntoView({ block: "center" });
                  }}
                >
                  <Pencil size={16} />
                </button>
                <button
                  disabled={disabled}
                  aria-label={"Delete " + r.label}
                  onClick={() => remove(r)}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
            <div className="lActions">
              {["PDF", "CSV"].map((k) => (
                <button
                  className="secondary"
                  disabled={disabled}
                  key={k}
                  onClick={() => report(k.toLowerCase())}
                >
                  <Download size={16} /> {k}
                </button>
              ))}
            </div>
            <small>Reports include all purchases for this trip.</small>
          </article>
        </div>
        <div>
          <article id="lForm">
            <h2>{id ? "Edit expense" : "Add expense"}</h2>
            <form onSubmit={save}>
              <fieldset disabled={disabled}>
                <label>
                  Description
                  <input
                    required
                    maxLength={70}
                    value={form.label}
                    placeholder="Museum tickets"
                    onChange={(e) => field("label", e.target.value)}
                  />
                </label>
                <label>
                  Purchase date
                  <input
                    type="date"
                    required
                    value={form.day}
                    onChange={(e) => field("day", e.target.value)}
                  />
                </label>
                <label>
                  Category
                  <select
                    value={form.category}
                    onChange={(e) => field("category", e.target.value)}
                  >
                    {categories.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </label>
                <div className="lPair">
                  <label>
                    Amount
                    <input
                      type="number"
                      placeholder="0"
                      min={form.currency === "JPY" ? 1 : 0.01}
                      max="100000000"
                      required
                      step={form.currency === "JPY" ? 1 : 0.01}
                      value={form.amount}
                      onChange={(e) => field("amount", e.target.value)}
                    />
                  </label>
                  <label>
                    Currency
                    <select
                      value={form.currency}
                      onChange={(e) =>
                        write({
                          ...form,
                          currency: e.target.value,
                          rate: e.target.value === "INR" ? "1" : "",
                        })
                      }
                    >
                      {["INR", "AED", "SGD", "JPY", "THB"].map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </label>
                </div>
                {form.currency !== "INR" && (
                  <>
                    <label>
                      INR per 1 {form.currency}
                      <input
                        required
                        type="number"
                        step="0.00000001"
                        min="0.00000001"
                        max="10000"
                        value={form.rate}
                        onChange={(e) => field("rate", e.target.value)}
                      />
                    </label>
                    <small>
                      Enter the rate from your receipt. It stays with this
                      purchase.
                    </small>
                    {Number(form.rate) > 0 && (
                      <b>
                        Approx.{" "}
                        {fmt(Math.round(+form.amount * +form.rate * 100))}
                      </b>
                    )}
                  </>
                )}
                <button className="primary">
                  <Plus size={16} />
                  {id ? "Update expense" : "Save expense"}
                </button>
                {id && (
                  <button type="button" onClick={reset}>
                    Cancel edit
                  </button>
                )}
              </fieldset>
            </form>
            <small>Leave out card numbers and personal details.</small>
          </article>
          <article>
            <h2>
              <Sparkles size={18} /> Savings tips
            </h2>
            <p>{tip}</p>
            <small>
              Gemini receives the destination, leading category, its percentage
              and budget status only.
            </small>
            <button
              className="secondary"
              disabled={disabled || !spent}
              onClick={() =>
                run("Thinking", async () => {
                  const r = await api(path + "/tips", token, {});
                  advise(r.source + " · " + r.text);
                })
              }
            >
              Get Gemini tips
            </button>
          </article>
        </div>
      </div>
      {(busy || error) && (
        <div className="lNotice" role="alert">
          {error || busy + "…"}
          {error && <button onClick={() => warn("")}>Dismiss</button>}
        </div>
      )}
    </div>
  );
}
