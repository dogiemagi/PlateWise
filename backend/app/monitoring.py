import logging
import os

from . import settings

log = logging.getLogger("platewise.monitoring")


def init_sentry() -> bool:
    """Optional error tracking. Set SENTRY_DSN to enable (free tier is enough to start). No PII, no request bodies."""
    if not settings.SENTRY_DSN:
        return False
    try:
        import sentry_sdk

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.ENV,
            release=os.getenv("RENDER_GIT_COMMIT"),
            traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.05")),
            send_default_pii=False,
            max_request_body_size="never",
        )
        log.info("sentry enabled")
        return True
    except Exception:  # a bad DSN must not stop the API from starting
        log.exception("sentry init failed; continuing without it")
        return False
