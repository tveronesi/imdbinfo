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
