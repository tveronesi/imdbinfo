from types import SimpleNamespace
import pytest
from imdbinfo import parsers, get_awards, Award, clear_all_caches, services, transport
from imdbinfo.exceptions import ParseError
from imdbinfo.locale import set_locale
from tests.test_parsers import load_sample


def test_parse_awards_with_full_node_returns_awardinfo():
    aw = parsers._parse_awards_from_data(
        wins=5,
        nominations=10,
        prestigious={"award": {"text": "Oscar"}, "wins": 3, "nominations": 7},
    )
    assert aw.wins == 5
    assert aw.nominations == 10
    assert isinstance(aw.prestigious_award, dict)
    assert aw.prestigious_award.get("wins") == 3
    assert aw.prestigious_award.get("nominations") == 7
    assert aw.prestigious_award.get("name") == "Oscar"


def test_parse_awards_with_none_returns_zeroed_awardinfo():
    aw = parsers._parse_awards_from_data(wins=None, nominations=None, prestigious=None)
    assert aw.wins == 0
    assert aw.nominations == 0
    assert aw.prestigious_award is None


def test_parse_awards_with_partial_node_no_prestigious():
    aw = parsers._parse_awards_from_data(wins=2, nominations=4, prestigious=None)
    assert aw.wins == 2
    assert aw.nominations == 4
    assert aw.prestigious_award is None


def test_parse_awards_with_partial_prestigious_info_handles_missing_fields():
    aw = parsers._parse_awards_from_data(
        wins=1,
        nominations=2,
        prestigious={"award": {}, "wins": 0},
    )
    assert aw.wins == 1
    assert aw.nominations == 2
    assert isinstance(aw.prestigious_award, dict)
    # missing nominations in prestigious award should default to 0 via parser logic
    assert aw.prestigious_award.get("wins") == 0
    assert aw.prestigious_award.get("nominations") == 0
    assert aw.prestigious_award.get("name") == ""

def test_parse_json_awards_tt0034583():
    raw_json = load_sample("sample_awards.json")
    awards = parsers.parse_json_awards(raw_json)

    assert isinstance(awards, list)
    assert len(awards) == 27
    assert all(isinstance(a, Award) for a in awards)

    first_award = awards[0]
    assert first_award.event == "Academy Awards, USA"
    assert first_award.status == "1944 Winner"
    assert first_award.award == "Oscar"
    assert first_award.category == "Best Picture"
    assert first_award.nominees == ""
    assert str(first_award) == "Academy Awards, USA - 1944 Winner - Oscar - Best Picture"

    # award with nominees
    second_award = awards[1]
    assert second_award.status == "1944 Nominee"
    assert second_award.award == "Oscar"
    assert second_award.category == "Best Actor in a Leading Role"
    assert second_award.nominees == "Humphrey Bogart"
    assert "Humphrey Bogart" in str(second_award)


def test_parse_json_awards_empty():
    assert parsers.parse_json_awards({}) == []
    assert parsers.parse_json_awards(None) == []


def test_get_awards_service(monkeypatch):
    page_1 = {
        "data": {
            "title": {
                "id": "tt5716464",
                "awardNominations": {
                    "total": 2,
                    "pageInfo": {"hasNextPage": True, "endCursor": "cursor_1"},
                    "edges": [
                        {
                            "node": {
                                "id": "an1",
                                "isWinner": True,
                                "award": {
                                    "id": "aw1",
                                    "text": "Oscar",
                                    "event": {"id": "ev0000003", "text": "Academy Awards, USA"},
                                    "eventEdition": {"id": "ee1", "year": 1944, "event": {"id": "ev0000003", "text": "Academy Awards, USA"}},
                                },
                                "category": {"text": "Best Picture"},
                                "awardedEntities": {"__typename": "AwardedTitles", "secondaryAwardNames": None},
                            }
                        }
                    ],
                },
            }
        }
    }
    page_2 = {
        "data": {
            "title": {
                "id": "tt5716464",
                "awardNominations": {
                    "total": 2,
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "edges": [
                        {
                            "node": {
                                "id": "an2",
                                "isWinner": False,
                                "award": {
                                    "id": "aw1",
                                    "text": "Oscar",
                                    "event": {"id": "ev0000003", "text": "Academy Awards, USA"},
                                    "eventEdition": {"id": "ee1", "year": 1944, "event": {"id": "ev0000003", "text": "Academy Awards, USA"}},
                                },
                                "category": {"text": "Best Actor in a Leading Role"},
                                "awardedEntities": {
                                    "__typename": "AwardedTitles",
                                    "secondaryAwardNames": [
                                        {"name": {"id": "nm0000007", "nameText": {"text": "Humphrey Bogart"}}, "note": None}
                                    ],
                                },
                            }
                        }
                    ],
                },
            }
        }
    }
    calls = []

    def stub_post(url, *, headers, json, proxies=None):
        calls.append((url, headers, json))
        assert url == services.GRAPHQL_URL
        assert json["query"] == services.AWARDS_QUERY
        assert headers["x-imdb-user-country"] == "IT"
        if len(calls) == 1:
            assert json["variables"] == {"id": "tt5716464"}
            return SimpleNamespace(status_code=200, json=lambda: page_1)
        assert json["variables"] == {"id": "tt5716464", "after": "cursor_1"}
        return SimpleNamespace(status_code=200, json=lambda: page_2)

    monkeypatch.setattr(transport.niquests, "post", stub_post, raising=False)
    clear_all_caches()
    set_locale("it")
    try:
        awards = get_awards("5716464")
    finally:
        set_locale("en")

    assert len(calls) == 2
    assert isinstance(awards, list)
    assert len(awards) == 2
    assert all(isinstance(a, Award) for a in awards)
    assert awards[0].event == "Academy Awards, USA"
    assert awards[0].status == "1944 Winner"
    assert awards[0].award == "Oscar"
    assert awards[0].category == "Best Picture"
    assert awards[0].nominees == ""
    assert awards[1].status == "1944 Nominee"
    assert awards[1].nominees == "Humphrey Bogart"


def test_get_awards_missing_graphql_title(monkeypatch):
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
        get_awards("tt9999997")
    assert exc_info.value.url == services.GRAPHQL_URL
    assert "tt9999997" in str(exc_info.value)
