# Errors and reliability

`imdbinfo` exposes a dedicated exception hierarchy. Catch the base
`ImdbinfoError` when one handling path is sufficient, or catch a more specific
type to distinguish network, WAF, GraphQL, and parsing failures.

```python
from imdbinfo import GraphQLError, ImdbinfoError, ParseError, get_movie

try:
    movie = get_movie("tt0133093")
except GraphQLError as error:
    print("IMDb GraphQL request failed:", error.status_code, error.errors)
except ParseError as error:
    print("Title missing from IMDb response:", error.url)
except ImdbinfoError as error:
    print("imdbinfo failed:", error)
```

`HTTPError` and `WAFError` include the HTTP status, requested URL, and a
truncated response body for HTML requests. For `get_movie`, `GraphQLError`
reports a non-200 status or a GraphQL error list; `ParseError` reports a
missing title in the GraphQL response.

!!! tip
    Treat IMDb data as a remote dependency: set application-level timeouts
    where appropriate, retry conservatively, and handle absent optional
    fields in returned models.
