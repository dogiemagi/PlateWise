import React, { useEffect, useState } from "react";

const SOURCES = {
  usda: ["USDA", "Lab-analysed data from the US Department of Agriculture"],
  off: ["Packaged", "From Open Food Facts (community data from the product label)"],
  ai: ["AI estimate", "Estimated by AI from your photo or description. Check the portion."],
  custom: ["Yours", "A food you created"],
};

/** Shows where a food's numbers come from, so users know how much to trust them. Built-in foods show nothing. */
export function SourceBadge({ source }) {
  const s = SOURCES[source];
  if (!s) return null;
  return <span className="pill" style={{ marginLeft: 6, fontSize: 11, padding: "1px 8px" }} title={s[1]}>{s[0]}</span>;
}

/** Free-typed portion (0.25 steps, e.g. 1.25 cups) committed on blur/Enter. Fixes "there's no 1.25 cup". */
export function QtyInput({ value, onCommit }) {
  const [v, setV] = useState(String(value));
  useEffect(() => setV(String(value)), [value]);
  const commit = () => {
    const n = Math.round(Number(v) * 4) / 4;
    if (!n || n <= 0 || n > 50) { setV(String(value)); return; }
    if (n !== value) onCommit(n);
    setV(String(n));
  };
  return (
    <input type="number" inputMode="decimal" step="0.25" min="0.25" max="50" value={v} aria-label="Servings"
      style={{ width: 62, padding: "4px 6px", textAlign: "center", borderRadius: 10 }}
      onChange={(e) => setV(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
  );
}
