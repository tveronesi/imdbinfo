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
"""Central registry for in-memory LRU caches.

All ``@lru_cache``-decorated functions in :mod:`imdbinfo.services` register
themselves here via :func:`register_cache`.  :func:`clear_all_caches` then
iterates the registry instead of hand-listing every cache, so a new cached
function can never be forgotten.

This module has no imports from the rest of the package, so it can be imported
by both :mod:`imdbinfo.locale` and :mod:`imdbinfo.services` without creating a
circular import.
"""

from typing import Any, List

# Functions decorated with functools.lru_cache (or compatible wrappers) that
# expose a ``cache_clear`` method.
_REGISTERED_CACHES: List[Any] = []


def register_cache(cached_fn: Any) -> Any:
    """Register a cached callable so :func:`clear_all_caches` can clear it.

    Returns ``cached_fn`` unchanged, so it can be used as a decorator::

        @register_cache
        @lru_cache(maxsize=128)
        def foo(): ...
    """
    _REGISTERED_CACHES.append(cached_fn)
    return cached_fn


def clear_all_caches() -> None:
    """Clear every registered in-memory LRU cache."""
    for cached_fn in _REGISTERED_CACHES:
        cached_fn.cache_clear()
