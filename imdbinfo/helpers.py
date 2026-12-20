"""Public helpers for reading and updating the shared imdbinfo configuration."""

from typing import Dict, List, Optional, Union

from .config import config, configure
from .locale import get_locale, set_locale

ProxyEntry = Union[str, Dict[str, str]]
Proxies = Union[Dict[str, str], List[ProxyEntry], str]


def set_proxy(proxies: Optional[Proxies]) -> None:
    """Set the proxy mapping (or list of proxies to rotate) used by HTTP transports."""
    configure(proxies=proxies)


def get_proxy() -> Optional[Union[Dict[str, str], List[ProxyEntry]]]:
    """Return the currently configured proxy mapping or proxy list."""
    return config.proxies


__all__ = [
    "get_locale",
    "set_locale",
    "get_proxy",
    "set_proxy",
]
