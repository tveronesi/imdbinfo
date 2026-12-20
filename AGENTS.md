# AGENTS.md — imdbinfo

> [!IMPORTANT]
> **REGOLA PER GLI AGENTI AI (Manutenzione & Risparmio Token):**
> Questo file funge da "single source of truth" architetturale e operativo per gli agenti che lavorano sulla codebase.
> **Ogni volta che si introducono modifiche architetturali, convenzioni chiave, refactoring (es. caching, deprecations, opzioni di runtime) o variazioni nelle pipeline CI/CD, l'agente DEVE aggiornare tempestivamente questo file.**
> Mantenere `AGENTS.md` aggiornato evita sprechi di token nelle sessioni future (evita ri-esplorazioni del codice, consultazioni ripetute dei workflow GitHub Actions o assunzioni errate).

---

## Overview

`imdbinfo` is a Python library (no API key required) that retrieves IMDb data via:
- **GraphQL API** — posts to `https://api.graphql.imdb.com/` for all public endpoints: title details (`get_movie`), search (`search_title`), awards (`get_awards`), person details (`get_name`), episodes (`get_season_episodes`, `get_episodes`, `get_all_episodes`), AKAs, trivia, reviews, parental guide, quotes, media gallery, and filmography.
- **HTML scraping (legacy transport)** — `_request_json_url` / `_request_handler` (with `imdbinfo-aws` WAF solver) remains in `services.py` as transport infrastructure, though all active public service entry points now use GraphQL.

## Architecture

```
imdbinfo/
  __init__.py       # Public API surface — re-exports from services.py and exceptions.py
  services.py       # Entry points; HTTP transport; GraphQL pagination & LRU caches
  parsers.py        # Stateless parse_json_* functions; all use jmespath + model factories
  graphql_queries.py # GraphQL query documents (MOVIE_QUERY, AWARDS_QUERY, NAME_QUERY, SEASON_EPISODES_QUERY, ALL_EPISODES_QUERY)
  graphql_adapter.py # Adapts GraphQL payloads to __NEXT_DATA__ shapes for parsers.py
  models.py         # Pydantic models; factory classmethods (from_directors, from_cast, …)
  transformers.py   # Pure helper functions (_release_date, _dict_votes_, _certificates_to_dict, …)
  locale.py         # Locale normalization and URL/country-code helpers
  config.py         # Centralized pydantic-settings config (locale, proxies; env IMDBINFO_*)
  helpers.py        # Public config helpers (set_locale/get_locale, set_proxy/get_proxy)
  cache.py          # Central LRU-cache registry (register_cache, clear_all_caches)
  waf_cache.py      # In-memory + on-disk WAF cookie cache (_waf_cookies, load/save/delete)
  exceptions.py     # Exception hierarchy: ImdbinfoError → HTTPError → WAFError, GraphQLError, ParseError

imdbinfo_aws/       # Separate installed package (imdbinfo-aws on PyPI)
  aws.py            # AWS WAF solver (curl_cffi + AES-GCM) — called automatically on non-200 in _request_handler
```

Data flow for `get_movie` / `get_awards` / `get_name` / `get_season_episodes` / `get_all_episodes`:
- Each delegates to a helper (`_get_movie_graphql`, `_get_awards_graphql`, `_get_name_graphql`, `_get_season_episodes_graphql`, `_get_all_episodes_graphql`), which queries `GRAPHQL_URL` via `_request_graphql_url` (with cursor pagination via `_paginate_title_graphql` for awards and episodes), adapts the payload in `graphql_adapter.py`, and parses it with `parse_json_*`. Service-layer helpers are not cached — caching happens only at the transport layer (see Caching below). GraphQL errors raise `GraphQLError`; a missing `title` or `name` raises `ParseError`.

Data flow for `get_akas` / `get_trivia` / `get_reviews` / `get_parental_guide` / `get_all_interests` / `get_media_gallery` / `get_quotes`:
- These call the shared helper `_get_extended_title_info(imdb_id, lang)` which makes a single GraphQL request.

Data flow for `get_filmography`:
- Uses `_get_extended_name_info(person_id, lang, role_values)` for GraphQL name credits.

## Key Conventions

- **IMDb ID normalisation** — all public functions accept IDs with or without `tt`/`nm` prefix; `normalize_imdb_id()` strips non-digits, zero-pads to 7 digits.
- **Locale** — injected as a URL path segment (e.g. `imdb.com/it/title/…`). `en` produces an empty string. Set globally via `from imdbinfo.locale import set_locale; set_locale("it")`. Service methods do not accept a `locale` parameter. The active locale is stored in `config.locale` (see `config.py`); `set_locale`/`get_locale` live in `locale.py` and are re-exported from `helpers.py` and the package root.
- **Configuration** — `config.py` defines a `pydantic-settings` `Settings` object (`config`) holding `locale` and `proxies`. Values load from `IMDBINFO_*` env vars / `.env`, or via `configure(...)`. `set_proxy`/`get_proxy` update and read `config.proxies`, which `services.py` passes to every HTTP transport (`niquests.get/post`, `curl_cffi`). `reset_config()` restores import-time values. `max_items_*` limits are not yet wired.
- **Caching** — Caching happens **only at the transport layer** (no service-layer `@lru_cache`). Every `@lru_cache` in `services.py` is wrapped with `@register_cache` (from `cache.py`), which appends it to a central registry. `cache.clear_all_caches()` iterates the registry, so new cached functions are cleared automatically (no hand-maintained list). Both transport caches use `maxsize=1024`.
  - HTML/Next.js: `services._request_json_url` (keyed on URL, which incorporates the locale path segment).
  - GraphQL API: `services._request_graphql_url` delegates to `_request_graphql_cached` (keyed on serialized JSON payload string, search term, URL, and headers tuple containing country code).
  Because both caches incorporate the locale (via URL path or country code in headers), `set_locale(locale, clear_cache=False)` **does not invalidate caches by default**, ensuring full multi-locale retention in memory without cache thrashing. Call `clear_all_caches()` (exported from `imdbinfo` and `cache.py`; `set_locale(..., clear_cache=True)` calls the same registry) to bust all active caches across the library.
  - `_get_extended_name_info` normalizes `roles` via `_normalize_roles()`, so `None`, `[]`, and an explicit main-roles list produce the same request (and thus share one transport cache entry).
- **Filmography Role Filtering** — `get_filmography` filters by default on main roles (`CreditRole.ACTOR`, `CreditRole.ACTRESS`, `CreditRole.DIRECTOR`, `CreditRole.WRITER`, `CreditRole.PRODUCER`) to avoid hitting IMDb's 250-item GraphQL ceiling, which would otherwise "ghost" iconic credits (e.g. *Citizen Kane* for Orson Welles). Use the `roles` parameter with `CreditRole` enums for custom filtering.
- **Model ID fields** — `Person` and `MovieBriefInfo` carry three redundant ID fields: `id` (no prefix), `imdb_id` (no prefix, alias of `id`), `imdbId` (with `tt`/`nm` prefix). Maintain all three when adding models.
- **Parser helpers** — use `pjmespatch(query, data, post_process, *args)` for jmespath extraction with optional transformer. Don't use `jmespath.search` directly in parsers.
- **Credit category mapping** — `newCreditCategoryIdToOldCategoryIdObject` in `parsers.py` maps Amazon URN strings to human-readable category names (e.g. `"actor"`, `"director"`). Update this dict when IMDb adds new credit categories.
- **Series vs. episode detection** — use `SERIES_IDENTIFIERS` / `EPISODE_IDENTIFIERS` tuples from `models.py`; `MovieDetail.is_series()` and `is_episode()` delegate to these.
- **Exceptions** — always raise from `exceptions.py`, never bare `Exception`. Hierarchy: `ImdbinfoError` → `HTTPError` (carries `status_code`, `url`, `response_text`) → `WAFError` (HTTP 202); `GraphQLError` (carries `status_code`, `url`, `query_term`, `errors`, `response_text`); `ParseError` (carries `url`). All are exported from the top-level package.
- **Polymorphic `get_movie` return** — `parse_json_movie` returns `TvSeriesDetail` (adds `info_series`) for series kinds, `TvEpisodeDetail` (adds `info_episode`) for episode kinds, and plain `MovieDetail` otherwise. Always annotate return types as `Optional[MovieDetail]`; use `movie.is_series()` / `movie.is_episode()` before accessing `info_series` / `info_episode`.
- **`duration` is in minutes** — `MovieDetail.duration` is stored as whole minutes, truncating fractional minutes from raw seconds. `BulkedEpisode.duration` is in seconds.
- **v2 → v1 parser fallbacks** — several parsers (directors, credits, jobs) try a `*_v2` path first (`crewV2`, `released.edges`, `professions[*]`) and silently fall back to the legacy path when the v2 key is absent. Preserve both paths when updating parsers.
- **`title` vs `title_localized`** — on `MovieDetail` and `MovieBriefInfo`, `title` is the original title; `title_localized` is the locale-specific title. `MovieBriefInfo.title_localized` is a non-optional field (never `None`).

## CI/CD & Release Pipelines

GitHub Actions workflows are located in `.github/workflows/`:

| Workflow File | Name | Trigger Events | Azione / Scopo |
|---|---|---|---|
| `pypi-publish.yml` | **Build and Publish to PyPI** | `push` tag `v*.*.*` (es. `v0.16.0`) | **RILASCIO UFFICIALE IN PRODUZIONE**: Esegue `pytest`, compila i pacchetti wheel/sdist (`python -m build`), pubblica su PyPI di produzione tramite token segreto (`twine upload`), estrae le note da `CHANGELOG.md` e crea la GitHub Release. |
| `push-test.yml` | **Build and Publish to PyPI (on test branch)** | `push` su branch `test`, `pull_request`, o `workflow_dispatch` | Esegue `pytest` e `python -m build` a scopo di test / staging. |
| `pr-test.yml` | **Run Tests (PR & manual)** | `pull_request` su qualunque branch, o `workflow_dispatch` | Esegue `pytest tests/` per validare le PR prima del merge. |
| `docs-pages.yml` | **Deploy documentation to GitHub Pages** | `push` su branch `develop` o `main` (se modificati docs, src o config) o `workflow_dispatch` | Costruisce con `mkdocs build --strict` e pubblica su GitHub Pages (`tveronesi.github.io/imdbinfo/`). Richiede Pages impostato su "GitHub Actions" nelle repo settings. |
| `create-release.yml` | **Create GitHub Release** | `workflow_dispatch` manuale con input `tag` | Crea manualmente una release GitHub per un tag specificato leggendo `CHANGELOG.md`. |

> [!WARNING]
> **Branch vs Tag nei rilasci:**
> - Pushare un branch come `release/v0.16.0` o `develop` **NON attiva la pubblicazione su PyPI**.
> - Pushare un tag che rispetta il pattern `v*.*.*` (es. `git push origin v0.16.0`) **fa partire IMMEDIATAMENTE la pubblicazione su PyPI e la release GitHub**.
> - Ricordare che in Git i tag non appartengono a un singolo branch ma puntano a un commit specifico.

## Developer Workflows

All development commands must be run through Docker (see [EXECUTION DEV Environment](#execution-dev-environment)).

**Install / update dependencies for development:**
```bash
docker run --rm -v $PWD:/app -w /app imdbinfo:latest pip install -e ".[dev]"
```

**Run tests (no network required — all tests use local fixtures):**
```bash
docker run --rm -v $PWD:/app -w /app -e PYTHONPATH=/app imdbinfo:latest pytest
```

CI runs `pytest tests/`. Dev tools (`ruff`, `black`, `mypy`) are in `[dev]` dependencies but have no config sections in `pyproject.toml`.

**Test fixtures** live in `tests/sample_json_source/` as JSON files (`sample_resource.json`, `sample_search.json`, `sample_series.json`, `sample_episode.json`, `sample_person.json`, `sample_episodes.json`). `conftest.py` stubs the `niquests` module at import time so the package loads in environments without it.

Test files: `test_services.py` (monkeypatches niquests for HTTP), `test_parsers.py`, `test_models.py`, `test_locale.py`, `test_functions.py`, `test_field_defaults.py`, `test_awards.py`, `test_waf_cookie_cache.py`, `test_filmography_roles.py`.

**Adding a new parser:**
1. Add `parse_json_<name>` in `parsers.py` using `pjmespatch` + model factory.
2. Add a service function in `services.py` that calls `_request_json_url` or `_request_graphql_url`, then the parser.
3. Export from `__init__.py` and add to `__all__`.
4. Add a sample JSON fixture and a test in `tests/test_parsers.py`.

**Reference JSON files** at project root (`it_title_tt*.json`) are real IMDb response snapshots used for manual inspection — not consumed by tests.

## External Dependencies

| Package | Role |
|---|---|
| `niquests` | HTTP client (drop-in requests replacement) |
| `lxml` | HTML parsing to extract `__NEXT_DATA__` |
| `jmespath` | JSON querying inside parsers |
| `pydantic` | Model validation and serialisation |
| `pydantic-settings` | Environment-backed runtime configuration |
| `python-dotenv` | Optional `.env` configuration loading |
| `imdbinfo-aws` | Separate package; contains `curl_cffi` + `cryptography` WAF solver (`imdbinfo_aws/aws.py`) |

## WAF Handling

`imdbinfo_aws/aws.py` (installed as `imdbinfo-aws`) is an AWS WAF bypass invoked automatically whenever `_request_handler` receives a non-200 response. It builds a browser fingerprint, encrypts it with a hardcoded AES-GCM key, and submits it via `curl_cffi` to obtain an `aws-waf-token` cookie.

WAF cookies are **persisted to disk** at `.cache/imdbinfo/waf_cookies.json` (relative to `cwd()`). The cache lives in `waf_cache.py` (`_waf_cookies`, `_UNSET`, `_load_waf_cookies`, `_save_waf_cookies`, `_delete_waf_cookie_file`); `services.py` imports these helpers. On each new process the file is read once into `_waf_cookies` (in-memory mirror). On any non-200 response the file is deleted, a fresh token is obtained and saved. There is no `WAF_ON` flag — the WAF path is always active.

## EXECUTION DEV Environment 

* **ALWAYS use Docker for ANY development command** (tests, scripts, mkdocs, pip, python…). **NEVER use the local/host Python or pip, and never create local venvs.**
* Run from WSL (`wsl bash`), bind-mounting the current dir:

```bash
cd /mnt/c/Users/tiago/PycharmProjects/imdbinfo
docker run --rm -v $PWD:/app -w /app -e PYTHONPATH=/app imdbinfo:latest <command>
# e.g. docker run --rm -v $PWD:/app -w /app -e PYTHONPATH=/app imdbinfo:latest pytest
```

* `PYTHONPATH=/app` makes the bind-mounted source win over the package installed in the image.
* Docs tooling (extra `docs`) isn't in the image: install it inside a throwaway container, e.g. `docker run --rm -v $PWD:/app -w /app imdbinfo:latest sh -c 'pip install -q ".[docs]" && mkdocs build --strict'`.

* Search files, read dirs, consider using windows paths with /mnt/c/Users/tiago/… or use WSL for a more native experience.


The published documentation is available at
[tveronesi.github.io/imdbinfo](https://tveronesi.github.io/imdbinfo/).

To work on and serve documentation locally:

```bash
docker run --rm -it -v $PWD:/app -w /app -p 8000:8000 imdbinfo:latest sh -c 'pip install -q ".[docs]" && mkdocs serve -a 0.0.0.0:8000'
```

Build the deployable site and fail on broken documentation configuration with:

```bash
docker run --rm -v $PWD:/app -w /app imdbinfo:latest sh -c 'pip install -q ".[docs]" && mkdocs build --strict'
```

Pushes to `develop` publish the generated documentation through GitHub Pages.
