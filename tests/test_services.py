import os
import json
from types import SimpleNamespace

from imdbinfo import services, transport, clear_all_caches

SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "sample_json_source")


def load_sample_text(filename: str) -> str:
    with open(os.path.join(SAMPLE_DIR, filename), encoding="utf-8") as f:
        return f.read()


def mock_get_factory(filename: str):
    json_text = load_sample_text(filename)
    html = f'<html><script id="__NEXT_DATA__">{json_text}</script></html>'.encode(
        "utf-8"
    )

    def mock_get(*args, **kwargs):
        return SimpleNamespace(status_code=200, content=html)

    return mock_get


def mock_post_factory(filename: str):
    json_text = load_sample_text(filename)

    def mock_post(*args, **kwargs):
        # Provide a .json() method so callers can get parsed JSON (as real requests.Response.json would)
        return SimpleNamespace(
            status_code=200, content=json_text, json=lambda: json.loads(json_text)
        )

    return mock_post


def test_get_movie(monkeypatch):
    title = {
        "id": "tt0133093",
        "titleType": {"id": "movie"},
        "titleText": {"text": "The Matrix"},
        "originalTitleText": {"text": "The Matrix"},
        "runtime": {"seconds": 8160},
    }

    def stub_post(url, *, headers, json, proxies=None):
        assert url == services.GRAPHQL_URL
        assert json["query"] == services.MOVIE_QUERY
        assert json["variables"] == {"id": "tt0133093"}
        return SimpleNamespace(status_code=200, json=lambda: {"data": {"title": title}})

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    clear_all_caches()
    movie = services.get_movie("133093")
    assert movie.imdbId == "tt0133093"
    assert movie.title == "The Matrix"
    assert movie.duration == 136


def test_get_all_episodes_with_missing_numbers(monkeypatch):
    edges = [
        {
            "node": {
                "id": "tt14136640",
                "titleText": {"text": "Joseph Losey"},
                "titleType": {"id": "tvEpisode"},
                "series": {"episodeNumber": {"seasonNumber": None, "episodeNumber": None}},
                "releaseDate": None,
                "runtime": {"seconds": 1800},
                "titleGenres": {"genres": [{"genre": {"text": "Documentary"}}]},
            }
        },
        {
            "node": {
                "id": "tt1234567",
                "titleText": {"text": "Numbered episode"},
                "titleType": {"id": "tvEpisode"},
                "series": {"episodeNumber": {"seasonNumber": 1, "episodeNumber": 2}},
                "releaseDate": {"year": 2020, "month": 5, "day": 10},
                "ratingsSummary": {"aggregateRating": 8.4, "voteCount": 120},
                "runtime": {"seconds": 2400},
            }
        },
    ]

    def stub_post(url, *, headers, json, proxies=None):
        assert url == services.GRAPHQL_URL
        assert json["query"] == services.ALL_EPISODES_QUERY
        assert json["variables"] == {"id": "tt0815353"}
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "data": {
                    "title": {
                        "id": "tt0815353",
                        "episodes": {
                            "episodes": {
                                "total": 2,
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "edges": edges,
                            }
                        },
                    }
                }
            },
        )

    clear_all_caches()
    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    episodes = services.get_all_episodes("tt0815353")
    assert len(episodes) == 2
    assert (episodes[0].season_number, episodes[0].episode_number) == (None, None)
    assert episodes[0].genres == ["Documentary"]
    assert episodes[0].duration == 1800
    assert (episodes[1].season_number, episodes[1].episode_number) == (1, 2)
    assert episodes[1].release_date == "2020-05-10"
    assert episodes[1].rating == 8.4


def test_search_title(monkeypatch):
    # Use POST mock for GraphQL-style search responses
    # allow setting 'post' even if the niquests stub doesn't define it by default
    monkeypatch.setattr(
        transport.niquests,
        "post",
        mock_post_factory("sample_search.json"),
        raising=False,
    )
    result = services.search_title("matrix")
    assert result.titles[0].title == "The Matrix"
    assert result.names


def test_search_title_includes_rating(monkeypatch):
    monkeypatch.setattr(
        transport.niquests,
        "post",
        mock_post_factory("sample_search.json"),
        raising=False,
    )
    result = services.search_title("matrix")
    assert result.titles[0].rating == 8.7
    assert result.titles[1].rating == 7.2
    assert result.titles[2].rating == 5.6


def test_get_name(monkeypatch):
    name_payload = {
        "id": "nm0000126",
        "nameText": {"text": "Kevin Costner"},
        "primaryImage": {"url": "https://example.com/kevin.jpg"},
        "bio": {"text": {"plainText": "Actor and filmmaker."}},
        "height": {"displayableProperty": {"value": {"plainText": "6' 1\" (1.85 m)"}}},
        "primaryProfessions": [{"category": {"id": "actor"}}],
        "birthDate": {"date": "1955-01-18"},
        "birthLocation": {"text": "Lynwood, California, USA"},
        "deathDate": None,
        "deathLocation": None,
        "deathCause": None,
        "knownForV2": {
            "credits": [
                {
                    "title": {"id": "tt0099348", "titleText": {"text": "Balla coi lupi"}},
                    "creditedRoles": {"edges": [{"node": {"text": "Lt. Dunbar"}}]},
                }
            ]
        },
        "professions": [
            {
                "professionCategory": {
                    "linkedCreditCategory": {
                        "categoryId": "amzn1.imdb.concept.name_credit_category.a9ab2a8b-9153-4edb-a27a-7c2346830d77"
                    }
                }
            }
        ],
        "creditGroupings": {
            "edges": [
                {
                    "node": {
                        "grouping": {
                            "groupingId": "amzn1.imdb.concept.name_credit_category.a9ab2a8b-9153-4edb-a27a-7c2346830d77",
                            "text": "Actor",
                        },
                        "credits": {
                            "edges": [
                                {
                                    "node": {
                                        "title": {
                                            "id": "tt0099348",
                                            "originalTitleText": {"text": "Dances with Wolves"},
                                            "titleText": {"text": "Balla coi lupi"},
                                            "titleType": {"id": "movie"},
                                            "primaryImage": {"url": "https://example.com/dw.jpg"},
                                            "releaseYear": {"year": 1990},
                                            "productionStatus": {
                                                "currentProductionStage": {"id": "released"}
                                            },
                                        }
                                    }
                                },
                                {
                                    "node": {
                                        "title": {
                                            "id": "tt33796461",
                                            "originalTitleText": {"text": "Headhunters"},
                                            "titleText": {"text": "Headhunters"},
                                            "titleType": {"id": "movie"},
                                            "primaryImage": None,
                                            "releaseYear": None,
                                            "productionStatus": {
                                                "currentProductionStage": {"id": "post_production"}
                                            },
                                        }
                                    }
                                },
                            ]
                        },
                    }
                }
            ]
        },
    }

    def stub_post(url, *, headers, json, proxies=None):
        assert url == services.GRAPHQL_URL
        assert json["query"] == services.NAME_QUERY
        assert json["variables"] == {"id": "nm0000126"}
        return SimpleNamespace(
            status_code=200, json=lambda: {"data": {"name": name_payload}}
        )

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    clear_all_caches()
    person = services.get_name("nm0000126")
    assert person.name == "Kevin Costner"
    assert "Balla coi lupi" in person.knownfor
    assert person.jobs == ["actor"]
    assert person.credits["actor"][0].title == "Dances with Wolves"
    assert person.credits["actor"][0].title_localized == "Balla coi lupi"
    assert person.unreleased_credits["actor"][0].title == "Headhunters"


def test_get_name_missing_graphql_name(monkeypatch):
    monkeypatch.setattr(
        transport.niquests,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200, json=lambda: {"data": {"name": None}}
        ),
        raising=False,
    )
    clear_all_caches()
    with pytest.raises(ParseError) as exc_info:
        services.get_name("nm9999997")
    assert exc_info.value.url == services.GRAPHQL_URL
    assert "nm9999997" in str(exc_info.value)


def test_get_season_episodes(monkeypatch):
    def stub_post(url, *, headers, json, proxies=None):
        assert url == services.GRAPHQL_URL
        assert json["query"] == services.SEASON_EPISODES_QUERY
        assert json["variables"] == {"id": "tt1520211", "season": "1"}
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "data": {
                    "title": {
                        "id": "tt1520211",
                        "episodes": {
                            "seasons": [{"number": 1}, {"number": 2}],
                            "totalEpisodes": {"total": 12},
                            "topRated": {
                                "edges": [
                                    {"node": {"id": "tt1589921", "ratingsSummary": {"aggregateRating": 9.2, "voteCount": 42000}}}
                                ]
                            },
                            "topTenEpisodes": {
                                "edges": [
                                    {"node": {"id": "tt1589921", "ratingsSummary": {"aggregateRating": 9.2, "voteCount": 42000}}}
                                ]
                            },
                            "episodes": {
                                "total": 1,
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "edges": [
                                    {
                                        "node": {
                                            "id": "tt1589921",
                                            "titleText": {"text": "Days Gone Bye"},
                                            "titleType": {"id": "tvEpisode"},
                                            "releaseYear": {"year": 2010},
                                            "releaseDate": {"year": 2010, "month": 10, "day": 31},
                                            "primaryImage": {"url": "https://example.com/ep1.jpg"},
                                            "plot": {"plotText": {"plainText": "Rick wakes up."}},
                                            "ratingsSummary": {"aggregateRating": 9.2, "voteCount": 42000},
                                            "series": {"episodeNumber": {"seasonNumber": 1, "episodeNumber": 1}},
                                        }
                                    }
                                ],
                            },
                        },
                    }
                }
            },
        )

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    clear_all_caches()
    res = services.get_season_episodes("tt1520211", season=1)
    assert res.series_imdbId == "tt1520211"
    assert res.season_number == 1
    assert res.total_series_seasons == 2
    assert res.total_series_episodes == 12
    assert res.top_rating_episode == 9.2
    assert len(res.episodes) == 1
    assert res.episodes[0].title == "Days Gone Bye"
    assert res.episodes[0].release_date == "2010-10-31"


def test_get_season_episodes_missing_graphql_title(monkeypatch):
    monkeypatch.setattr(
        transport.niquests,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200, json=lambda: {"data": {"title": None}}
        ),
        raising=False,
    )
    clear_all_caches()
    with pytest.raises(ParseError) as exc_info:
        services.get_season_episodes("tt9999997", season=1)
    assert exc_info.value.url == services.GRAPHQL_URL
    assert "tt9999997" in str(exc_info.value)


def test_get_all_episodes_paginates(monkeypatch):
    calls = []

    def stub_post(url, *, headers, json, proxies=None):
        calls.append(json["variables"])
        if len(calls) == 1:
            assert json["variables"] == {"id": "tt0096697"}
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "data": {
                        "title": {
                            "id": "tt0096697",
                            "episodes": {
                                "episodes": {
                                    "total": 2,
                                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                                    "edges": [
                                        {
                                            "node": {
                                                "id": "tt0000001",
                                                "titleText": {"text": "Ep 1"},
                                                "series": {"episodeNumber": {"seasonNumber": 1, "episodeNumber": 1}},
                                            }
                                        }
                                    ],
                                }
                            },
                        }
                    }
                },
            )
        assert json["variables"] == {"id": "tt0096697", "after": "c1"}
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "data": {
                    "title": {
                        "id": "tt0096697",
                        "episodes": {
                            "episodes": {
                                "total": 2,
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "edges": [
                                    {
                                        "node": {
                                            "id": "tt0000002",
                                            "titleText": {"text": "Ep 2"},
                                            "series": {"episodeNumber": {"seasonNumber": 1, "episodeNumber": 2}},
                                        }
                                    }
                                ],
                            }
                        },
                    }
                }
            },
        )

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    clear_all_caches()
    eps = services.get_all_episodes("tt0096697")
    assert len(calls) == 2
    assert [e.title for e in eps] == ["Ep 1", "Ep 2"]


# ── Exception hierarchy tests ────────────────────────────────────────────────

import pytest
from imdbinfo.exceptions import (
    ImdbinfoError,
    HTTPError,
    WAFError,
    GraphQLError,
    ParseError,
)


def _make_get_stub(status_code: int, text: str = "", content: bytes = b""):
    def stub(*args, **kwargs):
        return SimpleNamespace(
            status_code=status_code,
            text=text,
            content=content,
        )

    return stub


def test_http_error_raised_on_non_200(monkeypatch):
    monkeypatch.setattr(transport.niquests, "get", _make_get_stub(404, text="not found"))
    with pytest.raises(HTTPError) as exc_info:
        clear_all_caches()
        services._request_json_url("https://www.imdb.com/title/tt9999999/reference")
    err = exc_info.value
    assert err.status_code == 404
    assert "tt9999999" in err.url
    assert isinstance(err, ImdbinfoError)


def test_waf_error_raised_on_202(monkeypatch):
    monkeypatch.setattr(
        transport.niquests, "get", _make_get_stub(202, text="waf challenge")
    )
    with pytest.raises(WAFError) as exc_info:
        clear_all_caches()
        services._request_json_url("https://www.imdb.com/title/tt9999998/reference")
    err = exc_info.value
    assert err.status_code == 202
    assert "tt9999998" in err.url
    assert "waf challenge" in err.response_text
    assert isinstance(err, HTTPError)
    assert isinstance(err, ImdbinfoError)


def test_waf_error_is_subclass_of_http_error():
    assert issubclass(WAFError, HTTPError)
    assert issubclass(HTTPError, ImdbinfoError)
    assert issubclass(GraphQLError, ImdbinfoError)
    assert issubclass(ParseError, ImdbinfoError)


def test_parse_error_raised_when_no_next_data(monkeypatch):
    # Return a 200 response whose HTML has no __NEXT_DATA__ script tag
    monkeypatch.setattr(
        transport.niquests,
        "get",
        _make_get_stub(200, content=b"<html><body>nothing here</body></html>"),
    )
    with pytest.raises(ParseError) as exc_info:
        clear_all_caches()
        services._request_json_url("https://www.imdb.com/title/tt9999997/reference")
    err = exc_info.value
    assert "tt9999997" in err.url
    assert isinstance(err, ImdbinfoError)


@pytest.mark.parametrize("status_code", [202, 404])
def test_get_movie_graphql_http_error(monkeypatch, status_code):
    def stub_post(*args, **kwargs):
        return SimpleNamespace(status_code=status_code, text="request failed")

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    clear_all_caches()
    with pytest.raises(GraphQLError) as exc_info:
        services.get_movie("tt9999999")
    err = exc_info.value
    assert err.status_code == status_code
    assert err.url == services.GRAPHQL_URL
    assert err.query_term == "tt9999999"
    assert err.response_text == "request failed"


def test_get_movie_graphql_errors_payload(monkeypatch):
    errors = [{"message": "title query failed"}]
    monkeypatch.setattr(
        transport.niquests,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200, json=lambda: {"errors": errors}
        ),
        raising=False,
    )
    clear_all_caches()
    with pytest.raises(GraphQLError) as exc_info:
        services.get_movie("tt9999999")
    assert exc_info.value.errors == errors
    assert exc_info.value.query_term == "tt9999999"


def test_get_movie_missing_graphql_title(monkeypatch):
    monkeypatch.setattr(
        transport.niquests,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200, json=lambda: {"data": {"title": None}}
        ),
        raising=False,
    )
    clear_all_caches()
    with pytest.raises(ParseError) as exc_info:
        services.get_movie("tt9999997")
    assert exc_info.value.url == services.GRAPHQL_URL
    assert "tt9999997" in str(exc_info.value)


def test_graphql_request_includes_client_headers(monkeypatch):
    payload = {"query": "{ __typename }"}
    response_data = {"data": {"__typename": "Query"}}
    caller_headers = {"Content-Type": "application/json", "x-imdb-user-country": "US"}

    def stub_post(url, *, headers, json, proxies=None):
        assert url == services.GRAPHQL_URL
        assert json == payload
        assert headers == {
            "Referer": "https://www.imdb.com/",
            "x-imdb-client-name": "imdb-web-next",
            **caller_headers,
        }
        return SimpleNamespace(status_code=200, json=lambda: response_data)

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    assert services._request_graphql_url(
        caller_headers, "test", payload, services.GRAPHQL_URL
    ) == response_data
    assert caller_headers == {
        "Content-Type": "application/json",
        "x-imdb-user-country": "US",
    }


def test_graphql_error_raised_on_non_200_post(monkeypatch):
    def stub_post(*args, **kwargs):
        return SimpleNamespace(
            status_code=503, text="service unavailable", json=lambda: {}
        )

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    with pytest.raises(GraphQLError) as exc_info:
        clear_all_caches()
        services.search_title("matrix_test_error")
    err = exc_info.value
    assert err.status_code == 503
    assert err.query_term == "matrix_test_error"
    assert isinstance(err, ImdbinfoError)


def test_graphql_error_raised_on_errors_payload(monkeypatch):
    import json as _json

    payload = {"errors": [{"message": "some graphql error"}]}

    def stub_post(*args, **kwargs):
        return SimpleNamespace(
            status_code=200,
            text=_json.dumps(payload),
            json=lambda: payload,
        )

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    with pytest.raises(GraphQLError) as exc_info:
        clear_all_caches()
        services.search_title("matrix_test_gql_err")
    err = exc_info.value
    assert err.status_code is None
    assert err.errors == [{"message": "some graphql error"}]
    assert err.query_term == "matrix_test_gql_err"


def test_http_error_metadata():
    err = HTTPError(
        "bad gateway", status_code=502, url="https://example.com", response_text="oops"
    )
    assert err.status_code == 502
    assert err.url == "https://example.com"
    assert err.response_text == "oops"
    assert "502" in repr(err)
    assert "example.com" in repr(err)


def test_waf_error_metadata():
    err = WAFError(
        "waf blocked", status_code=202, url="https://imdb.com/title/tt1/reference"
    )
    assert err.status_code == 202
    assert "tt1" in err.url


def test_graphql_error_metadata():
    err = GraphQLError(
        "gql fail",
        url="https://api.graphql.imdb.com/",
        query_term="tt0133093",
        status_code=500,
        errors=[{"message": "internal"}],
        response_text="err body",
    )
    assert err.status_code == 500
    assert err.errors == [{"message": "internal"}]
    assert err.response_text == "err body"
    assert "tt0133093" in repr(err)


def test_parse_error_metadata():
    err = ParseError("no script", url="https://www.imdb.com/title/tt1/reference")
    assert "tt1" in err.url
    assert "tt1" in repr(err)


def test_get_media_gallery(monkeypatch):
    monkeypatch.setattr(
        transport.niquests,
        "post",
        mock_post_factory("sample_media_gallery.json"),
        raising=False,
    )
    clear_all_caches()
    gallery = services.get_media_gallery("tt0133093")
    assert gallery is not None
    assert gallery.total == 557
    assert len(gallery.items) == 50
    assert gallery.imdb_id == "0910970"

    first = gallery[0]
    assert first.id == "rm401243905"
    assert first.url.startswith("https://m.media-amazon.com/images/")
    assert first.type == "still_frame"
    assert "Ben Burtt" in first.caption


def test_get_media_gallery_caches(monkeypatch):
    call_count = 0

    def counting_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        json_text = load_sample_text("sample_media_gallery.json")
        return SimpleNamespace(
            status_code=200,
            content=json_text,
            json=lambda: json.loads(json_text),
        )

    monkeypatch.setattr(transport.niquests, "post", counting_post, raising=False)
    clear_all_caches()

    g1 = services.get_media_gallery("tt0133093")
    g2 = services.get_media_gallery("tt0133093")
    assert g1.total == g2.total
    assert call_count == 1


def test_request_json_url_caches(monkeypatch):
    calls = []
    def fake_handler(url):
        calls.append(url)
        class FakeResp:
            status_code = 200
            content = b'<html><script id="__NEXT_DATA__">{"title": "Matrix"}</script></html>'
        return FakeResp()

    monkeypatch.setattr(transport, "_request_handler", fake_handler)
    clear_all_caches()
    url = "https://www.imdb.com/title/tt0133093/reference"

    data1 = services._request_json_url(url)
    assert len(calls) == 1
    assert data1 == {"title": "Matrix"}

    # Second call should hit LRU cache without calling _request_handler
    data2 = services._request_json_url(url)
    assert len(calls) == 1
    assert data2 == data1

    # clear_all_caches should invalidate _request_json_url cache
    clear_all_caches()
    data3 = services._request_json_url(url)
    assert len(calls) == 2


# ── HTML fetching paths ──────────────────────────────────────────────────────


def test_get_movie_html(monkeypatch):
    seen_urls = []

    def stub_get(url, **kwargs):
        seen_urls.append(url)
        return mock_get_factory("sample_resource.json")(url)

    monkeypatch.setattr(transport.niquests, "get", stub_get)
    clear_all_caches()

    movie = services._get_movie_html("tt0133093")

    assert movie is not None
    assert movie.imdbId == "tt0133093"
    assert movie.title == "The Matrix"
    assert movie.duration == 136
    assert seen_urls == ["https://www.imdb.com//title/tt0133093/reference"]


def test_get_movie_html_normalizes_id_and_locale(monkeypatch):
    from imdbinfo.locale import set_locale

    seen_urls = []

    def stub_get(url, **kwargs):
        seen_urls.append(url)
        return mock_get_factory("sample_resource.json")(url)

    monkeypatch.setattr(transport.niquests, "get", stub_get)
    clear_all_caches()
    set_locale("it")
    try:
        services._get_movie_html("133093")
    finally:
        set_locale("en")

    assert seen_urls == ["https://www.imdb.com/it/title/tt0133093/reference"]


def test_get_awards_html(monkeypatch):
    seen_urls = []

    def stub_get(url, **kwargs):
        seen_urls.append(url)
        return mock_get_factory("sample_awards.json")(url)

    monkeypatch.setattr(transport.niquests, "get", stub_get)
    clear_all_caches()

    awards = services._get_awards_html("tt0034583")

    assert len(awards) == 27
    assert awards[0].event == "Academy Awards, USA"
    assert seen_urls == ["https://www.imdb.com//title/tt0034583/awards/"]


def test_get_name_html(monkeypatch):
    seen_urls = []

    def stub_get(url, **kwargs):
        seen_urls.append(url)
        return mock_get_factory("sample_person.json")(url)

    monkeypatch.setattr(transport.niquests, "get", stub_get)
    clear_all_caches()

    person = services._get_name_html("nm0000126")

    assert person is not None
    assert person.imdbId == "nm0000126"
    assert person.name == "Kevin Costner"
    assert seen_urls == ["https://www.imdb.com//name/nm0000126/"]


def test_get_all_episodes_html(monkeypatch):
    bulk_payload = {
        "props": {
            "pageProps": {
                "searchResults": {
                    "titleResults": {
                        "titleListItems": [
                            {
                                "titleId": "tt14136640",
                                "titleText": "Episode One",
                                "titleType": {"id": "tvEpisode"},
                                "series": {"seasonNumber": 1, "episodeNumber": 1},
                                "releaseDate": {"year": 2020, "month": 5, "day": 10},
                                "runtime": 1800,
                                "ratingSummary": {
                                    "aggregateRating": 8.4,
                                    "voteCount": 120,
                                },
                            },
                            {
                                "titleId": "tt1234567",
                                "titleText": "Episode Two",
                                "titleType": {"id": "tvEpisode"},
                                "series": {"seasonNumber": 1, "episodeNumber": 2},
                                "releaseDate": {"year": 2020, "month": 5, "day": 17},
                                "runtime": 2400,
                                "ratingSummary": {
                                    "aggregateRating": 7.9,
                                    "voteCount": 90,
                                },
                            },
                        ]
                    }
                }
            }
        }
    }
    html = (
        '<html><script id="__NEXT_DATA__">'
        + json.dumps(bulk_payload)
        + "</script></html>"
    ).encode("utf-8")
    seen_urls = []

    def stub_get(url, **kwargs):
        seen_urls.append(url)
        return SimpleNamespace(status_code=200, content=html)

    monkeypatch.setattr(transport.niquests, "get", stub_get)
    clear_all_caches()

    episodes = services._get_all_episodes_html("tt0815353")

    assert len(episodes) == 2
    assert [e.title for e in episodes] == ["Episode One", "Episode Two"]
    assert episodes[0].season_number == 1
    assert episodes[0].episode_number == 1
    assert episodes[0].rating == 8.4
    assert episodes[1].release_date == "2020-05-17"
    assert seen_urls == [
        "https://www.imdb.com//search/title/?count=250&series=tt0815353&sort=release_date,asc"
    ]
