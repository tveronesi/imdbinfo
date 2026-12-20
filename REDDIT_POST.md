# imdbinfo – A typed, Pydantic-native Python library for IMDb data (no API key required)

Hey everyone! I've been building and maintaining **`imdbinfo`**, an open-source Python library (MIT licensed, Python 3.10+) for fetching structured IMDb data **without needing API keys or credentials**.

If you've ever needed IMDb metadata for a media organizer, data science project, bot, or personal script—and didn't want to deal with messy HTML scraping or incomplete datasets—`imdbinfo` gives you clean, **Pydantic-validated models** with full IDE autocompletion.

### Install

```bash
pip install imdbinfo
```

### Quick Start

```python
from imdbinfo import search_title, get_movie, get_name

# 1. Search titles & people (supports year, exact_match, TitleType filters)
results = search_title("The Matrix", year=1999)
for item in results.titles[:2]:
    print(f"{item.title} ({item.year}) - {item.imdbId}")

# 2. Get detailed movie / series / episode metadata
movie = get_movie("tt0133093")
print(f"{movie.title} ({movie.year}) — {movie.rating}/10 ({movie.votes:,} votes)")
print(f"Director: {', '.join(d.name for d in movie.directors)}")

# 3. Get person bio & known-for works
person = get_name("nm0000206")
print(f"{person.name} (Born: {person.birth_date})")
print(f"Known For: {', '.join(person.knownfor)}")
```

### Highlights

* **Pydantic-Native & Typed:** Clean models for movies, TV series (`is_series()`), episodes (`is_episode()`), people, awards, quotes, and media galleries.
* **TV Series & Bulk Episodes:** Fetch a single season (`get_season_episodes`) or every episode across all seasons in one call (`get_all_episodes`).
* **Smart Filmography Filtering (`CreditRole`):** IMDb's GraphQL endpoint caps responses at 250 items, which normally lets minor credits (*Self*, *Archive footage*, etc.) crowd out major works. `get_filmography()` filters to main roles by default (`actor`, `actress`, `director`, `writer`, `cinematographer`, `composer`) or lets you pass specific `CreditRole` enums.
* **Rich Extras:** `get_awards`, `get_quotes` (with speaker attribution), `get_media_gallery`, `get_parental_guide` (with spoiler flags), `get_akas`, `get_reviews`, `get_trivia`, and `get_all_interests`.
* **Built-in Caching & Localization:** Centralized LRU caching keeps repeated lookups instant, and `set_locale("it")` (or any supported locale) switches localized titles/metadata globally.
* **Automatic AWS WAF Handling:** Uses `curl_cffi` TLS impersonation + `imdbinfo-aws` under the hood with cached cookies so requests work reliably out of the box.
* **REST API Option:** There's also a companion FastAPI microservice wrapper called **[qdMovieAPI](https://github.com/tveronesi/qdMovieAPI)** built on top of `imdbinfo`.

### Links

* **GitHub:** https://github.com/tveronesi/imdbinfo
* **Documentation:** https://tveronesi.github.io/imdbinfo/
* **PyPI:** https://pypi.org/project/imdbinfo/

Feedback, feature requests, bug reports, and PRs are all very welcome!
