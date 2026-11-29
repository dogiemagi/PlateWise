import React, { useState } from "react";
import { api } from "../api.js";
import AddFood from "../components/AddFood.jsx";
import { HBar } from "../charts.jsx";
import { Ring } from "../charts.jsx";
import { useFetch } from "../hooks.js";
import { BookmarkPlus, ChevronRight, Droplets, Flame, Heart, HeartPulse, Plus, Salad, Sparkles, Star, Trash2, X, Zap } from "lucide-react";
import { QtyInput, SourceBadge } from "../components/small.jsx";
import { FoodIcon, MealIcon, StatusIcon } from "../icons.jsx";
import { MEALS, addDays, defaultMeal, greeting, today } from "../util.js";
import DateBar from "./DateBar.jsx";

export const Icon = StatusIcon;

function Water({ date, ml, target, bump }) {
  const glass = 250, n = Math.max(8, Math.ceil(target / glass));
  const full = Math.floor(ml / glass);
  const set = async (v) => { await api("/api/water", { method: "PUT", body: { day: date, ml: Math.max(0, v) } }); bump(); };
  return (
    <div>
      <div className="row" style={{ fontSize: 13, opacity: 0.95 }}>
        <span style={{ display: "inline-flex", gap: 6, alignItems: "center" }}><Droplets size={16} aria-hidden="true" /> Water</span><span className="sp" /><span>{(ml / 1000).toFixed(2).replace(/\.?0+$/, "")} / {(target / 1000).toFixed(1)} L</span>
      </div>
      <div className="glasses">
        {Array.from({ length: n }, (_, i) => (
          <button key={i} className={"glass" + (i < full ? " full" : "")} aria-label={`Set water to ${i + 1} glasses`} onClick={() => set(i + 1 === full ? i * glass : (i + 1) * glass)} />
        ))}
      </div>
    </div>
  );
}

function Exercise({ d, date, run }) {
  const { data: acts } = useFetch("/api/exercise/activities", {});
  const [open, setOpen] = useState(false);
  const [act, setAct] = useState("walking");
  const [min, setMin] = useState(30);
  const add = (e) => { e.preventDefault(); run(() => api("/api/exercise", { method: "POST", body: { day: date, activity: act, minutes: Number(min) } }), "Activity logged").then(() => setOpen(false)); };
  return (
    <section className="card">
      <div className="meal-h"><span className="emo" style={{ "--tint": "#e8731a" }}><Zap size={20} aria-hidden="true" /></span><h2>Activity</h2><span className="sp" /><span className="mute small">{d.burned} kcal burned</span></div>
      {d.exercise.map((x) => (
        <div className="item" key={x.id}>
          <div className="nm"><b>{x.label}</b><div className="small mute">{x.minutes} min · ~{x.kcal} kcal</div></div>
          <button className="iconbtn" onClick={() => run(() => api(`/api/exercise/${x.id}`, { method: "DELETE" }))} aria-label={`Remove ${x.label}`}><Trash2 size={14} aria-hidden="true" /></button>
        </div>
      ))}
      {d.bonus > 0 && <p className="small mute" style={{ margin: "8px 0" }}>+{d.bonus} kcal added to today's budget. Only half of the burn is added, because activity estimates are rough.</p>}
      {open ? (
        <form className="row" onSubmit={add} style={{ marginTop: 10 }}>
          <select value={act} onChange={(e) => setAct(e.target.value)} aria-label="Activity">{(acts || []).map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}</select>
          <input type="number" min="5" max="600" step="5" value={min} onChange={(e) => setMin(e.target.value)} style={{ width: 80 }} aria-label="Minutes" /> <span className="mute small">min</span>
          <button className="btn sm pri" type="submit">Add</button><button className="btn sm ghost" type="button" onClick={() => setOpen(false)}>Cancel</button>
        </form>
      ) : <div className="row" style={{ marginTop: 10 }}><button className="btn sm pri" onClick={() => setOpen(true)}><Plus size={14} aria-hidden="true" /> Log activity</button></div>}
    </section>
  );
}

export default function Today({ date, setDate, meal, setMeal, rev, bump, toast, setView, me }) {
  const { data: d, err } = useFetch("/api/day", { day: date }, rev);
  const { data: quick } = useFetch("/api/foods/quick", {}, rev);
  const { data: streak } = useFetch("/api/streaks", { today: today() }, rev);
  const [sheetMeal, setSheetMeal] = useState(null);

  const run = async (fn, okMsg) => {
    try { await fn(); if (okMsg) toast(okMsg); bump(); } catch (e) { toast(e.message); throw e; }
  };
  const safe = (fn, okMsg) => run(fn, okMsg).catch(() => {}); // for handlers that don't need to know about failure
  const quickAdd = (f) => safe(() => api("/api/entries", { method: "POST", body: { day: date, meal: defaultMeal(), food_id: f.id, qty: 1 } }), `Added ${f.name} to ${defaultMeal()}`);
  const qty = (id, q) => q > 0 && safe(() => api(`/api/entries/${id}`, { method: "PATCH", body: { qty: q } }));
  const del = (id) => safe(() => api(`/api/entries/${id}`, { method: "DELETE" }));
  const fav = (f) => safe(() => api(`/api/favorites/${f.id}`, { method: f.fav ? "DELETE" : "PUT" }), f.fav ? "Removed from favourites" : "Saved to favourites");
  const copyYesterday = () => safe(() => api("/api/copy", { method: "POST", body: { from_day: addDays(date, -1), to_day: date } }), "Copied yesterday's log");
  const saveMeal = async (m) => {
    const name = prompt("Name this meal (e.g. “My usual breakfast”)");
    if (name?.trim()) safe(() => api("/api/meals", { method: "POST", body: { name: name.trim(), day: date, meal: m } }), "Meal saved");
  };
  const demo = () => safe(() => api("/api/demo", { method: "POST", body: { end: date } }), "Sample week loaded");

  const t = d?.totals, g = d?.targets, ev = d?.evaluation;
  const quickFoods = quick ? [...quick.favorites, ...quick.recent.filter((r) => !quick.favorites.some((f) => f.id === r.id))].slice(0, 12) : [];
  const budget = d ? d.budget : 0;
  const left = d ? Math.round(budget - t.kcal) : 0;
  const top = ev ? ev.checks.filter((c) => c.s !== "good").slice(0, 2) : [];

  return (
    <>
      <DateBar date={date} setDate={setDate} />
      {err && <div className="err" role="alert">{err}</div>}

      {d && (
        <section className="hero">
          <div className="hi">{greeting()}</div>
          <h2>{t.n ? (left >= 0 ? `${left} kcal left today` : `${-left} kcal over today`) : "Let's log your first meal"}</h2>
          <div className="hero-body">
            <Ring pct={t.kcal / budget} color="#fff" track="rgba(255,255,255,.25)" big={String(Math.round(t.kcal))} sub={`of ${budget} kcal`} size={160} />
            <div className="hero-side">
              <HBar label="Protein" val={t.p} target={g.p} unit=" g" />
              <HBar label="Carbs" val={t.c} target={g.c} unit=" g" />
              <HBar label="Fat" val={t.f} target={g.f} unit=" g" />
              {d.bonus > 0 && <div className="small" style={{ marginTop: 6, opacity: 0.95, display: "flex", gap: 6, alignItems: "center" }}><Zap size={14} aria-hidden="true" /> Includes +{d.bonus} kcal from today's activity</div>}
              <div style={{ margin: "12px 0" }}><Water date={date} ml={d.water} target={g.water} bump={bump} /></div>
              <div className="row">
                {ev && <button className="scorechip" onClick={() => setView("check")}><HeartPulse size={16} aria-hidden="true" /> Health score {ev.total}/100 · {ev.grade[0]} <ChevronRight size={16} aria-hidden="true" /></button>}
                {streak && streak.current > 0 && <button className="scorechip" onClick={() => setView("trends")} title="Days in a row you've logged food"><Flame size={16} aria-hidden="true" /> {streak.current}-day streak</button>}
              </div>
            </div>
          </div>
        </section>
      )}

      {quickFoods.length > 0 && (
        <>
          <h3 style={{ marginTop: 0 }}>Quick add</h3>
          <div className="qrow">
            {quickFoods.map((f) => <button key={f.id} className="qchip" onClick={() => quickAdd(f)} title={`${f.serving}, ${Math.round(f.kcal)} kcal`}>{f.fav ? <Star size={16} color="#e8a400" fill="#e8a400" aria-hidden="true" /> : <FoodIcon name={f.name} grp={f.grp} size={16} bare />}{f.name}</button>)}
          </div>
        </>
      )}

      {d && t.n === 0 && (
        <div className="card empty" style={{ marginBottom: 16 }}>
          <Salad size={44} color="var(--brand)" strokeWidth={1.6} aria-hidden="true" />
          <div>Nothing logged for this day yet.</div>
          <div className="row" style={{ justifyContent: "center", marginTop: 12 }}>
            <button className="btn pri" onClick={() => setSheetMeal(defaultMeal())}><Plus size={16} aria-hidden="true" /> Add food</button>
            <button className="btn" onClick={copyYesterday}>Copy yesterday</button>
            <button className="btn ghost" onClick={demo}>Load sample week</button>
          </div>
        </div>
      )}

      <div className="grid">
        {d && MEALS.map((m) => {
          const es = d.entries.filter((e) => e.meal === m);
          return (
            <section className="card" key={m}>
              <div className="meal-h">
                <MealIcon meal={m} />
                <h2 style={{ textTransform: "capitalize" }}>{m === "snack" ? "Snacks" : m}</h2>
                <span className="sp" /><span className="mute small">{Math.round(t.meal[m] || 0)} kcal</span>
              </div>
              {es.map((e) => (
                <div className="item" key={e.id}>
                  <FoodIcon name={e.food.name} grp={e.food.grp} />
                  <div className="nm"><b>{e.food.name}</b><SourceBadge source={e.food.source} /><div className="small mute">{e.food.serving} × {e.qty} · {Math.round(e.food.kcal * e.qty)} kcal</div></div>
                  <button className={"iconbtn" + (e.food.fav ? " on" : "")} onClick={() => fav(e.food)} aria-label={e.food.fav ? "Unfavourite" : "Favourite"}><Heart size={15} aria-hidden="true" /></button>
                  <QtyInput value={e.qty} onCommit={(q) => qty(e.id, q)} />
                  <button className="iconbtn" onClick={() => del(e.id)} aria-label={`Remove ${e.food.name}`}><X size={15} aria-hidden="true" /></button>
                </div>
              ))}
              <div className="row" style={{ marginTop: 10 }}>
                <button className="btn sm pri" onClick={() => setSheetMeal(m)}><Plus size={14} aria-hidden="true" /> Add food</button>
                {es.length > 0 && <button className="btn sm ghost" onClick={() => saveMeal(m)}><BookmarkPlus size={14} aria-hidden="true" /> Save as meal</button>}
              </div>
            </section>
          );
        })}

        {d && <Exercise d={d} date={date} run={safe} />}

        {ev && (
          <section className="card wide">
            <div className="row"><h2 style={{ margin: 0 }}>Quick health check</h2><span className="sp" />
              <button className="btn sm" onClick={() => setView("coach")}><Sparkles size={14} aria-hidden="true" /> Ask the coach</button>
              <button className="btn sm" onClick={() => setView("check")}>Full report <ChevronRight size={14} aria-hidden="true" /></button></div>
            {top.length ? top.map((c) => <div className="chk" key={c.title}><Icon s={c.s} /><div><b>{c.title}</b><span className="mute">{c.msg}</span></div></div>)
              : <div className="chk"><Icon s="good" /><div><b>Great day so far</b><span className="mute">No red flags. Open the full report for details.</span></div></div>}
          </section>
        )}
      </div>

      <AddFood open={!!sheetMeal} onClose={() => setSheetMeal(null)} meal={sheetMeal || meal} date={date} bump={bump} toast={toast} aiEnabled={me?.ai} />
    </>
  );
}
