# MIT License
# Copyright (c) 2025 tveronesi+imdbinfo@gmail.com
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Centralized, validated configuration for imdbinfo.

Currently covers the runtime ``locale`` and ``proxies`` settings. Values can be
loaded from environment variables (``IMDBINFO_*`` prefix) or a ``.env`` file,
and overridden in code via :func:`configure`.
"""

import json
import threading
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


def _validate_proxy_mapping(value: dict) -> dict[str, str]:
    for protocol, url in value.items():
        if not isinstance(protocol, str) or not isinstance(url, str):
            raise ValueError("proxy protocols and URLs must be strings")
        _validate_proxy_url(url)
    return value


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
    proxies: dict[str, str] | list[str | dict[str, str]] | None = None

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
            if value.startswith(("{", "[")):
                try:
                    value = json.loads(value)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        "proxies must be a URL, a JSON object, or a JSON array"
                    ) from exc
            else:
                _validate_proxy_url(value)
                return {"http": value, "https": value}
        if isinstance(value, dict):
            return _validate_proxy_mapping(value)
        if isinstance(value, list):
            if not value:
                raise ValueError("proxies list must not be empty")
            normalized = []
            for item in value:
                if isinstance(item, str):
                    _validate_proxy_url(item)
                    normalized.append(item)
                elif isinstance(item, dict):
                    normalized.append(_validate_proxy_mapping(item))
                else:
                    raise ValueError(
                        "each proxy must be a URL or a mapping of protocols to URLs"
                    )
            return normalized
        raise ValueError(
            "proxies must be a URL, a mapping of protocols to URLs, or a list of proxies"
        )


config = Settings()
_INITIAL_VALUES = config.model_dump()

_proxy_lock = threading.Lock()
_proxy_index = 0
_last_proxies_ref: object = None


def next_proxy() -> dict[str, str] | None:
    """Return the proxy mapping to use for the next HTTP request.

    A single mapping is returned unchanged. A list of proxies is rotated
    round-robin, one entry per request.
    """
    proxies = config.proxies
    if proxies is None:
        return None
    if isinstance(proxies, dict):
        return proxies
    global _proxy_index, _last_proxies_ref
    with _proxy_lock:
        if proxies is not _last_proxies_ref:
            _last_proxies_ref = proxies
            _proxy_index = 0
        entry = proxies[_proxy_index % len(proxies)]
        _proxy_index += 1
    if isinstance(entry, str):
        return {"http": entry, "https": entry}
    return entry


def configure(
    *,
    locale: SupportedLocale | None = None,
    proxies: dict[str, str] | list[str | dict[str, str]] | str | None = ...,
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
