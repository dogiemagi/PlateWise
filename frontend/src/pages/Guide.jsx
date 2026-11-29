import React, { useState } from "react";
import { api } from "../api.js";
import { useDebounced, useFetch } from "../hooks.js";
import { Plus } from "lucide-react";
import { FoodIcon } from "../icons.jsx";
import { fmt } from "../util.js";

const FILTERS = [["best", "Healthiest overall"], ["fib", "High fibre"], ["p", "High protein"], ["fe", "Iron"], ["ca", "Calcium"], ["vc", "Vitamin C"], ["k", "Potassium"], ["low", "Low calorie"]];
const PROC = { 1: "whole", 2: "processed", 3: "ultra-processed" };

export default function Guide({ date, meal, bump, toast }) {
  const [sort, setSort] = useState("best");
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const { data: foods } = useFetch("/api/foods", { q: dq, sort, limit: 30 });
  async function log(id) {
    await api("/api/entries", { method: "POST", body: { day: date, meal, food_id: id, qty: 1 } });
    toast("Logged to " + meal); bump();
  }
  return (
    <>
      <h1>Food guide</h1>
      <p className="mute" style={{ marginTop: 0 }}>Ranked by <b>nutrient density</b>: vitamins, minerals, fibre and protein per calorie, minus sugar, saturated fat and salt, with a penalty for processed foods.</p>
      <div className="card">
        <input type="search" className="full" placeholder="Filter foods..." value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="chips">{FILTERS.map(([id, l]) => <button key={id} className={"chip" + (id === sort ? " on" : "")} onClick={() => setSort(id)}>{l}</button>)}</div>
        {(foods || []).map((f) => (
          <div className="item" key={f.id}>
            <FoodIcon name={f.name} grp={f.grp || "other"} />
            <span className={"nd " + (f.nd >= 60 ? "hi" : f.nd >= 35 ? "mid" : "lo")} title="Nutrient density score">{f.nd}</span>
            <div className="nm"><b>{f.name}</b> <span className="pill">{PROC[f.proc]}</span>
              <div className="small mute">{f.serving} · {Math.round(f.kcal)} kcal · fibre {fmt(f.fib)} g · protein {fmt(f.p)} g · iron {fmt(f.fe)} mg · Ca {Math.round(f.ca)} mg · vit C {Math.round(f.vc)} mg</div></div>
            <button className="btn sm pri" onClick={() => log(f.id)}><Plus size={14} aria-hidden="true" />Log</button>
          </div>
        ))}
        {foods && !foods.length && <div className="empty">No match.</div>}
      </div>
    </>
  );
}
