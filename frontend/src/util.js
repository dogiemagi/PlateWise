export const iso = (d) => {
  const z = new Date(d.getTime() - d.getTimezoneOffset() * 6e4);
  return z.toISOString().slice(0, 10);
};
export const today = () => iso(new Date());
export const addDays = (s, n) => {
  const d = new Date(s + "T12:00:00");
  d.setDate(d.getDate() + n);
  return iso(d);
};
export const fmt = (n) => (n >= 100 ? Math.round(n) : Math.round(n * 10) / 10);
export const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const scoreCol = (s) => (s >= 80 ? "var(--good)" : s >= 50 ? "var(--warn)" : "var(--bad)");
export const GRP = { veg: "Vegetables", fruit: "Fruit", grain: "Grains", protein: "Protein & legumes", dairy: "Dairy", fat: "Nuts, seeds & oils", drink: "Drinks", fast: "Fast food", sweet: "Sweets & snacks", other: "Other" };
export const MEALS = ["breakfast", "lunch", "dinner", "snack"];
export const greeting = () => {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
};
export const defaultMeal = () => {
  const h = new Date().getHours();
  return h < 11 ? "breakfast" : h < 16 ? "lunch" : h < 20 ? "dinner" : "snack";
};
export const macroItems = (t) => [
  { label: "Protein", v: t.p * 4, color: "var(--p)" },
  { label: "Carbs", v: t.c * 4, color: "var(--c)" },
  { label: "Fat", v: t.f * 9, color: "var(--f)" },
];
