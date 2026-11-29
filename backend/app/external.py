"""Online food databases: USDA FoodData Central (generic foods) and Open Food Facts (packaged foods + barcodes).

Both are free. USDA works with the shared DEMO_KEY (rate limited); set USDA_API_KEY for a free personal key
from https://fdc.nal.usda.gov/api-key-signup. All calls fail soft: an outage never breaks the rest of the app.
"""
from __future__ import annotations

import asyncio
import os
import re

import httpx

USDA_KEY = os.getenv("USDA_API_KEY", "DEMO_KEY")
UA = {"User-Agent": "PlateWise/1.0 (diet tracker)"}
TIMEOUT = httpx.Timeout(10.0)

GROUP_RULES = [  # first match wins
    ("fast", ("fast food", "pizza", "burger", "fries", "fried")),
    ("sweet", ("chocolate", "candy", "sweet", "dessert", "cookie", "biscuit", "cake", "ice cream", "snack", "chips", "confection", "crisps")),
    ("drink", ("beverage", "drink", "juice", "soda", "tea", "coffee")),
    ("dairy", ("dairy", "milk", "cheese", "yogurt", "yoghurt", "curd")),
    ("protein", ("meat", "poultry", "beef", "pork", "lamb", "fish", "seafood", "egg", "legume", "bean", "lentil", "pulse", "tofu")),
    ("grain", ("cereal", "grain", "bread", "pasta", "rice", "noodle", "baked", "oat", "flour")),
    ("fruit", ("fruit", "berry", "berries")),
    ("veg", ("vegetable", "salad", "greens")),
    ("fat", ("nut", "seed", "oil", "fat")),
]


def guess_group(text: str) -> str:
    t = (text or "").lower()
    for grp, words in GROUP_RULES:
        if any(w in t for w in words):
            return grp
    return "other"


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _r(x: float) -> float:
    return round(x, 1)


# ---------------- USDA ----------------
USDA_IDS = {"kcal": (1008, 2047, 2048), "p": (1003,), "c": (1005,), "f": (1004,), "fib": (1079,), "sug": (2000, 1063),
            "sat": (1258,), "na": (1093,), "k": (1092,), "ca": (1087,), "fe": (1089,), "vc": (1162,)}


def _usda_values(nutrients: dict[int, float]) -> dict:
    out = {}
    for key, ids in USDA_IDS.items():
        out[key] = _r(next((nutrients[i] for i in ids if i in nutrients), 0.0))
    return out


async def usda_search(client: httpx.AsyncClient, q: str) -> list[dict]:
    params = {"query": q, "pageSize": 25, "dataType": "Foundation,SR Legacy", "api_key": USDA_KEY, "requireAllWords": "true"}
    r = await client.get("https://api.nal.usda.gov/fdc/v1/foods/search", params=params)
    r.raise_for_status()
    foods = r.json().get("foods", [])
    if not foods:  # nothing contains every word: fall back to the loose search (ranking below still filters it)
        params["requireAllWords"] = "false"
        r = await client.get("https://api.nal.usda.gov/fdc/v1/foods/search", params=params)
        r.raise_for_status()
        foods = r.json().get("foods", [])
    res = []
    for f in foods:
        nut = {n.get("nutrientId"): _num(n.get("value")) for n in f.get("foodNutrients", [])}
        res.append({"source": "usda", "ref": str(f["fdcId"]), "name": f.get("description", "").strip(), "brand": None,
                    "kcal": _usda_values(nut)["kcal"], "serving": "100 g"})
    return res


async def usda_fetch(client: httpx.AsyncClient, fdc_id: str) -> dict:
    r = await client.get(f"https://api.nal.usda.gov/fdc/v1/food/{fdc_id}", params={"api_key": USDA_KEY})
    r.raise_for_status()
    d = r.json()
    nut = {}
    for n in d.get("foodNutrients", []):
        nid = (n.get("nutrient") or {}).get("id") or n.get("nutrientId")
        if nid is not None:
            nut[nid] = _num(n.get("amount", n.get("value")))
    cat = d.get("foodCategory")
    cat = cat.get("description") if isinstance(cat, dict) else cat
    vals = _usda_values(nut)
    return {"name": (d.get("description") or "USDA food")[:150], "brand": None, "serving": "100 g",
            "source": "usda", "ref": f"usda:{fdc_id}", "grp": guess_group(f"{cat} {d.get('description', '')}"), "proc": 1, **vals}


# ---------------- Open Food Facts ----------------
async def off_search(client: httpx.AsyncClient, q: str) -> list[dict]:
    r = await client.get("https://search.openfoodfacts.org/search", params={"q": q, "page_size": 10, "fields": "code,product_name,brands"})
    r.raise_for_status()
    res = []
    for h in r.json().get("hits", []):
        name = (h.get("product_name") or "").strip()
        if not name or not h.get("code"):
            continue
        brands = h.get("brands")
        brand = ", ".join(brands) if isinstance(brands, list) else brands
        if brand:  # OFF stores brand tags like "xx:pitaya-foods"; show "Pitaya Foods"
            brand = re.sub(r"(^|,\s*)[a-z]{2}:", r"\1", brand).replace("-", " ").title()[:60]
        res.append({"source": "off", "ref": str(h["code"]), "name": name, "brand": brand or None, "kcal": None, "serving": "per serving"})
    return res


async def off_fetch(client: httpx.AsyncClient, code: str) -> dict | None:
    r = await client.get(f"https://world.openfoodfacts.org/api/v2/product/{code}.json",
                         params={"fields": "product_name,brands,nutriments,serving_quantity,serving_size,nova_group,categories_tags"})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    j = r.json()
    if j.get("status") != 1:
        return None
    p = j["product"]
    n = p.get("nutriments") or {}
    grams = _num(p.get("serving_quantity")) or 100.0
    k = grams / 100.0
    g = lambda key: _num(n.get(key))  # noqa: E731 per 100 g
    kcal100 = g("energy-kcal_100g") or g("energy_100g") / 4.184
    sodium_mg = g("sodium_100g") * 1000 or g("salt_100g") / 2.5 * 1000
    if not kcal100 and not g("proteins_100g") and not g("carbohydrates_100g"):
        return {"error": "no_nutrition"}
    nova = int(_num(p.get("nova_group")) or 2)
    serving = (p.get("serving_size") or "").strip() or "100 g"
    if not p.get("serving_quantity"):
        serving = "100 g"
    cats = " ".join(p.get("categories_tags") or [])
    return {
        "name": (p.get("product_name") or "Packaged food")[:150], "brand": (p.get("brands") or "")[:120] or None,
        "serving": serving[:80], "source": "off", "ref": f"off:{code}",
        "grp": guess_group(cats), "proc": 1 if nova == 1 else 3 if nova == 4 else 2,
        "kcal": _r(kcal100 * k), "p": _r(g("proteins_100g") * k), "c": _r(g("carbohydrates_100g") * k), "f": _r(g("fat_100g") * k),
        "fib": _r(g("fiber_100g") * k), "sug": _r(g("sugars_100g") * k), "sat": _r(g("saturated-fat_100g") * k),
        "na": _r(sodium_mg * k), "k": _r(g("potassium_100g") * 1000 * k), "ca": _r(g("calcium_100g") * 1000 * k),
        "fe": _r(g("iron_100g") * 1000 * k), "vc": _r(g("vitamin-c_100g") * 1000 * k),
    }


# ---------------- relevance ----------------
def _stem(w: str) -> str:
    """Crude singulariser so 'strawberry' matches 'strawberries' and 'tomato' matches 'tomatoes'."""
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and (w.endswith("oes") or (w.endswith("es") and w[-3] in "sxz")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _words(s: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", (s or "").lower())]


def rank_results(results: list[dict], q: str, limit: int = 20) -> list[dict]:
    """Keeps only results that contain every word the user typed (or, failing that, at least half of them), most
    specific first. Without this, "dragon fruit" suggests "Candied fruit", and auto-filling from it would be wrong."""
    qw = [w for w in dict.fromkeys(_words(q))]
    if not qw:
        return results[:limit]
    scored = []
    for r in results:
        have = set(_words(f"{r['name']} {r.get('brand') or ''}"))
        cover = sum(w in have for w in qw) / len(qw)
        scored.append((cover, r))
    best = max((c for c, _ in scored), default=0)
    floor = 1.0 if best >= 1.0 else 0.5
    kept = [(c, r) for c, r in scored if c >= floor]
    # full matches first; within them prefer the plain, generic entry (shorter name, whole food over branded)
    kept.sort(key=lambda cr: (-cr[0], cr[1]["source"] != "usda", len(cr[1]["name"])))
    return [r for _, r in kept][:limit]


# ---------------- public helpers ----------------
async def search_online(q: str) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as client:
        results = await asyncio.gather(usda_search(client, q), off_search(client, q), return_exceptions=True)
    out: list[dict] = []
    for name, r in zip(("USDA", "Open Food Facts"), results):
        if isinstance(r, Exception):
            errors.append(f"{name} is unavailable right now")
        else:
            out.extend(r)
    return rank_results(out, q), errors


async def fetch_one(source: str, ref: str) -> dict | None:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as client:
        if source == "usda":
            return await usda_fetch(client, ref)
        if source == "off":
            return await off_fetch(client, ref)
    return None
