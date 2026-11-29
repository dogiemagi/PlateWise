import React, { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken } from "./api.js";
import { defaultMeal, today } from "./util.js";
import Footer from "./components/Footer.jsx";
import Auth from "./pages/Auth.jsx";
import Check from "./pages/Check.jsx";
import Coach from "./pages/Coach.jsx";
import Guide from "./pages/Guide.jsx";
import Profile from "./pages/Profile.jsx";
import Today from "./pages/Today.jsx";
import Trends from "./pages/Trends.jsx";

import { HeartPulse, Home, LogOut, Monitor, Moon, Salad, Sparkles, Sun, TrendingUp, User } from "lucide-react";
import { Logo } from "./icons.jsx";
import { MODES, applyLook, getLook } from "./theme.js";

const NAV = [["today", Home, "Today"], ["check", HeartPulse, "Health"], ["coach", Sparkles, "Coach"], ["trends", TrendingUp, "Trends"], ["guide", Salad, "Foods"], ["profile", User, "Profile"]];
const PAGES = { today: Today, check: Check, coach: Coach, trends: Trends, guide: Guide, profile: Profile };

export default function App() {
  const [authed, setAuthed] = useState(!!getToken());
  const [me, setMe] = useState(null);
  const [view, setView] = useState("today");
  const [date, setDate] = useState(today());
  const [meal, setMeal] = useState(defaultMeal());
  const [rev, setRev] = useState(0);
  const [toastMsg, setToastMsg] = useState("");
  const [look, setLookState] = useState(getLook());
  const setLook = useCallback((patch) => setLookState((l) => { const n = { ...l, ...patch }; applyLook(n); return n; }), []);
  const ModeIcon = { auto: Monitor, light: Sun, dark: Moon }[look.mode];
  const nextMode = () => setLook({ mode: MODES[(MODES.indexOf(look.mode) + 1) % MODES.length] });

  const bump = useCallback(() => setRev((r) => r + 1), []);
  const toast = useCallback((m) => { setToastMsg(m); clearTimeout(toast.t); toast.t = setTimeout(() => setToastMsg(""), 2200); }, []);
  const logout = useCallback(() => { setToken(null); setAuthed(false); setMe(null); }, []);

  useEffect(() => {
    window.addEventListener("pw-logout", logout);
    return () => window.removeEventListener("pw-logout", logout);
  }, [logout]);

  useEffect(() => {
    if (authed) api("/api/me").then(setMe).catch(() => {});
  }, [authed, rev]);

  if (!authed) return <Auth onDone={() => setAuthed(true)} />;

  const ctx = { date, setDate, meal, setMeal, rev, bump, toast, setView, me, setMe, logout, look, setLook };
  const Page = PAGES[view];

  return (
    <>
      {me?.demo && (
        <div className="demobar" role="status">
          <div className="in">
            <span><b>You're in the demo.</b> It has sample data and is deleted after 24 hours. AI features are off.</span>
            <span className="sp" />
            <button className="btn" onClick={logout}>Create a free account</button>
          </div>
        </div>
      )}
      <header className="top">
        <div className="bar">
          <Logo />
          <nav className="tabs" aria-label="Main">
            {NAV.map(([v, Ico, l]) => (
              <button key={v} className={v === view ? "on" : ""} aria-current={v === view ? "page" : undefined}
                onClick={() => { setView(v); window.scrollTo(0, 0); }}><Ico className="ico" size={18} strokeWidth={2.2} aria-hidden="true" />{l}</button>
            ))}
          </nav>
          <button className="iconbtn" style={{ width: 34, height: 34 }} onClick={nextMode} aria-label={`Appearance: ${look.mode}. Click to change`} title={`Appearance: ${look.mode}`}><ModeIcon size={17} aria-hidden="true" /></button>
          <button className="btn sm" onClick={logout} aria-label="Log out"><LogOut size={15} aria-hidden="true" /><span className="hide-sm">Log out</span></button>
        </div>
      </header>
      <main>{me ? <Page {...ctx} /> : <div className="empty"><span className="spin" /> Loading…</div>}</main>
      <Footer />
      <div id="toast" className={toastMsg ? "show" : ""} role="status">{toastMsg}</div>
    </>
  );
}
