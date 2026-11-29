import React, { useEffect, useState } from "react";
import { CalendarCheck, Lightbulb, MessageCircle, RefreshCw, Send, Sparkles, Target, ThumbsUp } from "lucide-react";
import { api } from "../api.js";
import { MealIcon, StatusIcon } from "../icons.jsx";
import { MEALS } from "../util.js";
import DateBar from "./DateBar.jsx";

const H = ({ Ico, color, children }) => (
  <h2 style={{ display: "flex", alignItems: "center", gap: 10 }}>
    <span className="emo" style={{ "--tint": color, width: 32, height: 32 }}><Ico size={18} aria-hidden="true" /></span>{children}
  </h2>
);

const SUGGESTIONS = ["What should I eat next?", "Indian dinner ideas", "Vegetarian light lunch", "Why is my score low?", "Is my sodium too high?"];

/** Free chat with your coach about YOUR day. Uses AI when the server has a key, and a rule-based answerer otherwise. */
function Chat({ date, rev }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const end = React.useRef(null);
  useEffect(() => { setMsgs([]); setErr(""); }, [date]);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [msgs, busy]);

  async function send(q) {
    const content = (q ?? text).trim();
    if (!content || busy) return;
    const next = [...msgs, { role: "user", content }];
    setMsgs(next); setText(""); setBusy(true); setErr("");
    try {
      const r = await api("/api/coach/chat", { method: "POST", body: { day: date, hour: new Date().getHours(), messages: next.slice(-9).map(({ role, content }) => ({ role, content })) } });
      setMsgs([...next, { role: "assistant", content: r.reply, ai: r.ai }]);
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <section className="card" style={{ marginTop: 16 }}>
      <h2 style={{ display: "flex", alignItems: "center", gap: 8 }}><MessageCircle size={20} color="var(--brand)" aria-hidden="true" /> Ask your coach <span className="pill">free</span></h2>
      {msgs.length === 0 && <div className="chips">{SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div>}
      <div role="log" aria-live="polite" style={{ display: "grid", gap: 8, margin: "8px 0", maxHeight: 340, overflow: "auto" }}>
        {msgs.map((m, i) => (
          <div key={i} style={{ justifySelf: m.role === "user" ? "end" : "start", maxWidth: "88%", padding: "9px 14px", whiteSpace: "pre-line", borderRadius: 16, background: m.role === "user" ? "var(--brand)" : "var(--track)", color: m.role === "user" ? "var(--on-brand)" : "var(--ink)" }}>
            {m.content}{m.role === "assistant" && m.ai === false && <div className="small mute" style={{ marginTop: 4 }}>Quick answer from your data</div>}
          </div>
        ))}
        {busy && <div className="mute small"><span className="spin" /> Thinking…</div>}
        <div ref={end} />
      </div>
      {err && <div className="err" role="alert">{err}</div>}
      <form className="row" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <input className="full" style={{ flex: 1 }} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask about today's meals, your score, what to eat…" aria-label="Message your coach" />
        <button className="btn pri" disabled={busy || !text.trim()} aria-label="Send"><Send size={16} aria-hidden="true" /></button>
      </form>
    </section>
  );
}

export default function Coach({ date, setDate, rev, me }) {
  const [r, setR] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { setR(null); setErr(""); }, [date, rev]);

  async function ask() {
    setBusy(true); setErr("");
    try { setR(await api("/api/coach", { method: "POST", body: { day: date } })); }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <>
      <DateBar date={date} setDate={setDate} />
      {!r && (
        <div className="coach-hero">
          <h2 style={{ color: "#fff", margin: 0, display: "flex", alignItems: "center", gap: 10 }}><Sparkles size={22} aria-hidden="true" /> Your nutrition coach</h2>
          <p>{me?.ai ? "Claude reviews what you actually ate, explains your score in plain language, and plans tomorrow for you." : "Get a plain-language review of your day and a plan for tomorrow. (AI-written coaching turns on when the server has an Anthropic API key; until then you get the rule-based coach.)"}</p>
          <div className="row" style={{ marginTop: 14 }}>
            <button className="btn" style={{ color: "#0e5a3d" }} onClick={ask} disabled={busy}>{busy ? <><span className="spin" /> Thinking…</> : <><Sparkles size={16} aria-hidden="true" /> Get my coach report</>}</button>
          </div>
          {err && <div style={{ marginTop: 10, background: "rgba(255,255,255,.9)", color: "#b3321f", padding: "8px 12px", borderRadius: 12 }} role="alert">{err}</div>}
        </div>
      )}
      {r && (
        <>
          <div className="coach-hero">
            <div className="row"><span className="pill" style={{ background: "rgba(255,255,255,.2)", color: "#fff", display: "inline-flex", gap: 5, alignItems: "center" }}>{r.ai && <Sparkles size={13} aria-hidden="true" />}{r.ai ? "AI coach" : "Rule-based coach"}</span><span className="sp" /><span style={{ fontWeight: 700 }}>Score {r.score}/100</span></div>
            <p>{r.summary}</p>
            {r.note && <p className="small" style={{ opacity: 0.9 }}>{r.note}</p>}
          </div>
          <div className="grid">
            <section className="card">
              <H Ico={ThumbsUp} color="#16a06b">What went well</H>
              {r.wins?.length ? r.wins.map((w, i) => <div className="chk" key={i}><StatusIcon s="good" /><div>{w}</div></div>) : <div className="mute">Nothing stood out today. Tomorrow is a fresh start.</div>}
            </section>
            <section className="card">
              <H Ico={Target} color="#d4412b">Fix these first</H>
              {r.fixes?.length ? r.fixes.map((f, i) => <div className="chk" key={i}><span className="ic warn">{i + 1}</span><div><b>{f.issue}</b><span className="mute">{f.action}</span></div></div>) : <div className="mute">No fixes needed. Keep it up!</div>}
            </section>
            <section className="card wide">
              <H Ico={CalendarCheck} color="#3b82c4">Suggested plan for tomorrow</H>
              <div className="plan">
                {MEALS.filter((m) => r.tomorrow?.[m]?.length).map((m) => (
                  <div key={m}>
                    <b style={{ display: "flex", alignItems: "center", gap: 8 }}><MealIcon meal={m} size={16} />{m === "snack" ? "Snacks" : m}</b>
                    <ul>{[].concat(r.tomorrow[m]).map((x, i) => <li key={i}>{String(x)}</li>)}</ul>
                  </div>
                ))}
              </div>
              {r.tip && <p style={{ marginBottom: 0, display: "flex", gap: 8, alignItems: "flex-start" }}><Lightbulb size={18} color="#e8a400" style={{ flex: "none", marginTop: 3 }} aria-hidden="true" /><span><b>Tip:</b> {r.tip}</span></p>}
            </section>
          </div>
          <div className="row" style={{ marginTop: 14 }}><button className="btn" onClick={ask} disabled={busy}><RefreshCw size={15} aria-hidden="true" /> {busy ? "Working…" : "Refresh report"}</button></div>
        </>
      )}
      <Chat date={date} rev={rev} />
      <p className="small mute" style={{ marginTop: 16 }}>Coaching is general nutrition guidance, not medical advice.</p>
    </>
  );
}
