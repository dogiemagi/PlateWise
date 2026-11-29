import React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { addDays, today } from "../util.js";

export default function DateBar({ date, setDate }) {
  const label = date === today() ? "Today" : new Date(date + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "short" });
  return (
    <div className="row" style={{ marginBottom: 14 }}>
      <h1>{label}</h1>
      <span className="sp" />
      <button className="iconbtn" style={{ width: 38, height: 38 }} onClick={() => setDate(addDays(date, -1))} aria-label="Previous day"><ChevronLeft size={18} aria-hidden="true" /></button>
      <input type="date" value={date} aria-label="Pick date" onChange={(e) => e.target.value && setDate(e.target.value)} />
      <button className="iconbtn" style={{ width: 38, height: 38 }} onClick={() => setDate(addDays(date, 1))} aria-label="Next day"><ChevronRight size={18} aria-hidden="true" /></button>
    </div>
  );
}
