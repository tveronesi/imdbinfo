"""Public helpers for reading and updating the shared imdbinfo configuration."""

from typing import Dict, Optional, Union

from .config import config, configure
from .locale import get_locale, set_locale


def set_proxy(proxies: Optional[Union[Dict[str, str], str]]) -> None:
    """Set the proxy mapping used by all HTTP transports."""
    configure(proxies=proxies)


def get_proxy() -> Optional[Dict[str, str]]:
    """Return the currently configured proxy mapping."""
    return config.proxies


__all__ = [
    "get_locale",
    "set_locale",
    "get_proxy",
    "set_proxy",
]
