# Configuration

`imdbinfo` exposes a small, validated runtime configuration object that holds
the active **locale** and optional **proxy** settings. Values can be set in
code, loaded from environment variables, or read from a `.env` file.

## Settings

| Setting | Default | Description |
| :--- | :--- | :--- |
| `locale` | `"en"` | Locale used for IMDb requests. One of `en`, `fr-ca`, `fr`, `hi`, `de`, `it`, `es`, `pt`, `es-es`. |
| `proxies` | `None` | Proxy URL, mapping of protocol to URL (`http`, `https`, `socks4`, `socks5`), or list of proxies rotated round-robin across requests, applied to every HTTP transport. |

## Set values in code

Use the helper functions or the shared `config` object:

```python
from imdbinfo import set_locale, get_locale, set_proxy, get_proxy

set_locale("it")
print(get_locale())          # "it"

set_proxy("http://proxy.example:8080")
print(get_proxy())           # {"http": "http://proxy.example:8080", "https": "http://proxy.example:8080"}
```

You can also update several settings at once with `configure`:

```python
from imdbinfo import configure

configure(locale="fr", proxies={"https": "https://proxy.example:8443"})
```

### Several proxies (rotation)

Pass a list of proxies to rotate through them round-robin, one proxy per HTTP
request. Each item can be a URL (applied to both `http` and `https`) or a
protocol mapping:

```python
from imdbinfo import configure, set_proxy, get_proxy

configure(
    proxies=[
        "http://user:pass@proxy1.example:8080",
        "http://user:pass@proxy2.example:8080",
        "socks5://proxy3.example:1080",
    ]
)

# or with per-protocol mappings:
set_proxy(
    [
        {"http": "http://proxy1.example:8080", "https": "http://proxy1.example:8080"},
        {"http": "http://proxy2.example:8080", "https": "http://proxy2.example:8080"},
    ]
)

print(get_proxy())
```

Requests are assigned proxies in order (`proxy1`, `proxy2`, `proxy3`,
`proxy1`, ...). A WAF challenge and its retry within the same request reuse the
same proxy. Setting a new proxy list restarts rotation from the first entry.

`reset_config()` restores the values loaded when `imdbinfo` was imported:

```python
from imdbinfo import reset_config

reset_config()
```

## Environment variables and `.env`

Settings are loaded from environment variables prefixed with `IMDBINFO_` (and
from a `.env` file in the working directory):

```bash
export IMDBINFO_LOCALE=it
export IMDBINFO_PROXIES=http://proxy.example:8080
```

```dotenv
# .env
IMDBINFO_LOCALE=it
IMDBINFO_PROXIES=http://proxy.example:8080
```

`IMDBINFO_PROXIES` accepts a single URL (applied to both `http` and `https`), a
JSON object mapping protocols to URLs, or a JSON array of proxies to rotate:

```bash
export IMDBINFO_PROXIES='["http://proxy1.example:8080", "http://proxy2.example:8080"]'
```

```dotenv
# .env
IMDBINFO_PROXIES=["http://proxy1.example:8080", "http://proxy2.example:8080"]
```

## Validation

Invalid values raise a Pydantic `ValidationError`:

- `locale` must be one of the supported locales (case and surrounding
  whitespace are normalized).
- `proxies` must be a valid `http`, `https`, `socks4`, or `socks5` URL, a
  mapping of protocol to URL, or a non-empty list of URLs / protocol mappings.

## Locale

See [Locales and caching](locales-and-caching.md) for how the locale affects
requests and how it interacts with the cache.
