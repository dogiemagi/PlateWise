"""Builds a concrete meal suggestion (real dishes, portions, calories) from the food database.
Used by the chat when no AI key is configured, so "what should I have for dinner? Indian" gets a real answer."""
from __future__ import annotations

import re

# Each combo is [(food name in our database, servings)]. Indian combos first, then global ones.
INDIAN = {
    "breakfast": [
        [("Idli", 2), ("Sambar", 1), ("Coconut chutney", 1)], [("Poha", 1), ("Curd (yogurt)", 1)], [("Dosa", 2), ("Sambar", 1)],
        [("Omelette (2 eggs)", 1), ("Whole wheat roti", 2)], [("Paneer bhurji", 1), ("Whole wheat roti", 1)], [("Moong dal, cooked", 1), ("Whole wheat roti", 1)],
        [("Upma", 1), ("Sambar", 1)], [("Oats, cooked", 1), ("Banana", 1), ("Almonds", 1)], [("Ragi porridge", 1), ("Almonds", 1)],
    ],
    "lunch": [
        [("Brown rice", 1), ("Dal tadka", 1), ("Mixed salad", 1), ("Curd (yogurt)", 1)], [("Whole wheat roti", 2), ("Chole (chickpea curry)", 1), ("Cucumber raita", 1)],
        [("Khichdi", 1), ("Curd (yogurt)", 1), ("Mixed salad", 1)], [("Rajma (kidney beans)", 1), ("Brown rice", 1), ("Mixed salad", 1)],
        [("Whole wheat roti", 2), ("Palak paneer", 1), ("Mixed salad", 1)], [("Whole wheat roti", 2), ("Chicken curry", 1), ("Mixed salad", 1)],
        [("Brown rice", 1), ("Fish curry", 1), ("Cabbage, cooked", 1)], [("Lemon rice", 1), ("Sprouts salad", 1), ("Buttermilk (chaas)", 1)],
    ],
    "dinner": [
        [("Whole wheat roti", 2), ("Dal tadka", 1), ("Mixed veg curry", 1)], [("Whole wheat roti", 2), ("Palak paneer", 1), ("Mixed salad", 1)],
        [("Khichdi", 1), ("Cucumber raita", 1)], [("Whole wheat roti", 2), ("Tandoori chicken", 1), ("Mixed salad", 1)],
        [("Moong dal, cooked", 1), ("Whole wheat roti", 2), ("Okra (bhindi)", 1)], [("Whole wheat roti", 2), ("Egg curry", 1), ("Mixed salad", 1)],
        [("Jowar (millet) roti", 2), ("Fish curry", 1), ("Cabbage, cooked", 1)], [("Whole wheat roti", 2), ("Chole (chickpea curry)", 1), ("Cucumber", 1)],
        [("Whole wheat roti", 2), ("Rajma (kidney beans)", 1), ("Mixed salad", 1)], [("Whole wheat roti", 2), ("Mutton curry", 1), ("Mixed salad", 1)],
    ],
    "snack": [
        [("Roasted chana", 1)], [("Sprouts salad", 1)], [("Buttermilk (chaas)", 1), ("Almonds", 1)], [("Guava", 1)], [("Makhana (fox nuts)", 1)],
        [("Apple", 1), ("Almonds", 1)], [("Greek yogurt", 1), ("Berries, mixed", 1)], [("Banana", 1), ("Peanuts, roasted", 1)],
    ],
}
GLOBAL = {
    "breakfast": [[("Oats, cooked", 1), ("Berries, mixed", 1), ("Almonds", 1)], [("Egg, boiled", 2), ("Whole wheat bread", 1), ("Avocado", 1)], [("Greek yogurt", 1), ("Banana", 1), ("Walnuts", 1)]],
    "lunch": [[("Quinoa", 1), ("Chicken breast", 1), ("Mixed salad", 1)], [("Brown rice", 1), ("Tofu", 1), ("Broccoli", 1)], [("Whole wheat bread", 1), ("Egg, boiled", 2), ("Mixed salad", 1)]],
    "dinner": [[("Salmon", 1), ("Quinoa", 1), ("Broccoli", 1)], [("Chicken breast", 1), ("Sweet potato", 1), ("Mixed salad", 1)], [("Tofu", 1), ("Brown rice", 1), ("Broccoli", 1)]],
    "snack": [[("Apple", 1), ("Almonds", 1)], [("Greek yogurt", 1), ("Berries, mixed", 1)], [("Banana", 1), ("Walnuts", 1)]],
}
SHARE = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.30, "snack": 0.10}  # of the daily calorie budget
MEAT = re.compile(r"chicken|mutton|fish|salmon|prawn|egg|omelette|tandoori|biryani", re.I)
DAIRY = re.compile(r"paneer|curd|yogurt|milk|raita|chaas|buttermilk|lassi|cheese|ghee|butter|egg|omelette", re.I)
NEED_KEYS = ("fib", "p", "k", "ca", "fe", "vc")
LABEL = {"fib": "fibre", "p": "protein", "k": "potassium", "ca": "calcium", "fe": "iron", "vc": "vitamin C"}


def meal_for_hour(hour: int) -> str:
    """The meal that fits the local time of day."""
    if hour < 11:
        return "breakfast"
    if hour < 15:
        return "lunch"
    if hour < 17:
        return "snack"
    if hour < 22:
        return "dinner"
    return "snack"


def detect_meal(q: str, totals_meal: dict, hour: int | None = None) -> str:
    for m, words in (("breakfast", ("breakfast", "morning")), ("lunch", ("lunch", "noon")), ("dinner", ("dinner", "supper", "night", "evening meal")),
                     ("snack", ("snack", "munch", "hungry between", "evening snack"))):
        if any(w in q for w in words):
            return m
    if hour is not None:
        # "What should I eat next?" = the meal that fits the clock. If it's already logged, move on to the next main meal.
        m = meal_for_hour(hour)
        follow = {"breakfast": "lunch", "lunch": "dinner", "dinner": "snack"}
        while totals_meal.get(m) and m in follow:
            m = follow[m]
        return m
    for m in ("breakfast", "lunch", "dinner"):  # no clock available: the first main meal not logged yet
        if not totals_meal.get(m):
            return m
    return "snack"


def detect_cuisine(q: str) -> str:
    if re.search(r"western|continental|global|international|salad bowl|pasta|sandwich|american|italian", q):
        return "global"
    return "indian"  # the app's default audience; also covers an explicit "indian"


def detect_diet(q: str, profile_diet: str) -> str:
    if "vegan" in q:
        return "vegan"
    if re.search(r"\bveg\b|vegetarian|no meat|without meat|pure veg", q):
        return "vegetarian"
    return profile_diet or "any"


def _allowed(name: str, diet: str) -> bool:
    if diet in ("vegetarian", "vegan") and MEAT.search(name):
        return False
    if diet == "vegan" and DAIRY.search(name):
        return False
    return True


def suggest(meal: str, cuisine: str, diet: str, budget: int, eaten: float, totals: dict, g: dict, foods, light: bool = False,
            high_protein: bool = False, how_many: int = 2, offset: int = 0) -> tuple[list[dict], int]:
    by_name = {f.name: f for f in foods if f.owner_id is None}
    remaining = max(0.0, budget - eaten)
    target = min(remaining, budget * SHARE[meal]) if remaining > 0 else budget * SHARE[meal] * 0.5
    target = max(target, 120.0 if meal == "snack" else 250.0)
    if light:
        target *= 0.75
    pool = (INDIAN if cuisine == "indian" else GLOBAL)[meal]  # stay in the cuisine that was asked for
    need = {k: max(0.0, g[k] - totals.get(k, 0.0)) for k in NEED_KEYS}
    scored = []
    for combo in pool:
        if not all(n in by_name and _allowed(n, diet) for n, _ in combo):
            continue
        tot = {k: sum(getattr(by_name[n], k) * q for n, q in combo) for k in ("kcal", *NEED_KEYS)}
        cover = {}
        for k in NEED_KEYS:
            weight = 2.0 if (k == "p" and high_protein) else 1.0
            cover[k] = weight * min(1.0, tot[k] / (0.4 * need[k] + 1e-9)) if need[k] > 0 else 0.0
        fit = 1.0 - min(1.0, abs(tot["kcal"] - target) / max(target, 1.0))
        score = sum(cover.values()) * 0.5 + fit * 3.0
        filled = [LABEL[k] for k in NEED_KEYS if need[k] > 0 and tot[k] >= 0.25 * need[k] and totals.get(k, 0) / max(g[k], 1) < 0.7]
        scored.append((score, combo, tot, filled))
    scored.sort(key=lambda s: -s[0])
    out, used_main = [], set()
    for _, combo, tot, filled in scored:
        main = combo[0][0] if combo[0][0] not in ("Whole wheat roti",) else combo[1][0]
        if main in used_main:  # offer genuinely different options
            continue
        used_main.add(main)
        out.append({"items": [(n, q, by_name[n].serving) for n, q in combo], "kcal": round(tot["kcal"]), "fills": filled[:3]})
        if len(out) >= offset + how_many:
            break
    page = out[offset:offset + how_many] or out[:how_many]  # "another one" past the end wraps to the best options
    return page, round(target)


def describe(meal: str, cuisine: str, diet: str, options: list[dict], target_kcal: int, explicit: bool = True) -> str:
    if not options:
        return f"I couldn't find a {meal} that fits that. Try asking without the diet filter, or use the Describe tab to log what you have."
    style = ("Indian " if cuisine == "indian" else "Western ") if explicit else ""
    veg = {"vegetarian": " (vegetarian)", "vegan": " (vegan)"}.get(diet, "")
    lines = [f"{(style + meal).capitalize()} ideas{veg} to fit about {target_kcal} kcal:"]
    for i, o in enumerate(options, 1):
        dishes = " + ".join(f"{q:g} × {n}" if q != 1 else n for n, q, _ in o["items"])
        why = f"; helps with {', '.join(o['fills'])}" if o["fills"] else ""
        lines.append(f"{i}) {dishes} (about {o['kcal']} kcal{why})")
    lines.append("Say “vegetarian”, “light” or “high protein” and I'll adjust.")
    return "\n".join(lines)
