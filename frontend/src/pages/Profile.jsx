import React, { useEffect, useState } from "react";
import { Check, Download, Monitor, Moon, Sun, Trash2 } from "lucide-react";
import { api, downloadExport } from "../api.js";
import { MODES, THEMES } from "../theme.js";

const MODE_META = { auto: ["Auto", Monitor], light: ["Light", Sun], dark: ["Dark", Moon] };

export default function Profile({ me, setMe, date, bump, toast, logout, look, setLook }) {
  const [f, setF] = useState(me.profile);
  useEffect(() => setF(me.profile), [me.profile]);
  const g = me.targets;
  const set = (k) => (e) => setF({ ...f, [k]: ["sex", "goal", "condition", "diet"].includes(k) ? e.target.value : k === "goal_wt" && e.target.value === "" ? null : Number(e.target.value) });

  async function save(e) {
    e.preventDefault();
    try {
      const r = await api("/api/profile", { method: "PUT", body: f });
      setMe({ ...me, ...r }); toast("Profile saved"); bump();
    } catch (ex) { toast(ex.message); }
  }
  async function demo() {
    await api("/api/demo", { method: "POST", body: { end: date } }); toast("Sample week loaded"); bump();
  }
  async function wipe() {
    if (!confirm("Permanently delete all your logged food and custom foods? Your account stays.")) return;
    await api("/api/data", { method: "DELETE" }); toast("Data deleted"); bump();
  }
  async function exportData() {
    try { await downloadExport(); toast("Download started"); } catch (ex) { toast(ex.message); }
  }
  async function deleteAccount() {
    const password = prompt("This permanently deletes your account and ALL your data. It cannot be undone.\n\nType your password to confirm:");
    if (!password) return;
    try { await api("/api/account/delete", { method: "POST", body: { password } }); logout(); } catch (ex) { toast(ex.message); }
  }
  const T = [["Calories", g.kcal], ["Protein", g.p + " g"], ["Carbs", g.c + " g"], ["Fat", g.f + " g"], ["Fibre", g.fib + " g"], ["Sugar max", g.sug + " g"], ["Sat. fat max", g.sat + " g"], ["Sodium max", g.na + " mg"], ["Potassium", g.k + " mg"], ["Calcium", g.ca + " mg"], ["Iron", g.fe + " mg"], ["Vitamin C", g.vc + " mg"], ["Water", (g.water / 1000).toFixed(1) + " L"]];
  return (
    <>
      <h1>Profile &amp; targets</h1>
      <div className="grid">
        <section className="card">
          <h2>About you</h2>
          <p className="small mute" style={{ marginTop: -6 }}>{me.email}</p>
          <form className="form" onSubmit={save}>
            <label>Age<input type="number" min="14" max="100" value={f.age} onChange={set("age")} required /></label>
            <label>Sex<select value={f.sex} onChange={set("sex")}><option value="f">Female</option><option value="m">Male</option></select></label>
            <label>Weight (kg)<input type="number" min="30" max="250" step="any" value={f.wt} onChange={set("wt")} required /></label>
            <label>Height (cm)<input type="number" min="120" max="230" step="any" value={f.ht} onChange={set("ht")} required /></label>
            <label>Activity<select value={f.act} onChange={set("act")}>
              <option value="1.2">Sedentary</option><option value="1.375">Light (1-3 days/wk)</option><option value="1.55">Moderate (3-5 days)</option><option value="1.725">Very active</option></select></label>
            <label>Goal<select value={f.goal} onChange={set("goal")}><option value="lose">Lose weight</option><option value="maintain">Maintain</option><option value="gain">Gain / build</option></select></label>
            <label>Goal weight (kg)<input type="number" min="30" max="250" step="any" placeholder="optional" value={f.goal_wt ?? ""} onChange={set("goal_wt")} /></label>
            <label>Eating style<select value={f.diet} onChange={set("diet")}><option value="any">Anything</option><option value="vegetarian">Vegetarian</option><option value="vegan">Vegan</option></select></label>
            <label>Health focus<select value={f.condition} onChange={set("condition")}><option value="none">None</option><option value="diabetes">Blood sugar / diabetes</option><option value="hypertension">Blood pressure</option><option value="heart">Heart health</option></select></label>
            <label style={{ justifyContent: "end" }}><button className="btn pri" type="submit">Save</button></label>
          </form>
          {f.condition !== "none" && <p className="small mute">Targets are adjusted using general dietary guidance for this focus (for example lower sodium for blood pressure). This is not medical advice. Follow your doctor's plan.</p>}
        </section>
        <section className="card">
          <h2>Your daily targets</h2>
          <div className="tgt">{T.map(([l, v]) => <div key={l}>{l}<b>{v}</b></div>)}</div>
          <p className="small mute">Resting burn (BMR) {g.bmr} kcal; with activity {g.tdee} kcal (Mifflin-St Jeor). Goal adjusts calories (-15% lose, +300 gain).</p>
        </section>
        <section className="card wide">
          <h2>Appearance</h2>
          <div className="swatches" role="radiogroup" aria-label="Colour theme">
            {THEMES.map((t) => (
              <button key={t.id} role="radio" aria-checked={look.theme === t.id} className={"swatch" + (look.theme === t.id ? " on" : "")} onClick={() => setLook({ theme: t.id })}>
                <i style={{ background: `linear-gradient(135deg,hsl(${t.h} 78% 26%),hsl(${t.h + 32} 58% 46%))` }}>{look.theme === t.id && <Check size={20} aria-hidden="true" />}</i>
                {t.name}
              </button>
            ))}
          </div>
          <div className="seg" role="radiogroup" aria-label="Light or dark mode">
            {MODES.map((m) => { const [label, Ico] = MODE_META[m]; return (
              <button key={m} role="radio" aria-checked={look.mode === m} className={look.mode === m ? "on" : ""} onClick={() => setLook({ mode: m })}><Ico size={15} aria-hidden="true" />{label}</button>
            ); })}
          </div>
        </section>
        <section className="card wide">
          <h2>Your data</h2>
          <div className="row"><button className="btn" onClick={demo}>Load 7 days sample data</button><button className="btn" onClick={wipe}>Delete all my food data</button><button className="btn" onClick={exportData}><Download size={15} aria-hidden="true" /> Download my data</button><button className="btn" onClick={logout}>Log out</button></div>
          {me.demo ? <p className="small mute">This is a demo account. It will be deleted automatically after 24 hours.</p> : (<>
            <h3>Danger zone</h3>
            <button className="btn" style={{ color: "var(--bad)", borderColor: "var(--bad)" }} onClick={deleteAccount}><Trash2 size={15} aria-hidden="true" /> Delete my account</button>
          </>)}
        </section>
      </div>
    </>
  );
}
