import os
import tempfile

# Must be set before the app is imported: isolated SQLite DB, and no real AI key so tests never call the API.
# CI sets TEST_DATABASE_URL to a real Postgres service so migrations and queries are exercised on the production engine.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or "sqlite:///" + os.path.join(tempfile.mkdtemp(), "t.db").replace("\\", "/")
os.environ.pop("ANTHROPIC_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    from app import ratelimit
    ratelimit.reset()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def auth(client):
    r = client.post("/api/auth/register", json={"email": "a@b.co", "password": "password123"})
    assert r.status_code == 201
    return {"Authorization": "Bearer " + r.json()["token"]}
