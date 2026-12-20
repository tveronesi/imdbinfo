# Locales and caching

## Set a process-wide locale

Use `set_locale` before calling service functions to retrieve localized IMDb data:

```python
from imdbinfo import get_movie, search_title
from imdbinfo.locale import set_locale

set_locale("it")
movie = get_movie("tt0133093")

set_locale("es")
results = search_title("Money Heist")
```

`title` holds the original title, while `title_localized` holds the
locale-specific title when it is available. Supported values are `en`, `fr-ca`,
`fr`, `hi`, `de`, `it`, `es`, `pt`, and `es-es`. Invalid values fall back to
English.

The locale is stored in the shared configuration object and can also be set via
the `IMDBINFO_LOCALE` environment variable. See [Configuration](configuration.md)
for details, including proxy settings.

## Caching & multi-locale retention

HTTP responses and extended GraphQL queries are cached with an in-memory LRU cache
(with underlying HTTP responses cached up to 1024 entries). The cache automatically
keys entries by their complete URL (which embeds the requested locale), allowing
responses for different locales to coexist without cache thrashing.

To clear all in-memory LRU caches across services when a long-running process needs fresh data:

```python
from imdbinfo import clear_all_caches

clear_all_caches()
```

You can also pass `clear_cache=True` to `set_locale()` to explicitly invalidate caches upon changing locale:

```python
from imdbinfo.locale import set_locale

set_locale("it", clear_cache=True)
```
