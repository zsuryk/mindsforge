import logging
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.db.base import get_session_factory
from app.models.setting import Setting

logger = logging.getLogger(__name__)

LLM_SETTING_KEYS = ("base_url", "model", "api_key", "timeout_seconds")


def _mask_api_key(key: str) -> str | None:
    if not key:
        return None
    if len(key) <= 4:
        return "••••"
    return f"{key[:3]}...{key[-4:]}"


def _get_db_setting(key: str) -> str | None:
    try:
        with get_session_factory()() as session:
            row = session.scalar(select(Setting).where(Setting.key == key))
            return row.value if row else None
    except OperationalError:
        return None


def _set_db_setting(key: str, value: str) -> None:
    with get_session_factory()() as session:
        row = session.scalar(select(Setting).where(Setting.key == key))
        if row is None:
            session.add(Setting(key=key, value=value))
        else:
            row.value = value
        session.commit()


def _delete_db_setting(key: str) -> None:
    with get_session_factory()() as session:
        row = session.scalar(select(Setting).where(Setting.key == key))
        if row is not None:
            session.delete(row)
            session.commit()


def get_effective_settings() -> dict[str, Any]:
    """Return the effective LLM settings, merging DB overrides over env/defaults.

    Precedence: DB (runtime) > .env > Pydantic defaults.
    """
    settings = get_settings()
    base_url = _get_db_setting("base_url") or settings.OPENAI_BASE_URL
    model = _get_db_setting("model") or settings.OPENAI_MODEL
    api_key = _get_db_setting("api_key")
    if api_key is None:
        api_key = settings.OPENAI_API_KEY
    timeout_raw = _get_db_setting("timeout_seconds")
    timeout = float(timeout_raw) if timeout_raw is not None else settings.OPENAI_TIMEOUT_SECONDS
    return {
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
        "timeout_seconds": timeout,
    }


def get_llm_settings() -> dict[str, Any]:
    """Return LLM settings for the API response (API key masked)."""
    effective = get_effective_settings()
    return {
        "provider": _detect_provider(effective["base_url"]),
        "base_url": effective["base_url"],
        "model": effective["model"],
        "api_key_masked": _mask_api_key(effective["api_key"]),
        "timeout_seconds": effective["timeout_seconds"],
    }


def _detect_provider(base_url: str) -> str:
    host = urlparse(base_url).hostname or ""
    if host == "openai.com" or host.endswith(".openai.com"):
        return "openai"
    if "openrouter.ai" in host:
        return "openrouter"
    if "localhost" in host or "127.0.0.1" in host:
        if "11434" in base_url:
            return "ollama"
        if "1234" in base_url:
            return "lmstudio"
        return "local"
    return "custom"


def update_llm_settings(
    base_url: str,
    model: str,
    api_key: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    """Persist LLM settings to the DB and clear the settings cache.

    Returns the effective settings after update.
    """
    _set_db_setting("base_url", base_url)
    _set_db_setting("model", model)
    _set_db_setting("api_key", api_key)
    _set_db_setting("timeout_seconds", str(timeout_seconds))
    get_settings.cache_clear()
    return get_llm_settings()


def reset_llm_settings() -> None:
    """Remove all LLM setting overrides, reverting to .env defaults."""
    for key in LLM_SETTING_KEYS:
        _delete_db_setting(key)
    get_settings.cache_clear()
