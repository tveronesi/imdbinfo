"""Centralized, validated configuration for imdbinfo.

Currently covers the runtime ``locale`` and ``proxies`` settings. Values can be
loaded from environment variables (``IMDBINFO_*`` prefix) or a ``.env`` file,
and overridden in code via :func:`configure`.
"""

import json
from typing import Literal
from urllib.parse import urlsplit

from pydantic import TypeAdapter, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SupportedLocale = Literal["en", "fr-ca", "fr", "hi", "de", "it", "es", "pt", "es-es"]


def validate_locale(locale: str) -> SupportedLocale:
    """Normalize and validate a locale using the configured supported set."""
    normalized = locale.strip().lower() if isinstance(locale, str) else locale
    return TypeAdapter(SupportedLocale).validate_python(normalized)


def _validate_proxy_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https", "socks4", "socks5"} or not parsed.hostname:
        raise ValueError(f"invalid proxy URL: {url!r}")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"invalid proxy URL: {url!r}") from exc


class Settings(BaseSettings):
    """Runtime settings loaded from environment and overridable in code."""

    model_config = SettingsConfigDict(
        env_prefix="IMDBINFO_",
        env_file=".env",
        extra="ignore",
        validate_assignment=True,
        enable_decoding=False,
    )

    locale: SupportedLocale = "en"
    proxies: dict[str, str] | None = None

    @field_validator("locale", mode="before")
    @classmethod
    def normalize_locale(cls, value):
        if isinstance(value, str):
            value = value.strip().lower()
        return value

    @field_validator("proxies", mode="before")
    @classmethod
    def normalize_proxies(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("{"):
                try:
                    value = json.loads(value)
                except json.JSONDecodeError as exc:
                    raise ValueError("proxies must be a URL or a JSON object") from exc
            else:
                _validate_proxy_url(value)
                return {"http": value, "https": value}
        if not isinstance(value, dict):
            raise ValueError("proxies must be a URL or a mapping of protocols to URLs")
        for protocol, url in value.items():
            if not isinstance(protocol, str) or not isinstance(url, str):
                raise ValueError("proxy protocols and URLs must be strings")
            _validate_proxy_url(url)
        return value


config = Settings()
_INITIAL_VALUES = config.model_dump()


def configure(
    *,
    locale: SupportedLocale | None = None,
    proxies: dict[str, str] | str | None = ...,
) -> Settings:
    """Update selected settings and return the shared settings object."""
    if locale is not None:
        config.locale = locale
    if proxies is not ...:
        config.proxies = proxies
    return config


def reset_config() -> Settings:
    """Restore the settings loaded when imdbinfo was imported."""
    for name, value in _INITIAL_VALUES.items():
        setattr(config, name, value)
    return config
