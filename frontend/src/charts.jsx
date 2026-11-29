import React from "react";
import { clamp, fmt, scoreCol } from "./util.js";

export function Ring({ pct, color, big, sub, size = 150, track = "var(--track)" }) {
  const r = size / 2 - 12, c = 2 * Math.PI * r, m = size / 2;
  return (
    <svg className="ring" viewBox={`0 0 ${size} ${size}`} style={{ width: size, height: size }} role="img" aria-label={`${big} ${sub}`}>
      <circle cx={m} cy={m} r={r} fill="none" stroke={track} strokeWidth="12" />
      <circle cx={m} cy={m} r={r} fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
        style={{ strokeDasharray: `${clamp(pct) * c} ${c}` }} transform={`rotate(-90 ${m} ${m})`} />
      <text className="big" x={m} y={m + 4} textAnchor="middle">{big}</text>
      <text className="sub" x={m} y={m + 22} textAnchor="middle">{sub}</text>
    </svg>
  );
}

export function Legend({ items }) {
  const tot = items.reduce((a, i) => a + i.v, 0) || 1;
  return (
    <div className="legend">
      {items.map((i) => (
        <span key={i.label}><i className="dot" style={{ background: i.color }} />{i.label} {Math.round((i.v / tot) * 100)}%</span>
      ))}
    </div>
  );
}

export function Donut({ items, big, sub, size = 150 }) {
  const tot = items.reduce((a, i) => a + i.v, 0), r = size / 2 - 12, c = 2 * Math.PI * r, m = size / 2;
  let off = 0;
  return (
    <svg className="ring" viewBox={`0 0 ${size} ${size}`} style={{ width: size, height: size }} role="img" aria-label="Macronutrient split">
      {tot > 0 ? items.map((i) => {
        const l = (i.v / tot) * c, el = (
          <circle key={i.label} cx={m} cy={m} r={r} fill="none" stroke={i.color} strokeWidth="18"
            strokeDasharray={`${l} ${c - l}`} strokeDashoffset={-off} transform={`rotate(-90 ${m} ${m})`}>
            <title>{i.label}: {Math.round((i.v / tot) * 100)}%</title>
          </circle>);
        off += l;
        return el;
      }) : <circle cx={m} cy={m} r={r} fill="none" stroke="var(--track)" strokeWidth="18" />}
      <text className="big" style={{ fontSize: 22 }} x={m} y={m + 4} textAnchor="middle">{big}</text>
      <text className="sub" x={m} y={m + 20} textAnchor="middle">{sub}</text>
    </svg>
  );
}

export function HBar({ label, val, target, unit = "", limit = false }) {
  const pct = target ? val / target : 0;
  const col = limit ? (pct > 1 ? "var(--bad)" : pct > 0.8 ? "var(--warn)" : "var(--good)") : pct < 0.5 ? "var(--warn)" : "var(--good)";
  return (
    <div className="hb">
      <div className="hbt">
        <span>{label}</span>
        <span className="mute">{fmt(val)}{unit} / {limit ? "max " : ""}{fmt(target)}{unit} · {Math.round(pct * 100)}%</span>
      </div>
      <div className="trk"><div className="fil" style={{ width: `${Math.min(100, pct * 100)}%`, background: col }} /></div>
    </div>
  );
}

export function Stack({ items }) {
  const tot = items.reduce((a, i) => a + i.v, 0) || 1;
  return (
    <>
      <div className="stack" role="img" aria-label={items.map((i) => `${i.label} ${Math.round((i.v / tot) * 100)}%`).join(", ")}>
        {items.map((i) => <div key={i.label} title={`${i.label} ${Math.round((i.v / tot) * 100)}%`} style={{ width: `${(i.v / tot) * 100}%`, background: i.color }} />)}
      </div>
      <Legend items={items} />
    </>
  );
}

const short = (d) => new Date(d + "T12:00:00").toLocaleDateString(undefined, { weekday: "short" }).slice(0, 3);
const long = (d) => new Date(d + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
export const dayLabel = long;

export function WeekBars({ days, target }) {
  const W = 560, H = 210, pl = 34, pb = 26, pt = 16, bw = (W - pl) / days.length;
  const max = Math.max(target * 1.3, ...days.map((d) => d.totals.kcal));
  const y = (v) => pt + (H - pt - pb) * (1 - v / max);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="Daily calories for the last 7 days against target">
      {[0, 0.5, 1].map((f) => {
        const v = Math.round((max * f) / 100) * 100;
        return <g key={f}><line x1={pl} x2={W} y1={y(v)} y2={y(v)} stroke="var(--line)" /><text x={pl - 5} y={y(v) + 4} fontSize="10" textAnchor="end" fill="var(--mute)">{v}</text></g>;
      })}
      {days.map((d, i) => {
        const k = d.totals.kcal, x = pl + i * bw + bw * 0.2, w = bw * 0.6, r = k / target;
        const col = k === 0 ? "var(--track)" : Math.abs(1 - r) <= 0.12 ? "var(--good)" : r > 1 ? "var(--warn)" : "var(--p)";
        return (
          <g key={d.day}>
            <rect x={x} y={y(k)} width={w} height={Math.max(0, H - pb - y(k))} rx="4" fill={col}><title>{long(d.day)}: {Math.round(k)} kcal</title></rect>
            {k > 0 && <text x={x + w / 2} y={y(k) - 4} fontSize="10" textAnchor="middle" fill="var(--mute)">{Math.round(k)}</text>}
            <text x={x + w / 2} y={H - 8} fontSize="11" textAnchor="middle" fill="var(--mute)">{short(d.day)}</text>
          </g>
        );
      })}
      <line x1={pl} x2={W} y1={y(target)} y2={y(target)} stroke="var(--ink)" strokeDasharray="5 4" opacity=".55" />
      <text x={W} y={y(target) - 4} fontSize="10" textAnchor="end" fill="var(--mute)">target {target}</text>
    </svg>
  );
}

export function WeightLine({ points, goal }) {
  if (!points.length) return null;
  const W = 560, H = 190, pl = 38, pb = 24, pt = 12, pr = 12;
  const ds = points.map((p) => new Date(p.day + "T12:00:00").getTime());
  const t0 = ds[0], t1 = Math.max(ds[ds.length - 1], t0 + 6 * 864e5);
  const ws = points.map((p) => p.kg).concat(goal ? [goal] : []);
  const lo = Math.floor(Math.min(...ws) - 1), hi = Math.ceil(Math.max(...ws) + 1);
  const x = (t) => pl + ((t - t0) / (t1 - t0)) * (W - pl - pr), y = (v) => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
  const fmtD = (t) => new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="Weight over time">
      {[lo, (lo + hi) / 2, hi].map((v) => <g key={v}><line x1={pl} x2={W - pr} y1={y(v)} y2={y(v)} stroke="var(--line)" /><text x={pl - 5} y={y(v) + 4} fontSize="10" textAnchor="end" fill="var(--mute)">{Math.round(v * 10) / 10}</text></g>)}
      {goal && <><line x1={pl} x2={W - pr} y1={y(goal)} y2={y(goal)} stroke="var(--good)" strokeDasharray="5 4" /><text x={W - pr} y={y(goal) - 4} fontSize="10" textAnchor="end" fill="var(--good)">goal {goal} kg</text></>}
      <polyline fill="none" stroke="var(--brand)" strokeWidth="2.5" strokeLinejoin="round" points={points.map((p, i) => `${x(ds[i])},${y(p.kg)}`).join(" ")} />
      {points.map((p, i) => <circle key={p.day} cx={x(ds[i])} cy={y(p.kg)} r="4" fill="var(--brand)" stroke="var(--card)" strokeWidth="2"><title>{fmtD(ds[i])}: {p.kg} kg</title></circle>)}
      <text x={pl} y={H - 6} fontSize="10" fill="var(--mute)">{fmtD(t0)}</text>
      <text x={W - pr} y={H - 6} fontSize="10" textAnchor="end" fill="var(--mute)">{fmtD(ds[ds.length - 1])}</text>
    </svg>
  );
}

export function ScoreLine({ days }) {
  const W = 560, H = 170, pl = 30, pb = 24, pt = 10, step = (W - pl - 20) / (days.length - 1 || 1);
  const x = (i) => pl + 10 + i * step, y = (v) => pt + (H - pt - pb) * (1 - v / 100);
  const segs = [];
  let cur = [];
  days.forEach((d, i) => { if (d.score == null) { if (cur.length) segs.push(cur); cur = []; } else cur.push(`${x(i)},${y(d.score)}`); });
  if (cur.length) segs.push(cur);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="Health score over the last 7 days">
      {[0, 50, 80, 100].map((v) => <g key={v}><line x1={pl} x2={W} y1={y(v)} y2={y(v)} stroke="var(--line)" /><text x={pl - 5} y={y(v) + 4} fontSize="10" textAnchor="end" fill="var(--mute)">{v}</text></g>)}
      {segs.filter((s) => s.length > 1).map((s, i) => <polyline key={i} fill="none" stroke="var(--brand)" strokeWidth="2.5" points={s.join(" ")} />)}
      {days.map((d, i) => (
        <g key={d.day}>
          {d.score != null && <>
            <circle cx={x(i)} cy={y(d.score)} r="5" fill={scoreCol(d.score)} stroke="var(--card)" strokeWidth="2"><title>{long(d.day)}: score {d.score}</title></circle>
            <text x={x(i)} y={y(d.score) - 9} fontSize="10" textAnchor="middle" fill="var(--mute)">{d.score}</text>
          </>}
          <text x={x(i)} y={H - 7} fontSize="11" textAnchor="middle" fill="var(--mute)">{short(d.day)}</text>
        </g>
      ))}
    </svg>
  );
}
