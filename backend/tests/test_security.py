import base64

import pytest

from tests.test_api import PNG_B64  # noqa: F401


def test_production_refuses_weak_or_missing_secret():
    from app import settings
    for bad in (None, "", settings.DEV_SECRET, "too-short"):
        with pytest.raises(RuntimeError):
            settings.validate_secret(bad, True)
    assert settings.validate_secret("x" * 40, True) == "x" * 40
    assert settings.validate_secret(None, False) == settings.DEV_SECRET  # dev convenience only


def test_production_cors_must_be_explicit_https():
    from app import settings
    with pytest.raises(RuntimeError):
        settings.parse_origins("*", True)
    with pytest.raises(RuntimeError):
        settings.parse_origins("http://insecure.example.com", True)
    assert settings.parse_origins("https://app.example.com/", True) == ["https://app.example.com"]


def test_production_database_rules(monkeypatch):
    from app import db, settings
    monkeypatch.setattr(settings, "IS_PROD", True)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        db.database_url()  # would otherwise silently use a throwaway SQLite file
    monkeypatch.setenv("DATABASE_URL", "sqlite:///x.db")
    with pytest.raises(RuntimeError):
        db.database_url()
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@ep-x-pooler.neon.tech/db")
    url = db.database_url()
    assert url.startswith("postgresql+psycopg://") and "sslmode=require" in url
    # a local Postgres (dev machine / CI container) has no TLS, so it must not be forced onto SSL
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres:test@localhost:5432/platewise")
    assert "sslmode" not in db.database_url()
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.example.com:5432/x")
    assert "sslmode=require" in db.database_url()
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.example.com/x?sslmode=disable")
    assert db.database_url().count("sslmode") == 1  # an explicit choice is respected


def test_security_headers_and_request_id(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in r.headers["content-security-policy"] and r.headers["x-request-id"]
    assert client.get("/api/me").headers["cache-control"] == "no-store"


def test_cors_allows_only_configured_origin(client):
    ok = client.options("/api/me", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    bad = client.options("/api/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers


def test_login_is_rate_limited_per_account(client, auth):
    codes = [client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrongpass1"}).status_code for _ in range(9)]
    assert codes[:8] == [401] * 8 and codes[8] == 429
    r = client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrongpass1"})
    assert int(r.headers["retry-after"]) > 0
    assert r.headers.get("x-request-id")  # 429s still get request ids / headers


def test_unknown_email_and_wrong_password_look_identical(client, auth):
    a = client.post("/api/auth/login", json={"email": "nobody@x.co", "password": "password123"})
    b = client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrongpass1"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_signup_is_rate_limited_per_ip(client):
    codes = [client.post("/api/auth/register", json={"email": f"s{i}@x.co", "password": "password123"}).status_code for i in range(6)]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_body_size_limits(client, auth, monkeypatch):
    from app import settings
    monkeypatch.setattr(settings, "MAX_BODY_BYTES", 200)
    big = client.post("/api/client-error", json={"message": "x" * 400})
    assert big.status_code == 413
    chunked = client.post("/api/client-error", content=iter([b'{"message":"x"}']), headers={"Content-Type": "application/json"})
    assert chunked.status_code == 411  # chunked uploads can't be size-checked up front, so they're refused


def test_photo_validation_happens_before_any_ai_call(client, auth, monkeypatch):
    from app import ai
    monkeypatch.setattr(ai, "configured", lambda: True)
    monkeypatch.setattr(ai, "analyze_photo", lambda *a: pytest.fail("AI must not be called for invalid images"))
    bad_b64 = client.post("/api/photo", headers=auth, json={"media_type": "image/png", "image_b64": "!" * 200})
    assert bad_b64.status_code == 422
    not_png = base64.b64encode(b"<html>not an image</html>" * 10).decode()
    assert client.post("/api/photo", headers=auth, json={"media_type": "image/png", "image_b64": not_png}).status_code == 422
    jpeg_claim = client.post("/api/photo", headers=auth, json={"media_type": "image/jpeg", "image_b64": PNG_B64})
    assert jpeg_claim.status_code == 422
    huge = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024 + 10)).decode()
    assert client.post("/api/photo", headers=auth, json={"media_type": "image/png", "image_b64": huge}).status_code in (413, 422)


def test_client_errors_are_accepted_and_limited(client):
    assert client.post("/api/client-error", json={"message": "boom", "stack": "at x", "url": "/today"}).status_code == 204
    codes = [client.post("/api/client-error", json={"message": "boom"}).status_code for _ in range(11)]
    assert codes[-1] == 429


def test_unhandled_error_returns_safe_500_with_request_id(client, auth, monkeypatch):
    from app import scoring

    def explode(_):
        raise ValueError("secret internal detail: /srv/app/db password=hunter2")

    monkeypatch.setattr(scoring, "targets", explode)
    r = client.get("/api/me", headers=auth)
    assert r.status_code == 500 and r.json()["request_id"] == r.headers["x-request-id"]
    assert "hunter2" not in r.text and "Traceback" not in r.text


def test_readiness_reports_database_state(client, monkeypatch):
    assert client.get("/health/ready").json() == {"ok": True, "db": "up"}

    class Broken:
        def connect(self):
            raise RuntimeError("db down")

    monkeypatch.setattr("app.main.engine", Broken())
    assert client.get("/health/ready").status_code == 503
    assert client.get("/health").status_code == 200  # liveness must not depend on the DB


def test_export_and_account_deletion(client):
    tok = client.post("/api/auth/register", json={"email": "gone@x.co", "password": "password123"}).json()["token"]
    h = {"Authorization": "Bearer " + tok}
    fid = client.get("/api/foods", headers=h, params={"q": "banana"}).json()[0]["id"]
    client.post("/api/entries", headers=h, json={"day": "2026-04-01", "meal": "snack", "food_id": fid, "qty": 2})
    ex = client.get("/api/export", headers=h)
    assert "attachment" in ex.headers["content-disposition"]
    data = ex.json()
    assert data["email"] == "gone@x.co" and data["entries"][0]["food"] == "Banana" and data["entries"][0]["kcal"] == 210
    assert client.post("/api/account/delete", headers=h, json={"password": "wrongpass1"}).status_code == 403
    assert client.post("/api/account/delete", headers=h, json={"password": "password123"}).status_code == 204
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.post("/api/auth/login", json={"email": "gone@x.co", "password": "password123"}).status_code == 401


def test_untrusted_external_food_values_are_clamped(client, auth, monkeypatch):
    from app import external

    async def bad_fetch(source, ref):
        return {"name": "Bogus " + "x" * 300, "serving": "100 g", "source": source, "ref": f"{source}:{ref}", "grp": "other", "proc": 2,
                "kcal": 99999, "p": -5, "c": 0, "f": 0, "fib": 0, "sug": 0, "sat": 0, "na": 10**9, "k": 0, "ca": 0, "fe": 0, "vc": 0}

    monkeypatch.setattr(external, "fetch_one", bad_fetch)
    f = client.post("/api/foods/import", headers=auth, json={"source": "off", "ref": "123456789"}).json()
    assert f["kcal"] == 5000 and f["p"] == 0 and f["na"] == 20000 and len(f["name"]) <= 120

    async def long_serving(source, ref):
        return {"name": "Long serving", "serving": "x" * 200, "brand": "b" * 300, "source": source, "ref": f"{source}:{ref}", "grp": "other", "proc": 2,
                "kcal": 10, "p": 0, "c": 0, "f": 0, "fib": 0, "sug": 0, "sat": 0, "na": 0, "k": 0, "ca": 0, "fe": 0, "vc": 0}

    monkeypatch.setattr(external, "fetch_one", long_serving)
    g = client.post("/api/foods/import", headers=auth, json={"source": "off", "ref": "987654321"}).json()
    assert len(g["serving"]) <= 80 and len(g["brand"]) <= 120  # fits the DB columns (Postgres enforces widths, SQLite does not)


def test_migrations_match_the_models():
    """Fails if someone edits app/models.py without adding a migration."""
    from alembic import command

    from app.migrate import alembic_config
    command.check(alembic_config())
