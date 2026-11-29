import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import settings


def database_url() -> str:
    """Neon gives postgresql://...?sslmode=require; use the psycopg3 driver.
    Local dev falls back to SQLite. Production must have a real database: Render's disk is wiped on every deploy,
    so a SQLite file there would silently lose all user data."""
    url = os.getenv("DATABASE_URL")
    if not url:
        if settings.IS_PROD:
            raise RuntimeError("DATABASE_URL is required in production (use your Neon connection string)")
        return "sqlite:///./dev.db"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("sqlite") and settings.IS_PROD:
        raise RuntimeError("SQLite is not allowed in production (data would be lost on redeploy)")
    if url.startswith("postgresql") and "sslmode" not in url and not _is_local(url):
        url += ("&" if "?" in url else "?") + "sslmode=require"  # never talk to a REMOTE database unencrypted
    return url


def _is_local(url: str) -> bool:
    """localhost/127.0.0.1 Postgres (a dev machine or the CI service container) normally has no TLS."""
    host = url.split("@", 1)[-1].split("/", 1)[0].split(":", 1)[0].strip("[]")
    return host in ("localhost", "127.0.0.1", "::1")


URL = database_url()

if URL.startswith("sqlite"):
    engine = create_engine(URL, connect_args={"check_same_thread": False})
else:
    connect_args = {"connect_timeout": 10, "application_name": "platewise-api"}
    if "-pooler" in URL:  # Neon's PgBouncer endpoint: don't rely on session-level prepared statements
        connect_args["prepare_threshold"] = None
    engine = create_engine(
        URL,
        pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "5")),
        pool_timeout=10,
        pool_recycle=300,      # Neon suspends idle compute; recycle before it drops us
        pool_pre_ping=True,    # and transparently reconnect after a suspend
        connect_args=connect_args,
    )
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
