import React from "react";
import { Plus } from "lucide-react";
import { api } from "../api.js";
import { HBar, Ring, Stack } from "../charts.jsx";
import { useFetch } from "../hooks.js";
import { GRP, fmt, scoreCol } from "../util.js";
import DateBar from "./DateBar.jsx";
import { Icon } from "./Today.jsx";

const REC = { veg: 3, fruit: 2, grain: 4, protein: 3, dairy: 2, fat: 1 };
const order = { bad: 0, warn: 1, good: 2 };

export default function Check({ date, setDate, meal, rev, bump, toast, setView }) {
  const { data: d, err } = useFetch("/api/day", { day: date }, rev);
  async function addFood(id) {
    await api("/api/entries", { method: "POST", body: { day: date, meal, food_id: id, qty: 1 } });
    toast("Added to " + meal); bump();
  }
  async function demo() { await api("/api/demo", { method: "POST", body: { end: date } }); bump(); }

  if (!d) return <><DateBar date={date} setDate={setDate} />{err ? <div className="err">{err}</div> : <div className="empty">Loading…</div>}</>;
  const { totals: t, targets: g, evaluation: ev } = d;
  if (!ev) {
    return (
      <>
        <DateBar date={date} setDate={setDate} />
        <div className="card empty">Log some food for this day to see your health check.<br />
          <button className="btn pri" style={{ marginTop: 10 }} onClick={() => setView("today")}>Go log food</button>{" "}
          <button className="btn" onClick={demo}>Load sample data</button></div>
      </>
    );
  }
  const barCol = (r) => (r > 0.75 ? "var(--good)" : r > 0.45 ? "var(--warn)" : "var(--bad)");
  return (
    <>
      <DateBar date={date} setDate={setDate} />
      <div className="grid">
        <section className="card">
          <h2>Your health score</h2>
          <div className="row" style={{ justifyContent: "center" }}><Ring pct={ev.total / 100} color={scoreCol(ev.total)} big={String(ev.total)} sub={ev.grade[0]} size={170} /></div>
          <h3>What makes up the score</h3>
          {ev.parts.map((p) => (
            <div className="hb" key={p.label}>
              <div className="hbt"><span>{p.label}</span><span className="mute">{fmt(p.pts)} / {p.max}</span></div>
              <div className="trk"><div className="fil" style={{ width: `${(p.pts / p.max) * 100}%`, background: barCol(p.pts / p.max) }} /></div>
            </div>
          ))}
        </section>

        <section className="card">
          <h2>The verdict</h2>
          {[...ev.checks].sort((a, b) => order[a.s] - order[b.s]).map((c) => (
            <div className="chk" key={c.title}><Icon s={c.s} /><div><b>{c.title}</b><span className="mute">{c.msg}</span></div></div>
          ))}
        </section>

        <section className="card">
          <h2>Eat next</h2>
          {d.eat_next.length ? d.eat_next.map((x) => (
            <div className="chk" key={x.k}>
              <span className="ic warn"><Plus size={14} strokeWidth={3} aria-hidden="true" /></span>
              <div><b>{x.label} is at {Math.round(x.pct * 100)}%</b>
                <span className="mute">Best low-calorie fixes:{" "}
                  {x.foods.map((f) => <button key={f.id} className="chip" style={{ marginRight: 4 }} onClick={() => addFood(f.id)} title={`Add to ${meal}`}>{f.name}</button>)}
                </span></div>
            </div>
          )) : <div className="chk"><Icon s="good" /><div><b>No major nutrient gaps</b><span className="mute">Fibre, protein, potassium, calcium, iron and vitamin C are all well covered.</span></div></div>}
        </section>

        <section className="card">
          <h2>Nutrients vs your needs</h2>
          <HBar label="Fibre" val={t.fib} target={g.fib} unit=" g" /><HBar label="Potassium" val={t.k} target={g.k} unit=" mg" />
          <HBar label="Calcium" val={t.ca} target={g.ca} unit=" mg" /><HBar label="Iron" val={t.fe} target={g.fe} unit=" mg" /><HBar label="Vitamin C" val={t.vc} target={g.vc} unit=" mg" />
          <h3>Keep under</h3>
          <HBar label="Sugar" val={t.sug} target={g.sug} unit=" g" limit /><HBar label="Saturated fat" val={t.sat} target={g.sat} unit=" g" limit /><HBar label="Sodium" val={t.na} target={g.na} unit=" mg" limit />
        </section>

        <section className="card">
          <h2>Food groups (servings)</h2>
          {Object.keys(REC).map((k) => <HBar key={k} label={GRP[k]} val={t.grp[k] || 0} target={REC[k]} />)}
          <div className="small mute">Targets are rough daily servings for a balanced plate.</div>
        </section>

        <section className="card">
          <h2>Food quality &amp; timing</h2>
          <h3 style={{ marginTop: 0 }}>Calories by processing level</h3>
          <Stack items={[{ label: "Whole", v: t.procK[1], color: "var(--good)" }, { label: "Processed", v: t.procK[2], color: "var(--warn)" }, { label: "Ultra-processed", v: t.procK[3], color: "var(--bad)" }]} />
          <h3>Calories by meal</h3>
          <Stack items={[{ label: "Breakfast", v: t.meal.breakfast, color: "var(--c)" }, { label: "Lunch", v: t.meal.lunch, color: "var(--p)" }, { label: "Dinner", v: t.meal.dinner, color: "var(--f)" }, { label: "Snacks", v: t.meal.snack, color: "var(--mute)" }]} />
        </section>
      </div>
    </>
  );
}
