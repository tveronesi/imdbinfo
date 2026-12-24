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
"""In-memory + on-disk cache for AWS WAF cookies.

Extracted from :mod:`imdbinfo.services` so the transport module does not have
to juggle three unrelated caching concepts.  The behaviour is unchanged:

- ``_waf_cookies`` is an in-memory mirror of the on-disk cookie file.
- ``_UNSET`` marks "not yet loaded this process" (triggers a one-time file read).
- ``None`` marks "known to be absent" (no file / invalidated).
- ``dict`` holds valid cookies ready to use.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_WAF_COOKIE_FILE = Path.cwd() / ".cache" / "imdbinfo" / "waf_cookies.json"

# In-memory mirror of the on-disk cookie cache.
# _UNSET  → not yet loaded this process (triggers a one-time file read).
# None    → known to be absent (no file / invalidated).
# dict    → valid cookies ready to use.
_UNSET = object()
_waf_cookies: Any = _UNSET


def _load_waf_cookies() -> Optional[Dict]:
    """Return WAF cookies from the in-memory cache.

    On first call per process the cache is populated from disk (one file read
    only).
    """
    global _waf_cookies
    if _waf_cookies is not _UNSET:
        return _waf_cookies  # fast path — already in memory
    try:
        if _WAF_COOKIE_FILE.exists():
            data = json.loads(_WAF_COOKIE_FILE.read_text(encoding="utf-8"))
            logger.debug("Loaded WAF cookies from %s", _WAF_COOKIE_FILE)
            _waf_cookies = data
            return _waf_cookies
    except Exception as exc:
        logger.debug("Could not load WAF cookies from cache file: %s", exc)
    _waf_cookies = None
    return None


def _save_waf_cookies(cookies: Dict) -> None:
    """Update the in-memory cache and persist to disk."""
    global _waf_cookies
    _waf_cookies = cookies
    try:
        _WAF_COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _WAF_COOKIE_FILE.write_text(json.dumps(cookies), encoding="utf-8")
        logger.debug("Saved WAF cookies to %s", _WAF_COOKIE_FILE)
    except Exception as exc:
        logger.debug("Could not save WAF cookies to cache file: %s", exc)


def _delete_waf_cookie_file() -> None:
    """Clear the in-memory cache and remove the on-disk file."""
    global _waf_cookies
    _waf_cookies = None
    try:
        if _WAF_COOKIE_FILE.exists():
            _WAF_COOKIE_FILE.unlink()
            logger.debug("Deleted WAF cookie cache file %s", _WAF_COOKIE_FILE)
    except Exception as exc:
        logger.debug("Could not delete WAF cookie cache file: %s", exc)
