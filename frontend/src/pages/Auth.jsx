import React, { useState } from "react";
import { Camera, HeartPulse, Lock, Sparkles, Stethoscope } from "lucide-react";
import { api, setToken } from "../api.js";
import Footer from "../components/Footer.jsx";
import { Logo } from "../icons.jsx";

const FEATURES = [
  [Camera, <>Log a meal from a photo, a barcode, or a quick search</>],
  [HeartPulse, <>A 0-100 health score that explains <i>why</i></>],
  [Sparkles, <>An AI coach that tells you what to eat next</>],
  [Stethoscope, <>Targets that adapt to diabetes, blood pressure or heart health</>],
  [Lock, <>Free, no ads, your data stays yours</>],
];

export default function Auth({ onDone }) {
  const [mode, setMode] = useState("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      const { token } = await api(`/api/auth/${mode}`, { method: "POST", body: { email, password } });
      setToken(token);
      onDone();
    } catch (ex) { setErr(ex.message); } finally { setBusy(false); }
  }

  return (
    <div className="authwrap">
      <div className="authhero">
        <Logo size={40} light />
        <h1>Know if what you eat is actually healthy.</h1>
        <ul>
          {FEATURES.map(([Ico, text], i) => (
            <li className="feat" key={i}><span className="fi"><Ico size={18} aria-hidden="true" /></span><span>{text}</span></li>
          ))}
        </ul>
      </div>
      <div className="authform">
        <div className="card">
          <h2 style={{ fontSize: 22 }}>{mode === "register" ? "Create your account" : "Welcome back"}</h2>
          <form onSubmit={submit}>
            <label className="small mute">Email
              <input className="full" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label className="small mute">Password (8+ characters)
              <input className="full" type="password" required minLength={8} maxLength={72} autoComplete={mode === "login" ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} />
            </label>
            {err && <div className="err" role="alert">{err}</div>}
            <button className="btn pri" style={{ justifyContent: "center" }} disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Start tracking"}</button>
          </form>
          <p className="small mute" style={{ marginBottom: 0 }}>
            {mode === "login" ? "New here? " : "Already have an account? "}
            <button className="chip" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }}>{mode === "login" ? "Create an account" : "Log in"}</button>
          </p>
        </div>
        <Footer disclaimer={false} />
      </div>
    </div>
  );
}
