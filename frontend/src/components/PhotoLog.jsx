import React, { useRef, useState } from "react";
import { api } from "../api.js";
import { Camera, Minus, Plus, RotateCcw, X } from "lucide-react";
import { FoodIcon } from "../icons.jsx";
import { fmt } from "../util.js";

async function toJpegBase64(file, max = 1280) {
  const bmp = await createImageBitmap(file);
  const s = Math.min(1, max / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.round(bmp.width * s);
  c.height = Math.round(bmp.height * s);
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  return { b64: c.toDataURL("image/jpeg", 0.82).split(",")[1], url: c.toDataURL("image/jpeg", 0.5) };
}

export default function PhotoLog({ enabled, date, meal, bump, toast, onDone }) {
  const input = useRef(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [preview, setPreview] = useState("");
  const [items, setItems] = useState(null);
  const [notes, setNotes] = useState("");

  if (!enabled) {
    return <div className="empty"><Camera size={32} strokeWidth={1.6} aria-hidden="true" /><br />Photo logging uses Claude and needs <code>ANTHROPIC_API_KEY</code> on the server.<br />Ask the app owner to enable it. Search, barcode and saved meals still work.</div>;
  }

  async function pick(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true); setErr(""); setItems(null);
    try {
      const { b64, url } = await toJpegBase64(file);
      setPreview(url);
      const r = await api("/api/photo", { method: "POST", body: { media_type: "image/jpeg", image_b64: b64 } });
      setItems(r.items); setNotes(r.notes);
      if (!r.items.length) setErr("I couldn't spot any food in that photo. Try a closer, brighter shot.");
    } catch (ex) { setErr(ex.message); } finally { setBusy(false); e.target.value = ""; }
  }
  const upd = (i, patch) => setItems(items.map((it, j) => (j === i ? { ...it, ...patch } : it)));

  async function confirm() {
    setBusy(true);
    try {
      await api("/api/photo/confirm", { method: "POST", body: { day: date, meal, items } });
      toast(`Added ${items.length} item${items.length > 1 ? "s" : ""} to ${meal}`); bump(); onDone();
    } catch (ex) { setErr(ex.message); } finally { setBusy(false); }
  }

  return (
    <div>
      <input ref={input} type="file" accept="image/*" capture="environment" hidden onChange={pick} />
      {!items && (
        <div className="dz" onClick={() => !busy && input.current.click()} role="button" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && input.current.click()}>
          {busy ? <><span className="spin" /> Claude is looking at your meal…</> : <><Camera size={40} color="var(--brand)" strokeWidth={1.7} aria-hidden="true" /><b>Take or choose a photo of your meal</b><span className="small">Claude identifies the foods and estimates portions. You review before saving.</span></>}
        </div>
      )}
      {preview && items && <img className="preview" src={preview} alt="Your meal" />}
      {err && <div className="err" style={{ marginTop: 10 }} role="alert">{err}</div>}
      {items && items.length > 0 && (
        <>
          <p className="small mute" style={{ margin: "10px 0 0" }}>AI estimate. Adjust portions or remove anything wrong. {notes}</p>
          {items.map((it, i) => (
            <div className="item" key={i}>
              <FoodIcon name={it.name} grp={it.grp || "other"} />
              <div className="nm">
                <input className="full" style={{ padding: "4px 8px" }} value={it.name} onChange={(e) => upd(i, { name: e.target.value })} aria-label="Food name" />
                <div className="small mute">{it.serving} · {Math.round(it.kcal * it.qty)} kcal · P{fmt(it.p * it.qty)} C{fmt(it.c * it.qty)} F{fmt(it.f * it.qty)}</div>
              </div>
              <button className="iconbtn" onClick={() => upd(i, { qty: Math.max(0.5, it.qty - 0.5) })} aria-label="Less"><Minus size={15} aria-hidden="true" /></button>
              <span style={{ minWidth: 24, textAlign: "center" }}>{it.qty}</span>
              <button className="iconbtn" onClick={() => upd(i, { qty: it.qty + 0.5 })} aria-label="More"><Plus size={15} aria-hidden="true" /></button>
              <button className="iconbtn" onClick={() => setItems(items.filter((_, j) => j !== i))} aria-label="Remove"><X size={15} aria-hidden="true" /></button>
            </div>
          ))}
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn pri" disabled={busy || !items.length} onClick={confirm}>{busy ? "Saving…" : `Add to ${meal}`}</button>
            <button className="btn" onClick={() => { setItems(null); setPreview(""); setErr(""); }}><RotateCcw size={15} aria-hidden="true" /> Retake</button>
          </div>
        </>
      )}
    </div>
  );
}
