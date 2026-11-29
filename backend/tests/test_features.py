from datetime import date, timedelta

import pytest

TODAY = date.today()


def new_user(client, email):
    tok = client.post("/api/auth/register", json={"email": email, "password": "password123"}).json()["token"]
    return {"Authorization": "Bearer " + tok}


def test_common_fruits_and_vegetables_are_built_in(client):
    h = new_user(client, "fruit@x.co")
    for name in ("pineapple", "strawberr", "kiwi", "capsicum", "onion", "kale", "drumstick"):
        hits = client.get("/api/foods", headers=h, params={"q": name}).json()
        assert hits and hits[0]["kcal"] > 0, name
    r = client.post("/api/log-text", headers=h, json={"text": "a cup of pineapple and 2 kiwi"}).json()
    assert {m["food"]["name"] for m in r["matched"]} == {"Pineapple", "Kiwi"} and r["unmatched"] == []


def test_online_preview_returns_nutrition_without_saving(client, monkeypatch):
    from app import external
    h = new_user(client, "preview@x.co")

    async def fake_fetch(source, ref):
        return {"name": "Dragon fruit, raw", "brand": None, "serving": "100 g", "source": source, "ref": f"{source}:{ref}", "grp": "fruit", "proc": 1,
                "kcal": 60, "p": 1.2, "c": 13, "f": 0, "fib": 3, "sug": 8, "sat": 0, "na": 0, "k": 270, "ca": 8, "fe": 0.7, "vc": 3}

    monkeypatch.setattr(external, "fetch_one", fake_fetch)
    r = client.get("/api/foods/online/preview", headers=h, params={"source": "usda", "ref": "12345"})
    assert r.status_code == 200 and r.json()["kcal"] == 60 and r.json()["serving"] == "100 g" and "ref" not in r.json()
    assert client.get("/api/foods", headers=h, params={"q": "dragon"}).json() == []  # nothing was saved
    assert client.get("/api/foods/online/preview", headers=h, params={"source": "usda", "ref": "../x"}).status_code == 422

    async def nothing(source, ref):
        return {"error": "no_nutrition"}

    monkeypatch.setattr(external, "fetch_one", nothing)
    assert client.get("/api/foods/online/preview", headers=h, params={"source": "off", "ref": "999"}).status_code == 404


def test_text_logging_matches_foods_offline(client):
    h = new_user(client, "text@x.co")
    r = client.post("/api/log-text", headers=h, json={"text": "2 idli, sambar and a cup of chai, 1/2 banana"}).json()
    got = {m["food"]["name"]: m["qty"] for m in r["matched"]}
    assert got["Idli"] == 2 and "Sambar" in got and got["Banana"] == 0.5
    assert any("chai" in n.lower() for n in got) and r["unmatched"] == []


def test_text_logging_prefers_whole_foods_on_ties_and_reports_unknowns(client):
    h = new_user(client, "text2@x.co")
    r = client.post("/api/log-text", headers=h, json={"text": "egg, zzqx blorp"}).json()
    assert r["matched"][0]["food"]["name"] == "Egg, boiled"  # not "Egg curry"
    assert r["unmatched"] == ["zzqx blorp"] and "couldn't find" in r["note"].lower()


def test_text_logging_never_multiplies_a_weight_serving_by_a_piece_count(client):
    h = new_user(client, "text4@x.co")
    r = client.post("/api/log-text", headers=h, json={"text": "10 almonds, 6 idli, one roti"}).json()
    by = {m["food"]["name"]: m for m in r["matched"]}
    al = by["Almonds"]
    assert al["qty"] == 1 and "check the portion" in al["warn"].lower()  # not ten 28 g servings
    assert by["Idli"]["qty"] == 6 and by["Idli"]["warn"] is None       # a countable serving is fine
    assert "Whole wheat roti" in by                                     # generic "roti" means the common one


def test_text_logging_uses_ai_only_for_leftovers(client, monkeypatch):
    from app import ai
    h = new_user(client, "text3@x.co")
    monkeypatch.setattr(ai, "configured", lambda: True)
    seen = {}

    def fake(text):
        seen["text"] = text
        return {"items": [{"name": "Thepla", "serving": "2 pieces", "kcal": 240, "p": 7, "c": 36, "f": 8, "grp": "grain", "proc": 2}]}

    monkeypatch.setattr(ai, "parse_meal_text", fake)
    r = client.post("/api/log-text", headers=h, json={"text": "banana, 2 thepla"}).json()
    assert seen["text"] == "thepla"  # the banana never went to the AI
    assert r["matched"][0]["food"]["name"] == "Banana" and r["ai_items"][0]["name"] == "Thepla" and r["unmatched"] == []


def test_exercise_raises_budget_by_half_the_burn(client):
    h = new_user(client, "ex@x.co")
    base = client.get("/api/day", headers=h, params={"day": TODAY.isoformat()}).json()
    x = client.post("/api/exercise", headers=h, json={"day": TODAY.isoformat(), "activity": "walking", "minutes": 60}).json()
    assert x["kcal"] == round(3.5 * 65)  # default profile weight 65 kg
    d = client.get("/api/day", headers=h, params={"day": TODAY.isoformat()}).json()
    assert d["burned"] == x["kcal"] and d["bonus"] == round(x["kcal"] * 0.5) and d["budget"] == base["targets"]["kcal"] + d["bonus"]
    assert d["exercise"][0]["label"] == "Walking (easy)"
    assert client.post("/api/exercise", headers=h, json={"day": TODAY.isoformat(), "activity": "ufo", "minutes": 30}).status_code == 422
    assert client.post("/api/exercise", headers=h, json={"day": TODAY.isoformat(), "activity": "yoga", "minutes": 1}).status_code == 422
    assert client.delete(f"/api/exercise/{d['exercise'][0]['id']}", headers=h).status_code == 204
    assert client.get("/api/day", headers=h, params={"day": TODAY.isoformat()}).json()["burned"] == 0


def test_weight_trend_eta_and_profile_sync(client):
    h = new_user(client, "wt@x.co")
    prof = {"age": 30, "sex": "f", "wt": 70, "ht": 165, "act": 1.375, "goal": "lose", "goal_wt": 65}
    assert client.put("/api/profile", headers=h, json=prof).status_code == 200
    for i, kg in enumerate([72, 71.5, 71, 70.5]):  # losing 0.5 kg per week
        client.put("/api/weight", headers=h, json={"day": (TODAY - timedelta(days=21 - 7 * i)).isoformat(), "kg": kg})
    w = client.get("/api/weight", headers=h, params={"today": TODAY.isoformat()}).json()
    t = w["trend"]
    assert t["current"] == 70.5 and t["change"] == -1.5 and -0.6 < t["per_week"] < -0.4
    assert t["goal"] == 65 and t["to_go"] == -5.5 and t["eta"] and t["eta"] > TODAY.isoformat()
    assert client.get("/api/me", headers=h).json()["profile"]["wt"] == 70.5  # targets follow your latest weight
    assert client.put("/api/weight", headers=h, json={"day": TODAY.isoformat(), "kg": 5}).status_code == 422
    assert client.delete(f"/api/weight/{TODAY.isoformat()}", headers=h).status_code == 204


def test_weight_eta_is_withheld_when_trending_away_from_goal(client):
    h = new_user(client, "wt2@x.co")
    client.put("/api/profile", headers=h, json={"age": 30, "sex": "f", "wt": 70, "ht": 165, "act": 1.375, "goal": "lose", "goal_wt": 60})
    for i, kg in enumerate([70, 70.6, 71.2, 71.8]):
        client.put("/api/weight", headers=h, json={"day": (TODAY - timedelta(days=21 - 7 * i)).isoformat(), "kg": kg})
    t = client.get("/api/weight", headers=h, params={"today": TODAY.isoformat()}).json()["trend"]
    assert t["per_week"] > 0 and t["eta"] is None  # never promise a date you're moving away from


def test_streaks_and_badges(client):
    from app import progress
    cur, best = progress.streaks({TODAY, TODAY - timedelta(1), TODAY - timedelta(2), TODAY - timedelta(10)}, TODAY)
    assert (cur, best) == (3, 3)
    assert progress.streaks({TODAY - timedelta(1), TODAY - timedelta(2)}, TODAY)[0] == 2  # alive until the day ends
    assert progress.streaks({TODAY - timedelta(2)}, TODAY)[0] == 0

    h = new_user(client, "streak@x.co")
    fid = client.get("/api/foods", headers=h, params={"q": "banana"}).json()[0]["id"]
    for i in range(3):
        client.post("/api/entries", headers=h, json={"day": (TODAY - timedelta(i)).isoformat(), "meal": "snack", "food_id": fid, "qty": 1})
    s = client.get("/api/streaks", headers=h, params={"today": TODAY.isoformat()}).json()
    assert s["current"] == 3 and s["total_days"] == 3
    earned = {b["id"] for b in s["badges"] if b["earned"]}
    assert "streak3" in earned and "streak7" not in earned


def test_chat_works_without_ai_and_validates_input(client, monkeypatch):
    h = new_user(client, "chat@x.co")
    fid = client.get("/api/foods", headers=h, params={"q": "cola"}).json()[0]["id"]
    client.post("/api/entries", headers=h, json={"day": TODAY.isoformat(), "meal": "lunch", "food_id": fid, "qty": 2})
    ask = lambda text: client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "messages": [{"role": "user", "content": text}]})  # noqa: E731
    r = ask("what should I eat for dinner?").json()
    assert r["ai"] is False and "low" in r["reply"].lower()
    assert "sugar" in ask("is my sugar ok?").json()["reply"].lower()
    bad = client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "messages": [{"role": "assistant", "content": "hi"}]})
    assert bad.status_code == 422
    assert client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "messages": []}).status_code == 422

    from app import ai
    monkeypatch.setattr(ai, "configured", lambda: True)
    monkeypatch.setattr(ai, "chat", lambda ctx, hist: f"AI says hi ({len(hist)} msg, score {ctx['engine_score']})")
    r = ask("hello").json()
    assert r["ai"] is True and r["reply"].startswith("AI says hi (1 msg")


def test_chat_without_ai_suggests_real_meals(client):
    h = new_user(client, "meal@x.co")
    fid = client.get("/api/foods", headers=h, params={"q": "cola"}).json()[0]["id"]
    client.post("/api/entries", headers=h, json={"day": TODAY.isoformat(), "meal": "lunch", "food_id": fid, "qty": 1})

    def ask(text):
        r = client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "messages": [{"role": "user", "content": text}]}).json()
        assert r["ai"] is False
        return r["reply"]

    dinner = ask("say for dinner with indian food")
    assert "Indian dinner ideas" in dinner and "kcal" in dinner and any(d in dinner for d in ("roti", "Khichdi", "dal", "Dal"))
    assert "Indian" not in ask("dinner")                                  # only labelled when the user asked for a cuisine
    assert dinner != ask("What should I eat next?")                      # not the same canned answer for different questions
    veg = ask("vegetarian dinner")
    assert "vegetarian" in veg and not any(w in veg.lower() for w in ("chicken", "mutton", "fish", "egg"))
    vegan = ask("vegan lunch indian")
    assert not any(w in vegan.lower() for w in ("paneer", "curd", "chicken", "egg", "raita", "chaas"))
    assert "idli" in ask("indian breakfast").lower() or "poha" in ask("indian breakfast").lower() or "dosa" in ask("indian breakfast").lower() or "oats" in ask("indian breakfast").lower()
    western = ask("western dinner")
    assert "Western dinner ideas" in western and not any(w in western for w in ("roti", "dal", "paneer", "Dal"))
    light, normal = ask("light dinner"), ask("dinner")
    assert light and normal

    def chat(*texts):  # a real conversation: earlier turns are sent back with each message
        msgs = []
        for t in texts:
            msgs.append({"role": "user", "content": t})
            r = client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "messages": msgs}).json()
            msgs.append({"role": "assistant", "content": r["reply"]})
        return [m["content"] for m in msgs if m["role"] == "assistant"]

    first, followup = chat("Indian dinner ideas", "same but vegetarian and light")
    assert "dinner ideas" in followup and "vegetarian" in followup and not any(w in followup.lower() for w in ("chicken", "mutton", "fish", "egg"))
    _, _, still_veg = chat("Indian dinner ideas", "make it vegetarian", "give me another one")
    assert "vegetarian" in still_veg and not any(w in still_veg.lower() for w in ("chicken", "mutton", "fish", "egg"))  # earlier tweak is remembered
    one, another = chat("Indian dinner ideas", "give me another one")
    assert "dinner ideas" in another and another.split("\n")[1] != one.split("\n")[1]  # genuinely different dishes
    assert "dinner" not in chat("hello there")[0].lower().split("ask me for")[0]    # unrelated first message does not invent a meal


def test_next_meal_follows_the_clock_and_what_is_logged(client):
    from app import mealplan
    none, lunch_done = {}, {"lunch": 500}
    assert [mealplan.detect_meal("what should i eat next", none, h) for h in (8, 12, 16, 17, 20, 23)] == \
        ["breakfast", "lunch", "snack", "dinner", "dinner", "snack"]
    assert mealplan.detect_meal("what next", {"breakfast": 300}, 8) == "lunch"          # breakfast already eaten
    assert mealplan.detect_meal("what next", lunch_done, 13) == "dinner"               # lunch already eaten
    assert mealplan.detect_meal("what next", none, 17) == "dinner"                     # the 5:20 PM case
    assert mealplan.detect_meal("breakfast please", none, 20) == "breakfast"           # an explicit meal always wins
    assert mealplan.detect_meal("what next", {"breakfast": 1}, None) == "lunch"        # no clock: old behaviour

    h = new_user(client, "clock@x.co")
    ask = lambda hour: client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "hour": hour,  # noqa: E731
                                                                      "messages": [{"role": "user", "content": "What should I eat next?"}]}).json()["reply"]
    assert "Dinner ideas" in ask(17) and "Breakfast ideas" in ask(8) and "Lunch ideas" in ask(13)
    assert client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "hour": 30,
                                                           "messages": [{"role": "user", "content": "hi"}]}).status_code == 422


def test_chat_keeps_vitamin_c_capitalised():
    import json
    from pathlib import Path
    from types import SimpleNamespace as NS

    from app import progress, scoring
    from app.seed_extra import rows
    seed = json.loads((Path(__file__).parent.parent / "app" / "foods_seed.json").read_text(encoding="utf-8"))
    foods = [NS(**f, id=i, owner_id=None) for i, f in enumerate(seed + rows())]
    g = scoring.targets(NS(age=30, sex="f", wt=65, ht=165, act=1.375, goal="maintain", condition="none"))
    totals = {k: 0.0 for k in scoring.KEYS}
    totals.update(meal={"breakfast": 0, "lunch": 0, "dinner": 0, "snack": 0}, grp={}, procK={"1": 0, "2": 0, "3": 0}, n=1)
    reply = progress.chat_fallback("indian dinner", {"total": 50, "checks": []}, [{"label": "Vitamin C"}, {"label": "Calcium"}], totals, g, foods, "any")
    assert "low on vitamin C and calcium" in reply and "vitamin c " not in reply


def test_chat_meal_ideas_work_before_anything_is_logged(client):
    h = new_user(client, "meal2@x.co")
    r = client.post("/api/coach/chat", headers=h, json={"day": "2020-01-01", "messages": [{"role": "user", "content": "dinner ideas indian"}]}).json()
    assert "haven't logged anything yet" in r["reply"] and "dinner ideas" in r["reply"]


def test_demo_account_is_private_temporary_and_has_no_ai(client, monkeypatch):
    from app import ai
    r = client.post("/api/auth/demo")
    assert r.status_code == 201 and r.json()["hours"] == 24
    h = {"Authorization": "Bearer " + r.json()["token"]}
    me = client.get("/api/me", headers=h).json()
    assert me["demo"] is True and me["email"].endswith("@demo.platewise.local") and me["ai"] is False
    tr = client.get("/api/trends", headers=h, params={"end": TODAY.isoformat()}).json()
    assert tr["summary"]["logged"] == 7                                   # pre-filled with a week of sample data
    other = client.post("/api/auth/demo").json()["token"]                 # every demo is its own private account
    assert client.get("/api/trends", headers={"Authorization": "Bearer " + other}, params={"end": TODAY.isoformat()}).json()["summary"]["logged"] == 7
    assert client.post("/api/entries", headers=h, json={"day": TODAY.isoformat(), "meal": "snack", "food_id": 1, "qty": 1}).status_code == 201
    assert client.get("/api/day", headers={"Authorization": "Bearer " + other}, params={"day": TODAY.isoformat()}).json()["entries"][-1]["food"]["id"] != 0

    # AI can never be used from a demo, even when the server has a key (the visitor is anonymous)
    monkeypatch.setattr(ai, "configured", lambda: True)
    monkeypatch.setattr(ai, "coach", lambda ctx: pytest.fail("AI must not run for demo accounts"))
    monkeypatch.setattr(ai, "chat", lambda ctx, hist: pytest.fail("AI must not run for demo accounts"))
    c = client.post("/api/coach", headers=h, json={"day": TODAY.isoformat()}).json()
    assert c["ai"] is False and "demo" in c["note"].lower()
    ch = client.post("/api/coach/chat", headers=h, json={"day": TODAY.isoformat(), "messages": [{"role": "user", "content": "dinner ideas"}]}).json()
    assert ch["ai"] is False and "ideas" in ch["reply"]
    ph = client.post("/api/photo", headers=h, json={"media_type": "image/png", "image_b64": "iVBORw0KGgo" + "A" * 200})
    assert ph.status_code in (422, 503)


def test_demo_cannot_be_logged_into_and_email_domain_is_reserved(client):
    email = client.get("/api/me", headers={"Authorization": "Bearer " + client.post("/api/auth/demo").json()["token"]}).json()["email"]
    for pw in ("password123", "demo1234", "12345678"):
        assert client.post("/api/auth/login", json={"email": email, "password": pw}).status_code == 401
    assert client.post("/api/auth/register", json={"email": "x@demo.platewise.local", "password": "password123"}).status_code == 422


def test_demo_is_rate_limited_capped_and_purged(client, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import func, select

    from app import main, ratelimit, settings
    from app.db import SessionLocal
    from app.models import Entry, User

    codes = [client.post("/api/auth/demo").status_code for _ in range(6)]
    assert codes[:5] == [201] * 5 and codes[5] == 429                     # per-IP limit

    ratelimit.reset()
    with SessionLocal() as db:   # age every existing demo account past the retention window
        old = list(db.scalars(select(User).where(User.is_demo.is_(True))))
        assert old
        for u in old:
            u.created_at = datetime.now(timezone.utc) - timedelta(hours=settings.DEMO_HOURS + 1)
        db.commit()
        old_emails = [u.email for u in old]
    fresh = client.post("/api/auth/demo")
    assert fresh.status_code == 201
    with SessionLocal() as db:   # (compare by email: SQLite re-uses the ids of deleted rows)
        assert db.scalar(select(User.id).where(User.email.in_(old_emails))) is None                       # old demos purged...
        assert db.scalar(select(func.count()).select_from(User).where(User.is_demo.is_(True))) == 1       # ...only the fresh one is left
        orphans = db.scalar(select(func.count()).select_from(Entry).where(Entry.user_id.not_in(select(User.id))))
        assert orphans == 0                                                                                # ...and none of their data
        assert db.scalar(select(User.id).where(User.is_demo.is_(False))) is not None                      # real users untouched

    ratelimit.reset()
    monkeypatch.setattr(settings, "DEMO_MAX_ACTIVE", 1)                    # cap on live demos
    assert client.post("/api/auth/demo").status_code == 503
    assert main.purge_demo_users  # exported helper exists


def test_export_and_delete_cover_new_data(client):
    h = new_user(client, "all@x.co")
    client.put("/api/weight", headers=h, json={"day": TODAY.isoformat(), "kg": 66})
    client.post("/api/exercise", headers=h, json={"day": TODAY.isoformat(), "activity": "yoga", "minutes": 30})
    ex = client.get("/api/export", headers=h).json()
    assert ex["weight"][0]["kg"] == 66 and ex["exercise"][0]["activity"] == "yoga"
    assert client.post("/api/account/delete", headers=h, json={"password": "password123"}).status_code == 204
