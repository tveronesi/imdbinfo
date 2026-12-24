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
"""HTTP transport layer for imdbinfo.

Handles HTML/Next.js scraping, GraphQL requests, caching, WAF cookies, and
proxy rotation. Service functions in :mod:`imdbinfo.services` call into this
module; nothing here is part of the public API.
"""

import json
import logging
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import niquests
from curl_cffi import requests as curl_requests
from imdbinfo_aws.aws import AwsSolver
from lxml import html

from .cache import register_cache
from .config import next_proxy
from .exceptions import GraphQLError, HTTPError, ParseError, WAFError
from .waf_cache import (
    _delete_waf_cookie_file,
    _load_waf_cookies,
    _save_waf_cookies,
)

IMPERSONATE = "chrome"

logger = logging.getLogger(__name__)

GRAPHQL_URL = "https://api.graphql.imdb.com/"

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
HEADERS = {
    "connection": "keep-alive",
    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "priority": "u=0, i",
    "sec-ch-ua": '"Not(A:Brand";v="8", "Chromium";v="144", "Google Chrome";v="144"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "sec-fetch-dest": "document",
    "sec-fetch-mode": "navigate",
    "sec-fetch-site": "same-origin",
    "upgrade-insecure-requests": "1",
    "user-agent": f"{USER_AGENT}",
}


def _get_cookies(text, user_agent):
    logger.debug("Starting WAF challenge solver...")
    try:
        solver = AwsSolver(user_agent=user_agent, domain="www.imdb.com")
        token = solver.solve(text)
        logger.debug("WAF token successfully obtained")
        return {
            "aws-waf-token": token,
        }
    except Exception as e:
        logger.error("WAF challenge resolution failed: %s", e, exc_info=True)
        raise


@register_cache
@lru_cache(maxsize=1024)
def _request_json_url(url: str) -> Any:
    """Fetch and parse __NEXT_DATA__ JSON from an IMDb URL.

    Results are cached with :func:`functools.lru_cache` (maxsize=1024).
    """
    resp = _request_handler(url)
    if resp.status_code != 200:
        logger.error("Error fetching %s: %s", url, resp.status_code)
        response_text = (resp.text or "")[:500]
        if resp.status_code == 202:
            raise WAFError(
                f"AWS WAF enforcement blocked the request to {url} (HTTP 202). "
                "Try again later, or use a different IP / proxy.",
                status_code=202,
                url=url,
                response_text=response_text,
            )
        raise HTTPError(
            f"Error fetching {url}: HTTP {resp.status_code}",
            status_code=resp.status_code,
            url=url,
            response_text=response_text,
        )

    tree = html.fromstring(resp.content or b"")
    script = tree.xpath('//script[@id="__NEXT_DATA__"]/text()')
    if not script or type(script) is not list:
        logger.error("No script found with id '__NEXT_DATA__'")
        raise ParseError(
            f"No '__NEXT_DATA__' script tag found in the response from {url}",
            url=url,
        )
    raw_json = json.loads(str(script[0]))
    return raw_json


def _browser_get(
    url: str, cookies: Optional[Dict] = None, proxies: Optional[Dict] = None
) -> Any:
    # Only send headers that are consistent with curl_cffi's impersonated
    # fingerprint. Overriding the user-agent / sec-ch-ua headers breaks that
    # match and IMDb answers 405 instead of the WAF challenge.
    return curl_requests.get(
        url,
        headers={"accept-language": "en-US,en;q=0.9"},
        cookies=cookies,
        impersonate=IMPERSONATE,
        proxies=proxies,
    )


def _http_get(
    url: str, cookies: Optional[Dict] = None, proxies: Optional[Dict] = None
) -> Any:
    # The WAF token is bound to the TLS fingerprint it was issued for, so any
    # request carrying it must use the same impersonated browser client.
    if cookies:
        return _browser_get(url, cookies, proxies=proxies)
    return niquests.get(url, headers=HEADERS, proxies=proxies)


def _request_handler(url: str) -> Any:
    waf_cookies = _load_waf_cookies()
    proxies = next_proxy()
    resp = _http_get(url, waf_cookies, proxies=proxies)
    if resp.status_code == 200:
        return resp
    # Non-200: invalidate cached cookies and request fresh ones
    logger.debug(
        "Non-200 response (%s) for %s — invalidating cached WAF cookies and refreshing",
        resp.status_code,
        url,
    )
    _delete_waf_cookie_file()
    try:
        challenge_text = resp.text
        if resp.status_code == 405:
            # The plain niquests fingerprint gets a hard 405. Fetch the actual
            # WAF challenge with the impersonated browser before solving it.
            logger.debug("Fetching WAF challenge through browser client for %s", url)
            challenge_text = _browser_get(url, proxies=proxies).text
        waf_cookies = _get_cookies(challenge_text, USER_AGENT)
        _save_waf_cookies(waf_cookies)
        logger.debug("WAF cookies refreshed — retrying %s", url)
        resp = _http_get(url, waf_cookies, proxies=proxies)
        if resp.status_code != 200:
            logger.warning(
                "Request still non-200 (%s) after WAF cookie refresh for %s — "
                "discarding cookies, will retry fresh on next call",
                resp.status_code,
                url,
            )
            _delete_waf_cookie_file()
    except Exception as waf_exc:
        logger.debug(
            "WAF solver failed, response will be evaluated upstream: %s", waf_exc
        )
        _delete_waf_cookie_file()

    return resp


def _request_graphql_http(headers, search_term, payload, url) -> Any:
    headers = {
        "Referer": "https://www.imdb.com/",
        "x-imdb-client-name": "imdb-web-next",
        **headers,
    }
    resp = niquests.post(url, headers=headers, json=payload, proxies=next_proxy())
    if resp.status_code != 200:
        logger.error("GraphQL request failed: %s", resp.status_code)
        raise GraphQLError(
            f"GraphQL request failed for {search_term!r}: HTTP {resp.status_code}",
            url=url,
            query_term=search_term,
            status_code=resp.status_code,
            response_text=(resp.text or "")[:500],
        )
    data = resp.json()
    if "errors" in data:
        logger.error("GraphQL error: %s", data["errors"])
        raise GraphQLError(
            f"GraphQL error for {search_term!r}: {data['errors']}",
            url=url,
            query_term=search_term,
            errors=data["errors"],
        )
    return data


@register_cache
@lru_cache(maxsize=1024)
def _request_graphql_cached(
    payload_str: str,
    search_term: str,
    url: str,
    headers_tuple: tuple,
) -> Any:
    headers = dict(headers_tuple)
    payload = json.loads(payload_str)
    return _request_graphql_http(headers, search_term, payload, url)


def _request_graphql_url(headers, search_term, payload, url=GRAPHQL_URL) -> Any:
    """Fetch and parse GraphQL response from IMDb.

    Results are cached with :func:`functools.lru_cache` (maxsize=1024) based on
    the serialized payload and country code.
    """
    headers = {
        "Referer": "https://www.imdb.com/",
        "x-imdb-client-name": "imdb-web-next",
        **headers,
    }
    return _request_graphql_cached(
        json.dumps(payload, sort_keys=True),
        search_term,
        url,
        tuple(sorted(headers.items())),
    )


_request_graphql_url.cache_clear = _request_graphql_cached.cache_clear
_request_graphql_url.cache_info = _request_graphql_cached.cache_info


def _paginate_title_graphql(
    headers: Dict[str, str],
    query: str,
    title_id: str,
    base_variables: Dict[str, Any],
    extract_connection,
    max_pages: int = 20,
) -> Tuple[dict, List[dict]]:
    """Fetch all paginated edges for a GraphQL ``title`` connection."""
    edges: List[dict] = []
    first_title: Optional[dict] = None
    after: Optional[str] = None

    for _ in range(max_pages):
        variables = dict(base_variables)
        if after is not None:
            variables["after"] = after
        data = _request_graphql_url(
            headers, title_id, {"query": query, "variables": variables}, GRAPHQL_URL
        )
        title = (data.get("data") or {}).get("title")
        if not title:
            raise ParseError(
                f"Title {title_id} not found in GraphQL response", url=GRAPHQL_URL
            )
        if first_title is None:
            first_title = title
        conn = extract_connection(title) or {}
        edges.extend(conn.get("edges") or [])
        page_info = conn.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        next_cursor = page_info.get("endCursor")
        if not next_cursor or next_cursor == after:
            break
        after = next_cursor

    return first_title or {}, edges
