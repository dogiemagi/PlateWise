import React from "react";
import { api } from "../api.js";
import { Donut, HBar, Legend, Ring, ScoreLine, WeekBars, dayLabel } from "../charts.jsx";
import { useFetch } from "../hooks.js";
import { GRP, macroItems, scoreCol } from "../util.js";
import { StreakCard, WeightCard } from "../components/Progress.jsx";
import DateBar from "./DateBar.jsx";
import { Icon } from "./Today.jsx";

export default function Trends({ date, setDate, rev, bump, toast }) {
  const { data, err } = useFetch("/api/trends", { end: date }, rev);
  if (!data) return <><DateBar date={date} setDate={setDate} />{err ? <div className="err">{err}</div> : <div className="empty">Loading…</div>}</>;
  const { days, summary: s, targets: g, recommended: rec } = data;
  const progress = <><StreakCard rev={rev} /><WeightCard rev={rev} bump={bump} toast={toast} /></>;
  if (!s) {
    return (
      <>
        <DateBar date={date} setDate={setDate} />
        <div className="grid" style={{ marginBottom: 16 }}>{progress}</div>
        <div className="card empty">No food logged in the 7 days ending {date}.<br />
          <button className="btn pri" style={{ marginTop: 10 }} onClick={async () => { await api("/api/demo", { method: "POST", body: { end: date } }); bump(); }}>Load sample week</button></div>
      </>
    );
  }
  const trendTxt = s.trend == null ? "Log a few more days to see a trend."
    : s.trend > 5 ? `Trending up: recent days score ${Math.round(s.trend)} points higher. Keep going!`
    : s.trend < -5 ? `Trending down: recent days score ${Math.round(-s.trend)} points lower. Check the recurring issues below.`
    : "Steady. Pick one recurring issue below and fix it for an easy win.";
  const score = (day) => days.find((d) => d.day === day).score;
  const macros = macroItems({ p: s.avg.p, c: s.avg.c, f: s.avg.f });
  return (
    <>
      <DateBar date={date} setDate={setDate} />
      <div className="grid">
        {progress}
        <section className="card wide">
          <div className="row">
            <div style={{ flex: 1, minWidth: 230 }}>
              <h2>Weekly summary</h2>
              <p style={{ margin: "0 0 6px" }}>Logged <b>{s.logged}</b> of 7 days · average score <b style={{ color: scoreCol(s.avg_score) }}>{s.avg_score}/100</b></p>
              <p className="mute" style={{ margin: "0 0 6px" }}>{trendTxt}</p>
              <p className="small mute" style={{ margin: 0 }}>Best day: <b>{dayLabel(s.best)}</b> ({score(s.best)}) · Toughest: <b>{dayLabel(s.worst)}</b> ({score(s.worst)})</p>
            </div>
            <Ring pct={s.avg_score / 100} color={scoreCol(s.avg_score)} big={String(s.avg_score)} sub="7-day avg" size={140} />
          </div>
        </section>
        <section className="card"><h2>Calories per day</h2><WeekBars days={days} target={g.kcal} />
          <div className="legend"><span><i className="dot" style={{ background: "var(--good)" }} />On target</span><span><i className="dot" style={{ background: "var(--warn)" }} />Over</span><span><i className="dot" style={{ background: "var(--p)" }} />Under</span></div></section>
        <section className="card"><h2>Health score trend</h2><ScoreLine days={days} /></section>
        <section className="card"><h2>Average macro split</h2>
          <div className="row" style={{ justifyContent: "center" }}><Donut items={macros} big={String(Math.round(s.avg.kcal))} sub="avg kcal" /></div><Legend items={macros} /></section>
        <section className="card"><h2>Recurring issues</h2>
          {s.issues.length ? s.issues.map(([k, n]) => <div className="chk" key={k}><Icon s="warn" /><div><b>{k}</b><span className="mute">Flagged on {n} of {s.logged} days</span></div></div>)
            : <div className="chk"><Icon s="good" /><div><b>No recurring problems</b><span className="mute">Excellent consistency.</span></div></div>}</section>
        <section className="card"><h2>Average daily nutrients</h2>
          <HBar label="Fibre" val={s.avg.fib} target={g.fib} unit=" g" /><HBar label="Potassium" val={s.avg.k} target={g.k} unit=" mg" /><HBar label="Calcium" val={s.avg.ca} target={g.ca} unit=" mg" />
          <HBar label="Iron" val={s.avg.fe} target={g.fe} unit=" mg" /><HBar label="Vitamin C" val={s.avg.vc} target={g.vc} unit=" mg" />
          <HBar label="Sugar" val={s.avg.sug} target={g.sug} unit=" g" limit /><HBar label="Sodium" val={s.avg.na} target={g.na} unit=" mg" limit /></section>
        <section className="card"><h2>Average servings per day</h2>
          {Object.keys(rec).map((k) => <HBar key={k} label={GRP[k]} val={s.grp_avg[k]} target={rec[k]} />)}</section>
      </div>
    </>
  );
}
