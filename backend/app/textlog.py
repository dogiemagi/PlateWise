"""Free, offline meal-text parser: "2 idli, sambar and a cup of chai" -> foods from our database with quantities.
Works with no AI key. Anything it can't match is reported back (and sent to Claude when AI is enabled)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import scoring

WORD_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "half": 0.5, "quarter": 0.25, "couple": 2}
UNITS = {"cup", "bowl", "glass", "piece", "pcs", "pc", "slice", "plate", "serving", "tbsp", "tsp", "spoon", "scoop", "bar", "small", "medium", "large", "big"}
STOP = {"of", "the", "some", "my", "for", "had", "ate", "i", "have", "i'm", "with", "and", "a", "an", "to", "in"}
SPLIT = re.compile(r",|;|\+|\n|\band\b|\bwith\b|\bplus\b", re.I)


# What most people mean when they only say the generic word.
PREFERRED = {"Whole wheat roti", "Egg, boiled", "White rice", "Curd (yogurt)"}
# Serving labels that are a countable unit; anything else (e.g. "28 g", "100 g grilled") can't be multiplied by a piece count.
COUNTABLE = re.compile(r"piece|slice|egg|medium|small|large|plate|bar\b|scoop|cookie|fruit|burger|pack|bowl|cup|glass|pc|1 \w+$", re.I)


@dataclass
class Parsed:
    query: str
    qty: float
    food: object | None = None
    warn: str | None = None


def _stem(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(s: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z]+", s.lower())]


def parse_qty(chunk: str) -> tuple[float, str]:
    s = chunk.strip().lower()
    m = re.match(r"^(\d+)\s*/\s*(\d+)\s*(.*)$", s)
    if m and int(m.group(2)):
        return _clamp(int(m.group(1)) / int(m.group(2))), m.group(3)
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", s)
    if m:
        return _clamp(float(m.group(1))), m.group(2)
    first, _, rest = s.partition(" ")
    if first in WORD_NUM:
        return _clamp(WORD_NUM[first]), rest
    return 1.0, s


def _clamp(q: float) -> float:
    return min(max(round(q * 4) / 4, 0.25), 20.0)  # quarter-serving steps


def best_match(name: str, foods):
    toks = {t for t in tokens(name) if t not in STOP and t not in UNITS}
    if not toks:
        return None
    best, best_key = None, None
    for f in foods:
        ft = {t for t in tokens(f.name) if t not in STOP}
        inter = len(toks & ft)
        if not inter:
            continue
        cover = inter / len(toks)         # how much of what the user said is explained
        precision = inter / len(ft)       # how specific the food name is
        if cover < 0.5:
            continue
        score = cover * 0.7 + precision * 0.3
        # Ties go to the plain, whole food ("egg" -> boiled egg, not egg curry), then the more nutritious, then the shorter name.
        key = (round(score, 3), f.name in PREFERRED, -f.proc, scoring.nd_score(f), -len(f.name))
        if score >= 0.55 and (best_key is None or key > best_key):
            best, best_key = f, key
    return best


def parse(text: str, foods) -> list[Parsed]:
    out = []
    for raw in SPLIT.split(text):
        raw = raw.strip(" .!?")
        if not raw or len(raw) > 80:
            continue
        qty, rest = parse_qty(raw)
        rest = rest.strip()
        if not rest:
            continue
        food = best_match(rest, foods)
        warn = None
        if food is not None and qty > 4 and not COUNTABLE.search(food.serving):
            # "10 almonds" must not become ten 28 g servings (1,600 kcal). Fall back to one serving and ask the user to check.
            warn = f"You said {qty:g}, but our serving for {food.name} is {food.serving}. I used 1 serving, so please check the portion."
            qty = 1.0
        out.append(Parsed(query=rest, qty=qty, food=food, warn=warn))
    return out[:12]
