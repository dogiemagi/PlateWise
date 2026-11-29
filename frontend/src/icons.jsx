import React from "react";
import {
  AlertTriangle, Apple, Banana, Bean, Beef, Candy, Carrot, Check, Cherry, Citrus, Coffee, CookingPot, Cookie, Croissant, CupSoda,
  Dessert, Donut, Droplet, Drumstick, Dumbbell, Egg, EggFried, Fish, Flame, GlassWater, Grape, IceCreamCone, Leaf, Milk, Moon,
  Nut, Pizza, Popcorn, Salad, Sandwich, Soup, Sprout, Sun, Sunrise, Triangle, Utensils, Wheat, X,
} from "lucide-react";
import { matchFood } from "./foodIcons.js";

const BY_NAME = {
  Apple, Banana, Bean, Beef, Candy, Carrot, Cherry, Citrus, Coffee, CookingPot, Cookie, Croissant, CupSoda, Dessert, Donut, Droplet,
  Drumstick, Dumbbell, Egg, EggFried, Fish, Flame, GlassWater, Grape, IceCreamCone, Leaf, Milk, Nut, Pizza, Popcorn, Salad,
  Sandwich, Soup, Sprout, Triangle, Utensils, Wheat,
};

// One consistent icon language for the whole app (Lucide, 2px stroke).
export const GROUPS = {
  veg: { Icon: Carrot, color: "#2e9e4f", label: "Vegetables" },
  fruit: { Icon: Apple, color: "#e5484d", label: "Fruit" },
  grain: { Icon: Wheat, color: "#c98a1b", label: "Grains" },
  protein: { Icon: Drumstick, color: "#d9622b", label: "Protein & legumes" },
  dairy: { Icon: Milk, color: "#3b82c4", label: "Dairy" },
  fat: { Icon: Nut, color: "#a07a3b", label: "Nuts, seeds & oils" },
  drink: { Icon: CupSoda, color: "#1f9fb5", label: "Drinks" },
  fast: { Icon: Pizza, color: "#d4412b", label: "Fast food" },
  sweet: { Icon: Cookie, color: "#c2478f", label: "Sweets & snacks" },
  other: { Icon: Utensils, color: "#6b7c72", label: "Other" },
};

const MEALS_META = {
  breakfast: { Icon: Sunrise, color: "#e8920c" },
  lunch: { Icon: Sun, color: "#e5a100" },
  dinner: { Icon: Moon, color: "#6b63d6" },
  snack: { Icon: Popcorn, color: "#d9622b" },
};

/** Icon for one specific food (banana, dal, fish, pizza...). Falls back to the food-group icon when nothing fits.
 *  `bare` renders just the coloured glyph (for small chips); otherwise a tinted rounded tile. */
export function FoodIcon({ name, grp = "other", size = 20, bare = false }) {
  const m = matchFood(name);
  const g = GROUPS[grp] || GROUPS.other;
  const I = (m && BY_NAME[m.icon]) || g.Icon;
  const color = m ? m.color : g.color;
  if (bare) return <I size={size} color={color} strokeWidth={2.2} aria-hidden="true" />;
  return <span className="emo" style={{ "--tint": color }}><I size={size} strokeWidth={2.1} aria-hidden="true" /></span>;
}

/** Tinted rounded tile with the food-group icon. `bare` renders just the coloured glyph. */
export function GroupIcon({ grp, size = 20, bare = false }) {
  const g = GROUPS[grp] || GROUPS.other;
  const I = g.Icon;
  if (bare) return <I size={size} color={g.color} strokeWidth={2.2} aria-hidden="true" />;
  return <span className="emo" style={{ "--tint": g.color }} title={g.label}><I size={size} strokeWidth={2.1} aria-hidden="true" /></span>;
}

export function MealIcon({ meal, size = 20 }) {
  const m = MEALS_META[meal] || MEALS_META.snack;
  const I = m.Icon;
  return <span className="emo" style={{ "--tint": m.color }}><I size={size} strokeWidth={2.1} aria-hidden="true" /></span>;
}

/** Status badge used in verdict lists. */
export function StatusIcon({ s }) {
  const I = s === "good" ? Check : s === "warn" ? AlertTriangle : X;
  return <span className={`ic ${s}`} role="img" aria-label={s === "good" ? "good" : s === "warn" ? "warning" : "problem"}><I size={14} strokeWidth={3} aria-hidden="true" /></span>;
}

export function Logo({ size = 30, text = true, light = false }) {
  return (
    <span className={"logo" + (light ? " light" : "")}>
      <span className="logo-mark" style={{ width: size, height: size }}><Leaf size={size * 0.6} strokeWidth={2.4} aria-hidden="true" /></span>
      {text && <span>PlateWise</span>}
    </span>
  );
}
