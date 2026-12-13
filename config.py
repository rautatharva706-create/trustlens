"""Environment-based configuration (12-Factor: config lives in the environment)."""
import os
import secrets

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _float(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def load_settings(overrides=None):
    """Return the application settings dictionary (secrets never hard-coded)."""
    load_dotenv(os.path.join(BASE_DIR, ".env"))
    secret = os.environ.get("SECRET_KEY")
    ai_key = os.environ.get("SAMBANOVA_API_KEY", "").strip()
    ai_enabled_flag = os.environ.get("TRUSTLENS_AI_ENABLED", "1").strip() != "0"
    settings = {
        "APP_ENV": os.environ.get("TRUSTLENS_ENV", "development"),
        "SECRET_KEY": secret or secrets.token_hex(32),
        "SECRET_SOURCE": "environment" if secret else "generated-at-startup",
        "MAX_CONTENT_LENGTH": _int("MAX_CONTENT_LENGTH", 16384),
        "HOST": os.environ.get("HOST", "127.0.0.1"),
        "PORT": _int("PORT", 5000),
        "DB_PATH": os.environ.get("DB_PATH", ":memory:"),
        "POLL_INTERVAL_MS": _int("POLL_INTERVAL_MS", 3000),
        "LOG_DIR": os.path.join(BASE_DIR, "logs"),
        "MAX_REVIEW_CHARS": 1000,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.environ.get("TRUSTLENS_ENV") == "production",
        "SAMBANOVA_API_KEY": ai_key,
        "SAMBANOVA_BASE_URL": os.environ.get("SAMBANOVA_BASE_URL", "https://api.sambanova.ai/v1").rstrip("/"),
        "SAMBANOVA_MODEL": os.environ.get("SAMBANOVA_MODEL", "gemma-4-31B-it").strip(),
        "SAMBANOVA_TIMEOUT_S": _float("SAMBANOVA_TIMEOUT_S", 8.0),
        "AI_ENABLED": bool(ai_key) and ai_enabled_flag,
    }
    if overrides:
        if overrides.get("TESTING") and "AI_ENABLED" not in overrides:
            settings["AI_ENABLED"] = False
        settings.update(overrides)
    return settings
