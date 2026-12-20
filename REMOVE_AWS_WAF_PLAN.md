# Plan: Remove AWS WAF (`imdbinfo-aws`) from `imdbinfo`

## 1. Background & Current State

All active public API functions in `imdbinfo` (`get_movie`, `search_title`, `get_awards`, `get_name`, `get_season_episodes`, `get_episodes`, `get_all_episodes`, `get_akas`, `get_reviews`, `get_trivia`, `get_parental_guide`, `get_filmography`, `get_all_interests`, `get_media_gallery`, and `get_quotes`) now query IMDb's GraphQL endpoint (`https://api.graphql.imdb.com/`) via `request_graphql_url` in `imdbinfo/services.py`.

The AWS WAF solver and HTML scraping transport in `imdbinfo/services.py` are no longer called by any public function. Removing them eliminates the `imdbinfo-aws` and `curl_cffi` dependencies, on-disk cookie state (`.cache/imdbinfo/waf_cookies.json`), and maintenance overhead.

---

## 2. Backward-Compatibility Decision (Choose Before Starting)

Decide whether to also remove the legacy HTML transport (`request_json_url` + `lxml`) and `WAFError` immediately or deprecate `WAFError` for one release:

- **Option A — Clean Removal (Recommended for next minor/major version, e.g. `0.17.0` or `1.0.0`):**
  Remove `imdbinfo-aws`, `curl_cffi`, `lxml`, `request_handler`, `request_json_url`, `WAFError`, and `HTTPError` (or keep `HTTPError` if desired for future non-GraphQL HTTP calls).
- **Option B — Phased Deprecation:**
  Remove `imdbinfo-aws`, `curl_cffi`, `request_handler`, and `request_json_url` now, but keep `WAFError` / `HTTPError` exported in `imdbinfo/exceptions.py` and `imdbinfo/__init__.py` as deprecated symbols for one release cycle so downstream `except WAFError:` imports do not break immediately.

*(The steps below assume Option A and note where Option B differs.)*

---

## 3. Execution Steps

### Step 1 — Remove Dependencies in Packaging & Repo Config
- **`pyproject.toml`:**
  - Remove `"curl_cffi"` (line 17) and `"imdbinfo-aws"` (line 22) from `[project].dependencies`.
  - If dropping `request_json_url` (no remaining HTML/`__NEXT_DATA__` scraping), also remove `"lxml"` (line 18) from `[project].dependencies`.
- **`.gitignore`:**
  - Remove `imdbinfo_aws` (line 10) once the local `imdbinfo_aws/` directory is deleted.
- **`Dockerfile`:**
  - No file edit needed, but rebuild the `imdbinfo:latest` Docker image after editing `pyproject.toml` so tests run without `imdbinfo-aws`, `curl_cffi`, or `lxml` installed.

### Step 2 — Clean Up `imdbinfo/services.py`
1. **Remove WAF & HTML scraping imports:**
   - Remove `from lxml import html` (line 30, if removing `request_json_url`).
   - Remove `from pathlib import Path` (line 24, if unused elsewhere in `services.py`).
   - Remove `from curl_cffi import requests as curl_requests` (line 75).
   - Remove `from imdbinfo_aws.aws import AwsSolver` (line 76).
   - Remove `HTTPError, WAFError` from `.exceptions` import (line 33), unless keeping `HTTPError` under Option B.
2. **Remove WAF state, cookie cache, and solver code:**
   - Remove `IMPERSONATE`, `_WAF_COOKIE_FILE`, `_UNSET`, `_waf_cookies`.
   - Remove `_load_waf_cookies`, `_save_waf_cookies`, `_delete_waf_cookie_file`.
   - Remove `get_cookies`, `USER_AGENT`, `HEADERS`, `_http_get`, `request_handler`.
   - Remove `_build_imdb_url` and `request_json_url` (lines 246–300) if removing legacy HTML transport.
3. **Update `clear_all_caches()`:**
   - Remove the `request_json_url.cache_clear()` check (lines 1685–1686).
4. **Update stale docstrings:**
   - Update `Raises` sections on GraphQL-backed functions that still mention `HTTPError` / `WAFError` (`get_all_interests`, `get_trivia`, `get_reviews`, `get_parental_guide`, `get_quotes`, `get_filmography`, `get_media_gallery` around lines 1007–1660) to document `GraphQLError` (and `ParseError` where applicable).

### Step 3 — Update Exceptions & Top-Level Exports
- **`imdbinfo/exceptions.py`:**
  - Remove `WAFError` (lines 70–86) and update the module docstring hierarchy diagram (lines 22–31).
  - If `request_json_url` is removed and nothing raises `HTTPError`, either remove `HTTPError` as well or keep it if desired for generic HTTP transport errors.
  - Update `ParseError` docstring (line 138) to remove the `__NEXT_DATA__` HTML script tag reference.
  - *(Option B: keep `WAFError` with a deprecation note in its docstring instead of deleting it.)*
- **`imdbinfo/__init__.py`:**
  - Remove `WAFError` (and `HTTPError`, if removed) from imports, docstring (line 62), and `__all__` (lines 111, 147).

### Step 4 — Remove WAF Debug Script & Local Artifacts
- **`examples/usage_example_waf_run.py`:**
  - Delete this tracked file (`git rm examples/usage_example_waf_run.py`), since it imports `imdbinfo_aws.aws.AwsSolver` and patches `services.get_cookies`.
- **Untracked local leftovers (optional local cleanup):**
  - Remove local `imdbinfo_aws/` directory and `.cache/imdbinfo/waf_cookies.json`.
  - Remove or update untracked `run_http_tests.py` if no longer needed (it patches `services._WAF_COOKIE_FILE` and `services._waf_cookies`).

### Step 5 — Update Test Suite
- **`tests/test_waf_cookie_cache.py`:**
  - Delete this file entirely (all 8 tests cover `_load_waf_cookies`, `_save_waf_cookies`, `_delete_waf_cookie_file`, and `request_handler`).
- **`tests/test_services.py`:**
  - Remove tests tied solely to `request_json_url` / `WAFError`:
    - `test_http_error_raised_on_non_200`
    - `test_waf_error_raised_on_202`
    - `test_waf_error_is_subclass_of_http_error` (or update to assert `GraphQLError` / `ParseError` subclass `ImdbinfoError`)
    - `test_parse_error_raised_when_no_next_data`
    - `test_http_error_metadata` (if `HTTPError` is removed)
    - `test_waf_error_metadata`
    - `test_request_json_url_caches`
    - `_make_get_stub` helper if unused.
  - Remove `HTTPError` / `WAFError` imports from `test_services.py`.
  - Note: Keep `tests/test_parsers.py`, `tests/test_awards.py` parser tests, and `tests/sample_json_source/*.json` fixtures intact—the stateless `parse_json_*` functions and `graphql_adapter.py` still rely on them.

### Step 6 — Update Documentation & Changelog
- **`docs/api/exceptions.md`:** Remove `WAFError` (and `HTTPError` if removed).
- **`docs/guides/errors.md`:** Remove references to `WAFError` / WAF failures and HTML `HTTPError` (lines 5, 20–21).
- **`README.md`:** Check and remove any mention of AWS WAF / `WAFError` / `curl_cffi` / `imdbinfo-aws`.
- **`AGENTS.md`:**
  - Remove `HTML scraping (legacy transport)` and `imdbinfo_aws/` from Overview/Architecture.
  - Update Caching section (remove `services.request_json_url` cache bullet).
  - Update Exceptions convention (remove `WAFError`, and `HTTPError` if removed).
  - Remove `lxml` and `imdbinfo-aws` from External Dependencies table.
  - Delete the `## WAF Handling` section and remove `test_waf_cookie_cache.py` from the test files list.
- **`CHANGELOG.md`:** Add an entry under `[Unreleased]` / next version documenting the removal of AWS WAF (`imdbinfo-aws`, `curl_cffi`, and legacy HTML scraping).

---

## 4. Verification Checklist

Run all verification inside Docker (per `AGENTS.md`):

1. **Rebuild image without removed dependencies:**
   ```bash
   docker build -t imdbinfo:latest .
   ```
2. **Confirm removed packages are not installed or imported:**
   ```bash
   docker run --rm imdbinfo:latest python -c "import imdbinfo; print(imdbinfo.__all__)"
   ```
3. **Run the full test suite:**
   ```bash
   docker run --rm -v $PWD:/app -w /app -e PYTHONPATH=/app imdbinfo:latest pytest
   ```
4. **Verify documentation builds strictly:**
   ```bash
   docker run --rm -v $PWD:/app -w /app imdbinfo:latest sh -c 'pip install -q ".[docs]" && mkdocs build --strict'
   ```
5. **Audit for stale references:**
   ```bash
   git grep -inE "waf|imdbinfo[-_]aws|curl_cffi|AwsSolver|request_handler|request_json_url|get_cookies"
   ```
   (Only historical `CHANGELOG.md` entries should remain.)
