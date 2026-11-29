import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useDebounced, useFetch } from "../hooks.js";
import { AlertTriangle, Bookmark, Camera, CirclePlus, Globe, Mic, MicOff, Minus, PenLine, Plus, ScanBarcode, Search, X } from "lucide-react";
import { FoodIcon } from "../icons.jsx";
import { MEALS, fmt } from "../util.js";
import PhotoLog from "./PhotoLog.jsx";
import Scanner, { scanSupported } from "./Scanner.jsx";
import { SourceBadge } from "./small.jsx";

const TABS = [["search", Search, "Search"], ["describe", PenLine, "Describe"], ["custom", CirclePlus, "Custom"], ["scan", ScanBarcode, "Barcode"], ["photo", Camera, "Photo"], ["meals", Bookmark, "My meals"]];

const SR = typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

/** Type or say what you ate: "2 idli, sambar and a cup of chai". Matching is free and offline; AI only fills the gaps. */
function DescribeTab({ date, meal, bump, toast, onDone }) {
  const [text, setText] = useState("");
  const [items, setItems] = useState(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [listening, setListening] = useState(false);
  const rec = useRef(null);

  function toggleMic() {
    if (listening) { rec.current?.stop(); return; }
    const r = new SR();
    r.lang = "en-IN";           // understands Indian English and Hinglish food names well
    r.interimResults = false;
    r.onresult = (e) => setText((t) => (t ? t + ", " : "") + e.results[0][0].transcript);
    r.onerror = (e) => { setErr(e.error === "not-allowed" ? "Microphone permission was blocked." : "Couldn't hear that. Try again or type it."); setListening(false); };
    r.onend = () => setListening(false);
    rec.current = r; setErr(""); setListening(true); r.start();
  }

  async function find() {
    setBusy(true); setErr(""); setNote(""); setItems(null);
    try {
      const r = await api("/api/log-text", { method: "POST", body: { text } });
      setItems([
        ...r.matched.map((m, i) => ({ kind: "db", key: "m" + i, food: m.food, qty: m.qty, warn: m.warn })),
        ...r.ai_items.map((a, i) => ({ kind: "ai", key: "a" + i, ai: a, qty: a.qty, food: { name: a.name, serving: a.serving, grp: a.grp, kcal: a.kcal, source: "ai" } })),
      ]);
      setNote(r.note || "");
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  const upd = (key, patch) => setItems(items.map((i) => (i.key === key ? { ...i, ...patch } : i)));

  async function confirm() {
    setBusy(true); setErr("");
    try {
      for (const it of items.filter((i) => i.kind === "db"))
        await api("/api/entries", { method: "POST", body: { day: date, meal, food_id: it.food.id, qty: it.qty } });
      const ai = items.filter((i) => i.kind === "ai");
      if (ai.length) await api("/api/photo/confirm", { method: "POST", body: { day: date, meal, items: ai.map((i) => ({ ...i.ai, qty: i.qty })) } });
      toast(`Added ${items.length} item${items.length > 1 ? "s" : ""} to ${meal}`); bump(); onDone();
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <>
      <p className="small mute" style={{ marginTop: 0 }}>Say or type your meal, like <i>“2 idli, sambar and a cup of chai”</i>. You review everything before it's saved.</p>
      <div className="row">
        <textarea className="full" rows={2} style={{ flex: 1, minWidth: 200, resize: "vertical" }} maxLength={400} value={text} onChange={(e) => setText(e.target.value)} placeholder="What did you eat?" aria-label="Describe your meal" />
        {SR && <button className={"iconbtn" + (listening ? " on" : "")} style={{ width: 42, height: 42 }} onClick={toggleMic} aria-label={listening ? "Stop listening" : "Speak your meal"}>{listening ? <MicOff size={18} /> : <Mic size={18} />}</button>}
      </div>
      <div className="row" style={{ marginTop: 10 }}><button className="btn pri" disabled={busy || text.trim().length < 2} onClick={find}>{busy && !items ? <><span className="spin" /> Finding…</> : "Find foods"}</button></div>
      {err && <div className="err" role="alert" style={{ marginTop: 8 }}>{err}</div>}
      {note && <div className="small mute" style={{ marginTop: 8 }}>{note}</div>}
      {items && items.length > 0 && (
        <>
          <h3>Review</h3>
          {items.map((it) => (
            <div className="item" key={it.key} style={{ alignItems: "flex-start" }}>
              <FoodIcon name={it.food.name} grp={it.food.grp || "other"} />
              <div className="nm">
                <b>{it.food.name}</b>{it.kind === "ai" ? <SourceBadge source="ai" /> : null}
                <div className="small mute">{it.food.serving} × {it.qty} · {Math.round(it.food.kcal * it.qty)} kcal</div>
                {it.warn && <div className="small" style={{ color: "var(--warn)", display: "flex", gap: 6, marginTop: 2 }}><AlertTriangle size={14} style={{ flex: "none", marginTop: 2 }} aria-hidden="true" />{it.warn}</div>}
              </div>
              <button className="iconbtn" onClick={() => upd(it.key, { qty: Math.max(0.25, it.qty - 0.25) })} aria-label="Less"><Minus size={15} aria-hidden="true" /></button>
              <span style={{ minWidth: 30, textAlign: "center" }}>{it.qty}</span>
              <button className="iconbtn" onClick={() => upd(it.key, { qty: it.qty + 0.25 })} aria-label="More"><Plus size={15} aria-hidden="true" /></button>
              <button className="iconbtn" onClick={() => setItems(items.filter((i) => i.key !== it.key))} aria-label="Remove"><X size={15} aria-hidden="true" /></button>
            </div>
          ))}
          <div className="row" style={{ marginTop: 12 }}><button className="btn pri" disabled={busy} onClick={confirm}>{busy ? "Saving…" : `Add to ${meal}`}</button></div>
        </>
      )}
    </>
  );
}

function FoodRow({ f, onAdd, label = "Add" }) {
  return (
    <div className="item">
      <FoodIcon name={f.name} grp={f.grp || "other"} />
      <div className="nm">
        <b>{f.name}</b>{f.brand ? <span className="mute small"> · {f.brand}</span> : null}<SourceBadge source={f.source} />
        <div className="small mute">{f.serving} · {f.kcal != null ? Math.round(f.kcal) + " kcal" : "tap to load"}{f.p != null ? ` · P${fmt(f.p)} C${fmt(f.c)} F${fmt(f.f)}` : ""}</div>
      </div>
      <button className="btn sm pri" onClick={() => onAdd(f)} aria-label={`Add ${f.name}`}><Plus size={14} aria-hidden="true" />{label}</button>
    </div>
  );
}

const EMPTY = { name: "", serving: "1 serving", kcal: "", p: "", c: "", f: "", fib: "", sug: "", na: "" };
const SRC_LABEL = { usda: "USDA", off: "Open Food Facts" };

function SearchTab({ add, addImported, goCustom }) {
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [foods, setFoods] = useState(null);
  const [foodsQ, setFoodsQ] = useState(null); // which query `foods` answers (avoids acting on stale results)
  const [online, setOnline] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    api("/api/foods", { params: { q: dq, limit: 20 } }).then((d) => { if (live) { setFoods(d); setFoodsQ(dq); } }).catch(() => {});
    return () => { live = false; };
  }, [dq]);
  useEffect(() => setOnline(null), [dq]);

  async function searchOnline(term) {
    setBusy(true);
    try { setOnline(await api("/api/foods/online", { params: { q: term } })); }
    catch (e) { setOnline({ results: [], errors: [e.message] }); }
    finally { setBusy(false); }
  }

  // Nothing in our own list? Search the online databases automatically instead of making the user click.
  useEffect(() => {
    const t = dq.trim();
    if (t.length >= 3 && foodsQ === dq && foods && foods.length === 0 && online === null && !busy) searchOnline(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [foods, foodsQ, dq, online]);

  return (
    <>
      <input type="search" className="full" autoFocus placeholder="Search dal, banana, pineapple, pizza…" value={q} onChange={(e) => setQ(e.target.value)} />
      {!q.trim() && <h3>Healthiest picks</h3>}
      {(foods || []).map((f) => <FoodRow key={f.id} f={f} onAdd={add} />)}
      {busy && <div className="mute small" style={{ padding: "12px 0" }}><span className="spin" /> Not in our list. Searching USDA &amp; Open Food Facts…</div>}
      {q.trim().length >= 2 && foods && foods.length > 0 && !online && (
        <div style={{ marginTop: 10 }}>
          <button className="btn" onClick={() => searchOnline(q.trim())} disabled={busy}><Globe size={16} aria-hidden="true" /> Search USDA &amp; Open Food Facts for “{q.trim()}”</button>
        </div>
      )}
      {online && (
        <div style={{ marginTop: 6 }}>
          <h3>Online results</h3>
          {online.errors.map((e) => <div key={e} className="small err">{e}</div>)}
          {online.results.map((r) => <FoodRow key={r.source + r.ref} f={{ ...r, serving: r.source === "usda" ? "100 g · USDA" : "Open Food Facts" }} onAdd={addImported} />)}
          {!online.results.length && !online.errors.length && <div className="empty small">No matches anywhere. You can create it yourself.</div>}
        </div>
      )}
      {q.trim().length >= 2 && foods && !busy && (
        <div style={{ marginTop: 14 }}>
          <button className="btn" onClick={() => goCustom(q.trim())}><CirclePlus size={16} aria-hidden="true" /> Can't find it? Create “{q.trim()}” as a custom food</button>
        </div>
      )}
    </>
  );
}

/** Create your own food. Typing the name offers database matches that fill every field in one tap. */
function CustomTab({ add, initialName }) {
  const [cf, setCf] = useState({ ...EMPTY, name: initialName || "" });
  const [sugg, setSugg] = useState([]);
  const [filling, setFilling] = useState(false);
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const dName = useDebounced(cf.name, 450);

  useEffect(() => {
    const t = dName.trim();
    if (t.length < 3) { setSugg([]); return; }
    let live = true;
    api("/api/foods/online", { params: { q: t } })
      .then((r) => { if (live) setSugg([...r.results.filter((x) => x.source === "usda").slice(0, 5), ...r.results.filter((x) => x.source === "off").slice(0, 3)]); })
      .catch(() => {});
    return () => { live = false; };
  }, [dName]);

  async function autofill(r) {
    setFilling(true); setNote(""); setErr("");
    try {
      const p = await api("/api/foods/online/preview", { params: { source: r.source, ref: r.ref } });
      const s = (v) => (v == null ? "" : String(v));
      setCf({ name: cf.name.trim() || p.name, serving: p.serving || "100 g", kcal: s(p.kcal), p: s(p.p), c: s(p.c), f: s(p.f), fib: s(p.fib), sug: s(p.sug), na: s(p.na) });
      setSugg([]);
      setNote(`Filled from ${SRC_LABEL[r.source]}: ${p.name} (per ${p.serving}). Adjust any value if yours differs.`);
    } catch (e) { setErr(e.message); } finally { setFilling(false); }
  }

  async function save(e) {
    e.preventDefault();
    setSaving(true); setErr("");
    try {
      const body = { name: cf.name, serving: cf.serving.trim() || "1 serving" };
      Object.keys(cf).filter((k) => k !== "name" && k !== "serving").forEach((k) => { body[k] = Number(cf[k]) || 0; });
      const f = await api("/api/foods", { method: "POST", body });
      await add(f);
      setCf(EMPTY); setNote(""); setSugg([]);
    } catch (ex) { setErr(ex.message); } finally { setSaving(false); }
  }
  const field = (k, label, extra = {}) => (
    <label>{label}<input value={cf[k]} onChange={(e) => setCf({ ...cf, [k]: e.target.value })} type={k === "name" || k === "serving" ? "text" : "number"} min="0" step="any" {...extra} /></label>
  );

  return (
    <>
      <p className="small mute" style={{ marginTop: 0 }}>Add any food that isn't in our list. Type the name and tap a match to <b>auto-fill every field</b>, or enter your own numbers. Only name and calories are required.</p>
      <form className="form" onSubmit={save}>
        {field("name", "Name", { required: true, maxLength: 120, autoFocus: true })}{field("serving", "Serving (e.g. 1 cup, 100 g)", { maxLength: 60 })}
        {(sugg.length > 0 || filling) && (
          <div style={{ gridColumn: "1 / -1" }}>
            <div className="small mute" style={{ marginBottom: 4 }}>{filling ? <><span className="spin" /> Filling…</> : "Auto-fill from a database:"}</div>
            <div className="chips" style={{ margin: 0 }}>
              {sugg.map((r) => <button type="button" key={r.source + r.ref} className="chip" disabled={filling} onClick={() => autofill(r)}>{r.name}{r.brand ? ` · ${r.brand}` : ""} <span className="mute">· {SRC_LABEL[r.source]}</span></button>)}
            </div>
          </div>
        )}
        {note && <div className="small" style={{ gridColumn: "1 / -1", color: "var(--good)" }} role="status">{note}</div>}
        {err && <div className="small err" style={{ gridColumn: "1 / -1" }} role="alert">{err}</div>}
        {field("kcal", "Calories", { required: true })}
        {field("p", "Protein g")}{field("c", "Carbs g")}{field("f", "Fat g")}{field("fib", "Fibre g")}{field("sug", "Sugar g")}{field("na", "Sodium mg")}
        <label style={{ justifyContent: "end" }}><button className="btn pri" type="submit" disabled={saving}>{saving ? "Saving…" : "Save & add"}</button></label>
      </form>
    </>
  );
}

function ScanTab({ add }) {
  const [code, setCode] = useState("");
  const [scanning, setScanning] = useState(scanSupported());
  const [food, setFood] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function lookup(c) {
    setScanning(false); setBusy(true); setErr(""); setFood(null);
    try { setFood(await api(`/api/foods/barcode/${encodeURIComponent(c.trim())}`)); }
    catch (e) { setErr(e.message === "Food not found" ? "Product not found in Open Food Facts. Add it as a custom food." : e.message); }
    finally { setBusy(false); }
  }
  return (
    <>
      {scanning && <Scanner onCode={(c) => { setCode(c); lookup(c); }} />}
      <form className="row" style={{ marginTop: 12 }} onSubmit={(e) => { e.preventDefault(); lookup(code); }}>
        <input className="full" style={{ flex: 1 }} inputMode="numeric" placeholder="Type barcode digits, e.g. 3017620422003" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} />
        <button className="btn pri" disabled={busy || code.length < 6}>{busy ? "…" : "Look up"}</button>
      </form>
      {!scanSupported() && <p className="small mute">Live scanning isn’t supported in this browser (use Chrome or Edge on Android/desktop). Typing the code works everywhere.</p>}
      {!scanning && scanSupported() && !food && <button className="btn sm" style={{ marginTop: 10 }} onClick={() => setScanning(true)}>Scan again</button>}
      {err && <div className="err" style={{ marginTop: 10 }}>{err}</div>}
      {food && <div style={{ marginTop: 10 }}><FoodRow f={food} onAdd={add} /><button className="btn sm" onClick={() => { setFood(null); setCode(""); setScanning(scanSupported()); }}>Scan another</button></div>}
    </>
  );
}

function MealsTab({ day, meal, bump, toast }) {
  const [rev, setRev] = useState(0);
  const { data: meals } = useFetch("/api/meals", {}, rev);
  async function log(m) {
    await api(`/api/meals/${m.id}/log`, { method: "POST", body: { day, meal } });
    toast(`Added “${m.name}”`); bump();
  }
  async function del(m) {
    if (!confirm(`Delete saved meal “${m.name}”?`)) return;
    await api(`/api/meals/${m.id}`, { method: "DELETE" }); setRev(rev + 1);
  }
  if (!meals) return <div className="empty"><span className="spin" /></div>;
  if (!meals.length) return <div className="empty">No saved meals yet.<br />On the Today screen, tap <b>Save as meal</b> under a meal you eat often, then log it in one tap.</div>;
  return meals.map((m) => (
    <div className="item" key={m.id}>
      <span className="emo" style={{ "--tint": "#e8a400" }}><Bookmark size={20} aria-hidden="true" /></span>
      <div className="nm"><b>{m.name}</b><div className="small mute">{m.items.map((i) => i.food.name).join(", ")} · {m.kcal} kcal</div></div>
      <button className="btn sm pri" onClick={() => log(m)}><Plus size={14} aria-hidden="true" />Add</button>
      <button className="iconbtn" onClick={() => del(m)} aria-label={`Delete ${m.name}`}><X size={15} aria-hidden="true" /></button>
    </div>
  ));
}

export default function AddFood({ open, onClose, meal: initialMeal, date, bump, toast, aiEnabled }) {
  const [tab, setTab] = useState("search");
  const [customName, setCustomName] = useState(""); // name carried over from a Search that found nothing
  const goCustom = (name) => { setCustomName(name); setTab("custom"); };
  const [meal, setMeal] = useState(initialMeal);
  useEffect(() => { if (open) { setMeal(initialMeal); setTab("search"); setCustomName(""); } }, [open, initialMeal]);
  useEffect(() => {
    if (!open) return;
    const h = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, onClose]);
  if (!open) return null;

  const add = async (f) => {
    try {
      await api("/api/entries", { method: "POST", body: { day: date, meal, food_id: f.id, qty: 1 } });
      toast(`Added ${f.name}`); bump();
    } catch (e) { toast(e.message); }
  };
  const addImported = async (r) => {
    try {
      const f = await api("/api/foods/import", { method: "POST", body: { source: r.source, ref: r.ref } });
      await add(f);
    } catch (e) { toast(e.message); }
  };

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label="Add food">
        <div className="sheet-h">
          <h2>Add food</h2>
          <select value={meal} onChange={(e) => setMeal(e.target.value)} aria-label="Meal">
            {MEALS.map((m) => <option key={m} value={m}>{m[0].toUpperCase() + m.slice(1)}</option>)}
          </select>
          <button className="iconbtn" onClick={onClose} aria-label="Close"><X size={16} aria-hidden="true" /></button>
        </div>
        <div className="sheet-tabs">{TABS.map(([id, Ico, l]) => <button key={id} className={"chip" + (tab === id ? " on" : "")} onClick={() => setTab(id)}><Ico size={15} aria-hidden="true" />{l}</button>)}</div>
        <div className="sheet-b">
          {tab === "search" && <SearchTab add={add} addImported={addImported} goCustom={goCustom} />}
          {tab === "describe" && <DescribeTab date={date} meal={meal} bump={bump} toast={toast} onDone={onClose} />}
          {tab === "custom" && <CustomTab key={customName} add={add} initialName={customName} />}
          {tab === "scan" && <ScanTab add={add} />}
          {tab === "photo" && <PhotoLog enabled={aiEnabled} date={date} meal={meal} bump={bump} toast={toast} onDone={onClose} />}
          {tab === "meals" && <MealsTab day={date} meal={meal} bump={bump} toast={toast} />}
        </div>
      </div>
    </div>
  );
}
