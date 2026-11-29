import base64
from datetime import date

TODAY = date.today().isoformat()
PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 200).decode()  # passes the magic-byte check


def food_id(client, auth, q):
    return client.get("/api/foods", headers=auth, params={"q": q}).json()[0]["id"]


def test_auth_rules(client, auth):
    assert client.post("/api/auth/register", json={"email": "A@B.co", "password": "password123"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrongpass1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@b.co", "password": "password123"}).status_code == 200
    assert client.get("/api/me").status_code == 401


def test_profile_and_conditions(client, auth):
    base = {"age": 30, "sex": "f", "wt": 65, "ht": 165, "act": 1.375, "goal": "maintain"}
    r = client.put("/api/profile", headers=auth, json=base)
    assert r.status_code == 200 and 1800 < r.json()["targets"]["kcal"] < 2200
    assert client.put("/api/profile", headers=auth, json={**base, "age": 5}).status_code == 422
    t = client.put("/api/profile", headers=auth, json={**base, "condition": "hypertension"}).json()["targets"]
    assert t["na"] == 1500
    t = client.put("/api/profile", headers=auth, json={**base, "condition": "diabetes"}).json()["targets"]
    assert t["carb_pct"] == 0.45 and t["sug"] < 60
    client.put("/api/profile", headers=auth, json=base)


def test_builtin_foods_expanded(client, auth):
    assert len(client.get("/api/foods", headers=auth, params={"limit": 100, "q": ""}).json()) == 100
    assert client.get("/api/foods", headers=auth, params={"q": "palak paneer"}).json()


def test_log_score_and_water(client, auth):
    fid = food_id(client, auth, "lentil")
    assert client.get("/api/day", headers=auth, params={"day": TODAY}).json()["evaluation"] is None
    eid = client.post("/api/entries", headers=auth, json={"day": TODAY, "meal": "lunch", "food_id": fid, "qty": 1}).json()["id"]
    d = client.get("/api/day", headers=auth, params={"day": TODAY}).json()
    assert d["evaluation"]["total"] > 0 and d["totals"]["n"] == 1
    assert any(c["title"] == "Drink more water" for c in d["evaluation"]["checks"])
    client.put("/api/water", headers=auth, json={"day": TODAY, "ml": 2000})
    d = client.get("/api/day", headers=auth, params={"day": TODAY}).json()
    assert d["water"] == 2000 and any(c["title"] == "Hydration" for c in d["evaluation"]["checks"])
    assert client.patch(f"/api/entries/{eid}", headers=auth, json={"qty": 2}).json()["qty"] == 2
    assert client.delete(f"/api/entries/{eid}", headers=auth).status_code == 204


def test_favorites_recent_meals_copy(client, auth):
    fid = food_id(client, auth, "banana")
    day = "2026-01-05"
    for _ in range(2):
        client.post("/api/entries", headers=auth, json={"day": TODAY, "meal": "snack", "food_id": fid, "qty": 1})
    client.post("/api/entries", headers=auth, json={"day": day, "meal": "breakfast", "food_id": fid, "qty": 2})
    assert client.put(f"/api/favorites/{fid}", headers=auth).status_code == 204
    q = client.get("/api/foods/quick", headers=auth).json()
    assert [f["id"] for f in q["favorites"]] == [fid] and q["recent"][0]["id"] == fid
    m = client.post("/api/meals", headers=auth, json={"name": "Banana brekkie", "day": day, "meal": "breakfast"}).json()
    assert m["items"][0]["qty"] == 2
    assert client.post(f"/api/meals/{m['id']}/log", headers=auth, json={"day": "2026-01-06", "meal": "snack"}).json()["added"] == 1
    assert client.post("/api/copy", headers=auth, json={"from_day": day, "to_day": "2026-01-07"}).json()["copied"] == 1
    assert client.post("/api/copy", headers=auth, json={"from_day": "2020-01-01", "to_day": day}).status_code == 404
    assert client.delete(f"/api/meals/{m['id']}", headers=auth).status_code == 204
    assert client.delete(f"/api/favorites/{fid}", headers=auth).status_code == 204


def test_online_import_and_barcode(client, auth, monkeypatch):
    from app import external

    async def fake_search(q):
        return [{"source": "usda", "ref": "1", "name": "Test lentils", "brand": None, "kcal": 350, "serving": "100 g"}], ["Open Food Facts is unavailable right now"]

    calls = {"n": 0}

    async def fake_fetch(source, ref):
        calls["n"] += 1
        if ref == "999999":
            return {"error": "no_nutrition"}
        return {"name": "Test lentils", "brand": None, "serving": "100 g", "source": source, "ref": f"{source}:{ref}", "grp": "protein", "proc": 1,
                "kcal": 350, "p": 25, "c": 60, "f": 1, "fib": 30, "sug": 2, "sat": 0.2, "na": 6, "k": 900, "ca": 50, "fe": 7, "vc": 4}

    monkeypatch.setattr(external, "search_online", fake_search)
    monkeypatch.setattr(external, "fetch_one", fake_fetch)
    r = client.get("/api/foods/online", headers=auth, params={"q": "lentils"}).json()
    assert r["results"][0]["name"] == "Test lentils" and r["errors"]
    f1 = client.post("/api/foods/import", headers=auth, json={"source": "usda", "ref": "1"})
    f2 = client.post("/api/foods/import", headers=auth, json={"source": "usda", "ref": "1"})
    assert f1.status_code == 201 and f1.json()["id"] == f2.json()["id"] and calls["n"] == 1  # deduped, one remote fetch
    assert client.get("/api/foods/barcode/4901234567894", headers=auth).status_code == 200
    assert client.get("/api/foods/barcode/999999", headers=auth).status_code == 422
    assert client.get("/api/foods/barcode/abc", headers=auth).status_code == 422
    assert client.post("/api/foods/import", headers=auth, json={"source": "usda", "ref": "../x"}).status_code == 422


def test_online_results_must_match_every_word_typed():
    from app import external
    mk = lambda n, s="usda", b=None: {"source": s, "ref": n, "name": n, "brand": b, "kcal": 1, "serving": "100 g"}  # noqa: E731
    pool = [mk("Candied fruit"), mk("Fruit syrup"), mk("Dragon fruit, raw"), mk("DRAGON FRUIT", "off", "Pitaya Foods"), mk("Dragon fruit juice blend")]
    names = [r["name"] for r in external.rank_results(pool, "dragon fruit")]
    assert names == ["Dragon fruit, raw", "Dragon fruit juice blend", "DRAGON FRUIT"]  # whole foods first, then shortest; no "Candied fruit"
    # plural / singular both match
    assert [r["name"] for r in external.rank_results([mk("Strawberries, raw"), mk("Blueberries")], "strawberry")] == ["Strawberries, raw"]
    assert [r["name"] for r in external.rank_results([mk("Tomatoes, red, ripe"), mk("Tomato sauce")], "tomato")] == ["Tomato sauce", "Tomatoes, red, ripe"]
    # when nothing contains every word, keep only reasonably close matches rather than random ones
    assert [r["name"] for r in external.rank_results([mk("Kiwi fruit"), mk("Cake")], "kiwi green fruit")] == ["Kiwi fruit"]


def test_external_parsers():
    from app import external
    assert external.guess_group("en:snacks en:chocolates") == "sweet"
    assert external.guess_group("Vegetables and Vegetable Products") == "veg"
    assert external.guess_group("Dairy and Egg Products") == "dairy"
    nut = {1008: 120.0, 1003: 9.0, 1093: 5.0}
    v = external._usda_values(nut)
    assert v["kcal"] == 120 and v["p"] == 9 and v["na"] == 5 and v["fib"] == 0


def test_coach_fallback_without_key(client, auth):
    fid = food_id(client, auth, "cola")
    client.post("/api/entries", headers=auth, json={"day": "2026-02-01", "meal": "lunch", "food_id": fid, "qty": 2})
    r = client.post("/api/coach", headers=auth, json={"day": "2026-02-01"}).json()
    assert r["ai"] is False and r["fixes"] and r["tomorrow"]["breakfast"] and "rule-based" in r["note"]
    assert client.post("/api/coach", headers=auth, json={"day": "2019-01-01"}).status_code == 400


def test_coach_ai_and_photo_with_mock(client, auth, monkeypatch):
    from app import ai
    monkeypatch.setattr(ai, "configured", lambda: True)
    monkeypatch.setattr(ai, "coach", lambda ctx: {"summary": "Mocked", "wins": ["x"], "fixes": [], "tomorrow": {"breakfast": ["Oats"]}, "tip": "t"})
    r = client.post("/api/coach", headers=auth, json={"day": "2026-02-01"}).json()
    assert r["ai"] is True and r["summary"] == "Mocked"

    def fail(ctx):
        raise ai.AIUnavailable("boom")
    monkeypatch.setattr(ai, "coach", fail)
    r = client.post("/api/coach", headers=auth, json={"day": "2026-02-01"}).json()
    assert r["ai"] is False and "boom" in r["note"]

    monkeypatch.setattr(ai, "analyze_photo", lambda mt, b64: {"items": [{"name": "Dosa", "serving": "2 pcs", "kcal": 270, "p": 6, "c": 44, "f": 7, "grp": "grain", "proc": 2, "confidence": 0.8, "bogus": 1}, {"name": "", "kcal": -5}], "notes": "ok"})
    img = {"media_type": "image/png", "image_b64": PNG_B64}
    p = client.post("/api/photo", headers=auth, json=img).json()
    assert len(p["items"]) == 1 and p["items"][0]["name"] == "Dosa"  # malformed item dropped
    c = client.post("/api/photo/confirm", headers=auth, json={"day": "2026-02-02", "meal": "dinner", "items": p["items"]})
    assert c.status_code == 201
    assert client.get("/api/day", headers=auth, params={"day": "2026-02-02"}).json()["entries"][0]["food"]["source"] == "ai"


def test_photo_requires_key(client, auth):
    r = client.post("/api/photo", headers=auth, json={"media_type": "image/png", "image_b64": PNG_B64})
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["detail"]


def test_ai_parse_json():
    from app import ai
    assert ai.parse_json('Sure!\n```json\n{"a": [1, 2,], "b": 1}\n```')["b"] == 1
    try:
        ai.parse_json("no json here")
        raise AssertionError("should fail")
    except ai.AIUnavailable:
        pass


def test_ai_daily_cap_is_stored_in_database(client, auth, monkeypatch):
    from app import ai
    monkeypatch.setattr(ai, "configured", lambda: True)
    monkeypatch.setattr(ai, "DAILY_LIMIT", 2)
    monkeypatch.setattr(ai, "coach", lambda ctx: {"summary": "ok", "wins": [], "fixes": [], "tomorrow": {}, "tip": "t"})
    other = client.post("/api/auth/register", json={"email": "cap@d.co", "password": "password123"}).json()["token"]
    h = {"Authorization": "Bearer " + other}
    fid = client.get("/api/foods", headers=h, params={"q": "banana"}).json()[0]["id"]
    client.post("/api/entries", headers=h, json={"day": "2026-03-01", "meal": "lunch", "food_id": fid, "qty": 1})
    results = [client.post("/api/coach", headers=h, json={"day": "2026-03-01"}).json() for _ in range(3)]
    assert [r["ai"] for r in results] == [True, True, False]
    assert "limit" in results[2]["note"].lower()


def test_demo_trends_and_isolation(client, auth):
    assert client.post("/api/demo", headers=auth, json={}).status_code == 200
    tr = client.get("/api/trends", headers=auth, params={"end": TODAY}).json()
    assert tr["summary"]["logged"] == 7
    scores = [d["score"] for d in tr["days"]]
    assert scores[0] < scores[2]  # poor day scores below good day
    other = client.post("/api/auth/register", json={"email": "c@d.co", "password": "password123"}).json()["token"]
    h2 = {"Authorization": "Bearer " + other}
    assert client.get("/api/trends", headers=h2, params={"end": TODAY}).json()["summary"] is None
    assert client.get("/api/foods/quick", headers=h2).json() == {"favorites": [], "recent": []}


def test_custom_food_is_private_and_data_wipe(client, auth):
    r = client.post("/api/foods", headers=auth, json={"name": "My shake", "kcal": 200, "p": 20})
    assert r.status_code == 201
    other = client.post("/api/auth/register", json={"email": "e@f.co", "password": "password123"}).json()["token"]
    names = [f["name"] for f in client.get("/api/foods", headers={"Authorization": "Bearer " + other}, params={"q": "shake"}).json()]
    assert "My shake" not in names
    assert client.delete("/api/data", headers=auth).status_code == 204
    assert client.get("/api/trends", headers=auth, params={"end": TODAY}).json()["summary"] is None
