import React, { useState } from "react";
import { Award, Flame, Scale, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { WeightLine } from "../charts.jsx";
import { useFetch } from "../hooks.js";
import { today } from "../util.js";

export function StreakCard({ rev }) {
  const { data: s } = useFetch("/api/streaks", { today: today() }, rev);
  if (!s) return null;
  return (
    <section className="card">
      <div className="row"><h2 style={{ margin: 0, display: "flex", gap: 8, alignItems: "center" }}><Flame size={20} color="#e8731a" aria-hidden="true" /> Streaks &amp; badges</h2></div>
      <div className="row" style={{ margin: "12px 0" }}>
        <div className="tgt" style={{ gridTemplateColumns: "repeat(3,1fr)", width: "100%" }}>
          <div>Current<b>{s.current} day{s.current === 1 ? "" : "s"}</b></div><div>Best<b>{s.best} days</b></div><div>Days logged<b>{s.total_days}</b></div>
        </div>
      </div>
      <div className="plan" style={{ gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))" }}>
        {s.badges.map((b) => (
          <div key={b.id} style={{ opacity: b.earned ? 1 : 0.5, display: "flex", gap: 10, alignItems: "center" }} title={b.desc}>
            <span className="emo" style={{ "--tint": b.earned ? "#e8a400" : "#8a9a90", width: 34, height: 34 }}><Award size={18} aria-hidden="true" /></span>
            <span><b style={{ margin: 0, textTransform: "none" }}>{b.label}</b><span className="small mute">{b.desc}</span></span>
          </div>
        ))}
      </div>
    </section>
  );
}

export function WeightCard({ rev, bump, toast }) {
  const { data: w } = useFetch("/api/weight", { today: today() }, rev);
  const [kg, setKg] = useState("");
  const [day, setDay] = useState(today());
  if (!w) return null;
  const t = w.trend;

  async function save(e) {
    e.preventDefault();
    try { await api("/api/weight", { method: "PUT", body: { day, kg: Number(kg) } }); setKg(""); toast("Weight saved"); bump(); }
    catch (ex) { toast(ex.message); }
  }
  async function remove(d) { await api(`/api/weight/${d}`, { method: "DELETE" }); bump(); }
  const dir = t.per_week == null ? null : t.per_week < -0.05 ? "down" : t.per_week > 0.05 ? "up" : "steady";
  const eta = t.eta ? new Date(t.eta + "T12:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : null;

  return (
    <section className="card">
      <h2 style={{ display: "flex", gap: 8, alignItems: "center" }}><Scale size={20} color="var(--brand)" aria-hidden="true" /> Weight progress</h2>
      <form className="row" onSubmit={save}>
        <input type="date" value={day} onChange={(e) => setDay(e.target.value)} aria-label="Date" />
        <input type="number" step="0.1" min="30" max="250" placeholder="kg" style={{ width: 90 }} value={kg} onChange={(e) => setKg(e.target.value)} required aria-label="Weight in kg" />
        <button className="btn pri sm" type="submit">Log weight</button>
      </form>
      {w.points.length === 0 ? <p className="mute">Log your weight a few times a week to see your trend and when you'll reach your goal.</p> : (
        <>
          <div style={{ marginTop: 10 }}><WeightLine points={w.points} goal={t.goal} /></div>
          <div className="tgt">
            <div>Now<b>{t.current} kg</b></div>
            <div>Change<b>{t.change > 0 ? "+" : ""}{t.change} kg</b></div>
            {t.per_week != null && <div>Trend<b>{t.per_week > 0 ? "+" : ""}{t.per_week} kg/wk</b></div>}
            <div>BMI<b>{w.bmi}</b></div>
          </div>
          <p className="small" style={{ marginBottom: 0 }}>
            {!t.goal ? <span className="mute">Set a goal weight in Profile to see your estimated date.</span>
              : eta ? <>At this pace you'd reach <b>{t.goal} kg around {eta}</b>.</>
              : t.per_week == null ? <span className="mute">Log weight on a few more days (over at least a week) to get an estimate.</span>
              : Math.abs(t.to_go) < 0.2 ? <b>You're at your goal. Great work!</b>
              : <span className="mute">Your trend is {dir} and not heading toward {t.goal} kg yet, so no date is shown. Small, steady changes in food and activity help.</span>}
          </p>
          <details><summary>Recent entries</summary>
            {[...w.points].reverse().slice(0, 8).map((p) => (
              <div className="item" key={p.day}><div className="nm"><b>{p.kg} kg</b> <span className="mute small">{p.day}</span></div>
                <button className="iconbtn" onClick={() => remove(p.day)} aria-label={`Delete ${p.day}`}><Trash2 size={14} aria-hidden="true" /></button></div>
            ))}
          </details>
        </>
      )}
    </section>
  );
}
