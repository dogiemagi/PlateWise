// Appearance: an accent theme (drives one CSS hue) and a light / dark / auto mode. Saved per browser.
export const THEMES = [
  { id: "fresh", name: "Fresh", h: 155 },
  { id: "ocean", name: "Ocean", h: 200 },
  { id: "indigo", name: "Indigo", h: 245 },
  { id: "berry", name: "Berry", h: 305 },
  { id: "sunset", name: "Sunset", h: 18 },
];
export const MODES = ["auto", "light", "dark"];
const KEY = "pw_look";

export function getLook() {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "{}");
    return {
      theme: THEMES.some((t) => t.id === v.theme) ? v.theme : "fresh",
      mode: MODES.includes(v.mode) ? v.mode : "auto",
    };
  } catch {
    return { theme: "fresh", mode: "auto" };
  }
}

export function applyLook({ theme, mode }) {
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.dataset.mode = mode;
  try { localStorage.setItem(KEY, JSON.stringify({ theme, mode })); } catch { /* storage blocked: still applies for this session */ }
  const h = THEMES.find((t) => t.id === theme)?.h ?? 155;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", `hsl(${h} 72% 34%)`);
}
