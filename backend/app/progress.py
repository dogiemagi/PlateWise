"""Exercise energy, weight trend and streak/badge logic (pure functions)."""
from __future__ import annotations

import re
from datetime import date, timedelta

# MET values from the Compendium of Physical Activities (rounded). kcal = MET x kg x hours.
ACTIVITIES = {
    "walking": ("Walking (easy)", 3.5), "brisk_walk": ("Brisk walk", 4.5), "jogging": ("Jogging", 7.0), "running": ("Running", 9.8),
    "cycling": ("Cycling", 7.5), "swimming": ("Swimming", 6.0), "yoga": ("Yoga", 2.5), "strength": ("Strength training", 5.0),
    "hiit": ("HIIT", 8.0), "dance": ("Dance / Zumba", 5.5), "badminton": ("Badminton", 5.5), "football": ("Football", 7.0),
    "cricket": ("Cricket", 4.8), "stairs": ("Climbing stairs", 8.0), "housework": ("Housework", 3.0),
}
EAT_BACK = 0.5  # only half of the burn is added to the food budget: exercise estimates are rough, so we stay conservative


def burn_kcal(activity: str, minutes: int, weight_kg: float) -> int:
    met = ACTIVITIES[activity][1]
    return round(met * weight_kg * minutes / 60)


def weight_trend(points: list[tuple[date, float]], goal: float | None, today: date) -> dict:
    """points sorted by date. Linear trend over the last 28 days; ETA only if the trend moves toward the goal."""
    out = {"current": None, "start": None, "change": None, "per_week": None, "goal": goal, "eta": None, "to_go": None}
    if not points:
        return out
    out["start"], out["current"] = points[0][1], points[-1][1]
    out["change"] = round(out["current"] - out["start"], 1)
    recent = [(d, w) for d, w in points if (today - d).days <= 28]
    if len(recent) >= 3 and (recent[-1][0] - recent[0][0]).days >= 7:
        xs = [(d - recent[0][0]).days for d, _ in recent]
        ys = [w for _, w in recent]
        n, mx, my = len(xs), sum(xs) / len(xs), sum(ys) / len(ys)
        den = sum((x - mx) ** 2 for x in xs)
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0  # kg per day
        out["per_week"] = round(slope * 7, 2)
        if goal:
            gap = goal - out["current"]
            out["to_go"] = round(gap, 1)
            if abs(gap) < 0.2:
                out["eta"] = today.isoformat()
            elif slope * gap > 0 and abs(slope) >= 0.005:
                days = gap / slope
                if days <= 730:
                    out["eta"] = (today + timedelta(days=round(days))).isoformat()
    elif goal:
        out["to_go"] = round(goal - out["current"], 1)
    return out


def streaks(days: set[date], today: date) -> tuple[int, int]:
    """(current, best) consecutive logging days. A streak stays alive if you logged yesterday but not yet today."""
    best = run = 0
    prev = None
    for d in sorted(days):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d
    cur, d = 0, today if today in days else today - timedelta(days=1)
    while d in days:
        cur += 1
        d -= timedelta(days=1)
    return cur, best


def badges(cur: int, best: int, total_days: int, best_score: int, good_days: int, water_days: int, veg_days: int, weight_logs: int) -> list[dict]:
    spec = [
        ("streak3", "3-day streak", "Log food 3 days in a row", best >= 3),
        ("streak7", "7-day streak", "A full week of logging", best >= 7),
        ("streak30", "30-day streak", "A month of consistency", best >= 30),
        ("score80", "Healthy day", "Score 80+ on a day", best_score >= 80),
        ("good5", "Five good days", "Five days scoring 70+", good_days >= 5),
        ("water3", "Hydration hero", "Hit your water goal 3 days", water_days >= 3),
        ("veg5", "Veg & fruit lover", "5+ veg and fruit servings in a day", veg_days >= 1),
        ("weight3", "Progress tracker", "Log your weight 3 times", weight_logs >= 3),
        ("days20", "Committed", "Log on 20 different days", total_days >= 20),
    ]
    return [{"id": i, "label": l, "desc": d, "earned": bool(e)} for i, l, d, e in spec]


MEAL_RE = re.compile(r"breakfast|lunch|dinner|supper|snack|\beat\b|hungry|\bmeal\b|recipe|menu|suggest|\bideas?\b|what should|what to|what can i|\bnext\b")
FOLLOWUP_RE = re.compile(r"vegetarian|vegan|\bveg\b|light|protein|indian|western|another|different|\belse\b|\bsame\b|\bmore\b|instead|other|alternative|option")
AGAIN_RE = re.compile(r"another|different|\belse\b|other|alternative|more option|instead|something new")


def chat_fallback(question: str, ev: dict | None, nxt: list, totals: dict, g: dict, foods=(), diet: str = "any", prev: list[str] | None = None,
                  hour: int | None = None) -> str:
    """Rule-based answers used when no AI key is configured, so the chat is never a dead end.
    Meal questions ("what should I have for dinner? Indian") get real dishes that fit the calories left and the gaps in your day.
    `prev` = the user's earlier messages, so follow-ups like "same but vegetarian" or "another one" keep their context."""
    from . import mealplan

    q = question.lower()
    meal_word = MEAL_RE.search(q)
    if not meal_word and FOLLOWUP_RE.search(q):
        earlier = [m.lower() for m in (prev or [])]
        for i in range(len(earlier) - 1, -1, -1):
            if MEAL_RE.search(earlier[i]):
                # Carry the whole thread forward, from the original meal request through every tweak since
                # ("dinner" -> "vegetarian and light" -> "another one" must stay vegetarian and light).
                q, meal_word = " ".join(earlier[i:]) + " " + q, True
                break
    if meal_word and foods:
        meal = mealplan.detect_meal(q, totals["meal"], hour)
        cuisine, dv = mealplan.detect_cuisine(q), mealplan.detect_diet(q, diet)
        options, target = mealplan.suggest(meal, cuisine, dv, g["kcal"], totals["kcal"], totals, g, foods,
                                           light=bool(re.search(r"light|low.?cal|lighter|less", q)), high_protein="protein" in q,
                                           offset=2 if AGAIN_RE.search(question.lower()) else 0)
        head_txt = ("You haven't logged anything yet, so I used your full-day budget. " if not ev else
                    (f"Your day is low on {' and '.join(x['label'].lower().replace('vitamin c', 'vitamin C') for x in nxt[:2])}. " if nxt else ""))
        named = bool(re.search(r"indian|desi|western|continental|global|international|pasta|sandwich|italian|american", q))
        return head_txt + mealplan.describe(meal, cuisine, dv, options, target, explicit=named)
    if not ev:
        return "Log something first and I can answer based on your day. Meanwhile, a good default plate is half veg, a quarter protein and a quarter whole grains."
    bad = [c for c in ev["checks"] if c["s"] != "good"]
    for key, words in (("sodium", ("sodium", "salt")), ("sugar", ("sugar", "sweet")), ("fibre", ("fibre", "fiber")), ("protein", ("protein",)),
                       ("water", ("water", "hydrat", "drink")), ("fat", ("fat",)), ("calor", ("calorie", "kcal"))):
        if any(w in q for w in words):
            hit = next((c for c in ev["checks"] if key in c["title"].lower() or (key == "water" and "hydrat" in c["title"].lower())), None)
            if hit:
                return f"{hit['title']}: {hit['msg']}"
    if any(w in q for w in ("score", "why", "low", "better", "improve")):
        if bad:
            return f"Your score is {ev['total']}/100. Biggest things to fix: " + " ".join(f"{c['title']}." for c in bad[:3])
        return f"Your score is {ev['total']}/100 and I don't see red flags. Keep it up!"
    return (f"Your score today is {ev['total']}/100. " + (f"Top thing to work on: {bad[0]['title'].lower()}." if bad else "Nothing needs fixing.")
            + " Ask me for a dinner idea (try “Indian”, “vegetarian” or “light”), or why your score is what it is.")
