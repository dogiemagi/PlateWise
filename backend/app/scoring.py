"""Nutrition engine: targets, daily totals, 0-100 health score, verdicts, suggestions.

Pure functions (no DB access) so they are easy to unit test.
General dietary-guideline heuristics, not medical advice.
"""
from __future__ import annotations

KEYS = ["kcal", "p", "c", "f", "fib", "sug", "sat", "na", "k", "ca", "fe", "vc"]
NUT = {"fib": "Fibre", "p": "Protein", "k": "Potassium", "ca": "Calcium", "fe": "Iron", "vc": "Vitamin C"}
MICRO_NAMES = {"k": "Potassium", "ca": "Calcium", "fe": "Iron", "vc": "Vitamin C"}
HINT = {
    "fib": "beans, lentils, oats, vegetables, fruit",
    "p": "eggs, dal, paneer, yogurt, tofu, chicken",
    "k": "banana, spinach, sweet potato, beans",
    "ca": "curd, milk, tofu, paneer",
    "fe": "lentils, spinach, chickpeas (pair with vitamin C)",
    "vc": "orange, papaya, broccoli, tomato",
}
RECOMMENDED_SERVINGS = {"veg": 3, "fruit": 2, "grain": 4, "protein": 3, "dairy": 2, "fat": 1}


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def r1(x: float) -> float:
    return round(x * 10) / 10


def targets(p) -> dict:
    """p: object with age, sex, wt, ht, act, goal."""
    bmr = 10 * p.wt + 6.25 * p.ht - 5 * p.age + (5 if p.sex == "m" else -161)
    tdee = bmr * p.act
    kcal = tdee * 0.85 if p.goal == "lose" else tdee + 300 if p.goal == "gain" else tdee
    kcal = max(1200, int(kcal / 10 + 0.5) * 10)
    prot = int(p.wt * (1.4 if p.goal == "lose" else 1.6 if p.goal == "gain" else 1.2) + 0.5)
    fat = int(0.28 * kcal / 9 + 0.5)
    carb = int(max(0, kcal - prot * 4 - fat * 9) / 4 + 0.5)
    g = {
        "bmr": int(bmr + 0.5), "tdee": int(tdee + 0.5), "kcal": kcal, "p": prot, "f": fat, "c": carb,
        "fib": int(14 * kcal / 1000 + 0.5), "sug": int(0.15 * kcal / 4 + 0.5), "sat": int(0.10 * kcal / 9 + 0.5),
        "na": 2300,
        "k": 3400 if p.sex == "m" else 2600,
        "ca": 1200 if p.age > 50 else 1000,
        "fe": 18 if (p.sex == "f" and p.age <= 50) else 8,
        "vc": 90 if p.sex == "m" else 75,
        "water": int(p.wt * 35 / 50 + 0.5) * 50,  # ml/day, ~35 ml per kg
        "carb_pct": 0.5,
        "condition": getattr(p, "condition", "none") or "none",
    }
    # General dietary-pattern adjustments (DASH, diabetes and heart-healthy guidance). Not medical advice.
    cond = g["condition"]
    if cond == "diabetes":
        g["sug"] = int(0.10 * kcal / 4 + 0.5)          # tighter sugar cap
        g["carb_pct"] = 0.45                            # moderate carbs
        g["fib"] = int(max(g["fib"], 25 if p.sex == "f" else 30))
        g["c"] = int(0.45 * kcal / 4 + 0.5)
        g["f"] = max(0, int((kcal - g["p"] * 4 - g["c"] * 4) / 9 + 0.5))
    elif cond == "hypertension":
        g["na"] = 1500                                  # DASH-style sodium cap
        g["k"] = 3400 if p.sex == "m" else 2600
    elif cond == "heart":
        g["sat"] = int(0.07 * kcal / 9 + 0.5)           # tighter saturated-fat cap
        g["na"] = 2000
    return g


def totals(rows) -> dict:
    """rows: iterable of (entry, food) with entry.qty, entry.meal."""
    t = {"n": 0, "meal": {"breakfast": 0.0, "lunch": 0.0, "dinner": 0.0, "snack": 0.0}, "grp": {}, "procK": {"1": 0.0, "2": 0.0, "3": 0.0}}
    for k in KEYS:
        t[k] = 0.0
    for e, f in rows:
        t["n"] += 1
        for k in KEYS:
            t[k] += getattr(f, k) * e.qty
        t["meal"][e.meal] = t["meal"].get(e.meal, 0.0) + f.kcal * e.qty
        t["grp"][f.grp] = t["grp"].get(f.grp, 0.0) + e.qty
        t["procK"][str(f.proc)] += f.kcal * e.qty
    return t


def evaluate(t: dict, g: dict, goal: str = "maintain", water_ml: int | None = None) -> dict | None:
    if not t["n"]:
        return None
    K = t["kcal"] or 1
    parts: list[dict] = []
    checks: list[dict] = []

    def add(label, pts, mx):
        parts.append({"label": label, "pts": round(pts, 2), "max": mx})

    def chk(s, title, msg):
        checks.append({"s": s, "title": title, "msg": msg})

    goal_txt = ("This slows your weight-loss goal." if goal == "lose"
                else "" if goal == "gain" else "A steady surplus leads to weight gain.")

    # Energy
    r = t["kcal"] / g["kcal"]
    add("Calories vs target", 20 * clamp(1 - abs(1 - r) / 0.45), 20)
    if r < 0.75:
        chk("warn", "Calories are low", f"You've logged {round(t['kcal'])} kcal, {round(r * 100)}% of your {g['kcal']} kcal target. If the day is over, you're under-eating, which can sap energy and muscle. If not, keep logging.")
    elif r > 1.15:
        chk("bad" if r > 1.3 else "warn", "Calories are above target", f"You're {round(t['kcal'] - g['kcal'])} kcal over your {g['kcal']} kcal target. {goal_txt}".strip())
    else:
        chk("good", "Calories are on target", f"{round(t['kcal'])} kcal is within range of your {g['kcal']} kcal target.")

    # Macros
    pr, cp, fp = t["p"] / g["p"], t["c"] * 4 / K, t["f"] * 9 / K
    add("Protein", 6 * clamp(pr), 6)
    add("Carb balance", 4.5 * clamp(1 - max(0, abs(cp - g.get("carb_pct", 0.5)) - 0.1) / 0.2), 4.5)
    add("Fat balance", 4.5 * clamp(1 - max(0, abs(fp - 0.28) - 0.07) / 0.15), 4.5)
    if pr < 0.7:
        chk("warn", "Protein is low", f"{round(t['p'])} g of {g['p']} g. Protein keeps you full and protects muscle. Try {HINT['p']}.")
    else:
        chk("good", "Protein looks good", f"{round(t['p'])} g, {round(pr * 100)}% of your {g['p']} g target.")
    if cp > 0.65:
        chk("warn", "Carb-heavy day", f"{round(cp * 100)}% of calories are from carbs. Swap some refined grains and sweets for protein and veg.")
    if fp > 0.40:
        chk("warn", "Fat-heavy day", f"{round(fp * 100)}% of calories are from fat. Favour nuts, olive oil, fish and avocado over fried food.")

    # Fibre
    fr = t["fib"] / g["fib"]
    add("Fibre", 10 * clamp(fr), 10)
    if fr < 0.8:
        chk("bad" if fr < 0.5 else "warn", "Not enough fibre", f"{r1(t['fib'])} g of {g['fib']} g. Fibre feeds gut bacteria, steadies blood sugar and keeps you full. Add {HINT['fib']}.")
    else:
        chk("good", "Fibre is good", f"{r1(t['fib'])} g, great for digestion and blood sugar.")

    # Limits (full marks at or below the limit, zero at 2x)
    def lim(v, l, mx):
        return mx * clamp(2 - v / l)

    add("Sugar", lim(t["sug"], g["sug"], 7), 7)
    add("Saturated fat", lim(t["sat"], g["sat"], 6), 6)
    add("Sodium", lim(t["na"], g["na"], 7), 7)
    if t["sug"] > g["sug"]:
        chk("bad" if t["sug"] > g["sug"] * 1.5 else "warn", "Sugar is high", f"{round(t['sug'])} g of total sugar (aim under ~{g['sug']} g). Cut sugary drinks and sweets first; whole fruit is fine.")
    else:
        chk("good", "Sugar is under control", f"{round(t['sug'])} g, under the ~{g['sug']} g limit.")
    if t["sat"] > g["sat"]:
        chk("bad" if t["sat"] > g["sat"] * 1.5 else "warn", "Saturated fat is high", f"{r1(t['sat'])} g (limit ~{g['sat']} g). Too much raises LDL cholesterol. Cut fried food, cheese, butter and processed meat.")
    else:
        chk("good", "Saturated fat is fine", f"{r1(t['sat'])} g, within the ~{g['sat']} g limit.")
    if t["na"] > g["na"]:
        chk("bad" if t["na"] > g["na"] * 1.5 else "warn", "Sodium (salt) is high", f"{round(t['na'])} mg vs a {g['na']:,} mg limit. High sodium raises blood pressure. Instant noodles, pizza, fries, pickles and packaged food are the usual causes.")
    else:
        chk("good", "Sodium is within limit", f"{round(t['na'])} mg of {g['na']:,} mg.")

    # Micronutrients
    mic = [(k, t[k] / g[k]) for k in ("k", "ca", "fe", "vc")]
    add("Micronutrients", 15 * sum(clamp(p) for _, p in mic) / 4, 15)
    lk, lp = min(mic, key=lambda x: x[1])
    if lp < 0.5:
        chk("bad" if lp < 0.3 else "warn", f"{MICRO_NAMES[lk]} is your biggest gap", f"Only {round(lp * 100)}% of your daily need. Good sources: {HINT[lk]}.")
    else:
        chk("good", "Vitamins & minerals look decent", f"Potassium, calcium, iron and vitamin C are all at least {round(lp * 100)}% of your need.")

    # Variety
    have = sum(1 for k in ("veg", "fruit", "grain", "protein", "dairy") if t["grp"].get(k, 0) > 0)
    vf = t["grp"].get("veg", 0) + t["grp"].get("fruit", 0)
    add("Food variety", have / 5 * 5 + clamp(vf / 5) * 5, 10)
    if vf < 3:
        chk("bad" if vf < 1.5 else "warn", "Few vegetables & fruit", f"{r1(vf)} servings (aim for 5). They provide most of your vitamins, potassium and fibre.")
    else:
        chk("good", "Vegetables & fruit", f"{r1(vf)} servings. Nice colour on the plate.")

    # Processing
    ult = t["procK"]["3"] / K
    add("Low ultra-processed", 10 * clamp(1 - (ult - 0.1) / 0.4), 10)
    if ult > 0.2:
        chk("bad" if ult > 0.4 else "warn", "Lots of ultra-processed food", f"{round(ult * 100)}% of calories come from chips, fast food, sweets or fizzy drinks. Aim for under 10-20%.")
    else:
        chk("good", "Mostly real food", f"Only {round(ult * 100)}% of calories are ultra-processed.")

    # Hydration is shown as a verdict item but is not part of the 100-point score.
    if water_ml is not None and g.get("water"):
        wr = water_ml / g["water"]
        if wr < 0.5:
            chk("warn", "Drink more water", f"{water_ml} ml of about {g['water']} ml. Even mild dehydration hurts focus and can feel like hunger.")
        else:
            chk("good", "Hydration", f"{water_ml} ml of about {g['water']} ml.")

    total = round(sum(p["pts"] for p in parts))
    grade = ["Excellent", "good"] if total >= 80 else ["Good", "good"] if total >= 65 else ["Fair", "warn"] if total >= 50 else ["Needs work", "bad"]
    return {"total": total, "parts": parts, "checks": checks, "grade": grade}


def nd_score(f) -> int:
    """Nutrient-density score 0-100 for a food (per 100 kcal vs daily values)."""
    kc = max(f.kcal, 20)
    ref = {"fib": 28, "p": 50, "k": 3400, "ca": 1000, "fe": 14, "vc": 80}
    ben = [clamp((getattr(f, k) / kc * 100) / (v / 20)) for k, v in ref.items()]
    pen = [clamp((val / kc * 100) / (lim / 20)) for val, lim in ((f.na, 2300), (f.sug, 50), (f.sat, 20))]
    s = 100 * sum(ben) / 6 - 25 * sum(pen) / 3
    s *= {1: 1.0, 2: 0.9, 3: 0.65}.get(f.proc, 1.0)
    return int(round(clamp(s, 0, 100)))


def eat_next(t: dict, g: dict, foods) -> list[dict]:
    gaps = sorted(((k, t[k] / g[k]) for k in NUT if t[k] / g[k] < 0.7), key=lambda x: x[1])[:3]
    out = []
    for k, pct in gaps:
        cands = [f for f in foods if f.proc < 3 and getattr(f, k) > 0]
        cands.sort(key=lambda f: (getattr(f, k) / g[k]) / (f.kcal / 150 + 0.5), reverse=True)
        out.append({"k": k, "label": NUT[k], "pct": round(pct, 3), "foods": [{"id": f.id, "name": f.name} for f in cands[:3]]})
    return out
