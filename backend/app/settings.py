"""Central, validated configuration. Fails fast in production instead of silently running insecurely."""
import os

DEV_SECRET = "dev-only-secret-change-me-not-for-production"
# Render sets RENDER=true on its services; ENV=production works anywhere else.
IS_PROD = os.getenv("ENV", "").lower() == "production" or bool(os.getenv("RENDER"))
ENV = "production" if IS_PROD else "development"


def validate_secret(secret: str | None, is_prod: bool) -> str:
    if is_prod:
        if not secret or secret == DEV_SECRET or len(secret) < 32:
            raise RuntimeError("JWT_SECRET must be set to a random string of at least 32 characters in production")
        return secret
    return secret or DEV_SECRET


def parse_origins(raw: str, is_prod: bool) -> list[str]:
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    if is_prod:
        bad = [o for o in origins if o == "*" or not o.startswith("https://")]
        if bad:
            raise RuntimeError(f"CORS_ORIGINS must be explicit https:// origins in production (got {bad})")
    return origins


JWT_SECRET = validate_secret(os.getenv("JWT_SECRET"), IS_PROD)
CORS_ORIGINS = parse_origins(os.getenv("CORS_ORIGINS", "http://localhost:5173"), IS_PROD)

MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", str(8 * 1024 * 1024)))  # photos are the largest legitimate body
GLOBAL_RATE_PER_MIN = int(os.getenv("GLOBAL_RATE_PER_MIN", "300"))  # per client IP, /api only
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
AUTO_MIGRATE = os.getenv("AUTO_MIGRATE", "1") != "0"
DEMO_HOURS = int(os.getenv("DEMO_HOURS", "24"))            # how long a demo account lives
DEMO_MAX_ACTIVE = int(os.getenv("DEMO_MAX_ACTIVE", "300"))  # cap on live demo accounts (protects the database)
DEMO_EMAIL_DOMAIN = "demo.platewise.local"                  # reserved: real sign-ups may not use it
