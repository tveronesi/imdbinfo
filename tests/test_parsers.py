import json
import os
from copy import deepcopy
from imdbinfo import parsers
from imdbinfo.models import ParentalGuideList, MediaItem, MediaGallery, Quote, QuoteLine, QuoteCharacter, InterestScore

SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "sample_json_source")


def load_sample(filename):
    with open(os.path.join(SAMPLE_DIR, filename), encoding="utf-8") as f:
        return json.load(f)


def test_parse_json_movie():
    raw_json = load_sample("sample_resource.json")
    movie = parsers.parse_json_movie(raw_json)
    assert movie is not None

    # Basic fields
    assert movie.imdbId == "tt0133093"
    assert movie.title == "The Matrix"
    assert movie.year == 1999
    assert movie.duration == 136
    assert movie.rating == 8.7
    assert movie.plot.startswith("When a beautiful stranger leads computer hacker Neo")
    assert "Action" in movie.genres
    assert "Sci-Fi" in movie.genres
    assert "US" in movie.country_codes
    assert "AU" in movie.country_codes
    assert movie.cover_url.startswith("https://m.media-amazon.com/images/")
    assert movie.url == "https://www.imdb.com/title/tt0133093/"
    assert movie.release_date == "1999-05-07"

    # Directors
    assert len(movie.directors) == 2
    assert movie.directors[0].name == "Lana Wachowski"
    assert movie.directors[1].name == "Lilly Wachowski"

    # Stars
    assert len(movie.stars) > 1
    star_names = [star.name for star in movie.stars]
    assert "Keanu Reeves" in star_names
    assert "Laurence Fishburne" in star_names
    # assert "Carrie-Anne Moss" in star_names
    # assert "Hugo Weaving" in star_names

    # Certificates
    assert "US" in movie.certificates
    assert movie.certificates["US"][1] == "TV-14  :: R certificate #36569"

    # Trailers
    assert len(movie.trailers) >= 2
    assert movie.trailers[0].startswith("https://www.imdb.com/video/")

    # Interests
    assert "Cyberpunk" in movie.interests

    # Categories
    assert "director" in movie.categories
    assert "writer" in movie.categories
    assert "cast" in movie.categories
    assert "producer" in movie.categories

    # cast
    assert "cast" in movie.categories
    assert isinstance(movie.categories["cast"], list)
    assert len(movie.categories["cast"]) >= 4
    cast = movie.categories["cast"]
    assert len(cast) >= 3

    # First cast member
    assert cast[0].name == "Keanu Reeves"
    assert "Neo" in cast[0].characters
    assert cast[0].picture_url.startswith("https://m.media-amazon.com/images/")

    # Second cast member
    assert cast[1].name == "Laurence Fishburne"
    assert "Morpheus" in cast[1].characters
    assert cast[1].picture_url.startswith("https://m.media-amazon.com/images/")

    # Third cast member
    assert cast[2].name == "Carrie-Anne Moss"
    assert "Trinity" in cast[2].characters
    assert cast[2].picture_url.startswith("https://m.media-amazon.com/images/")

    # Production
    assert "Warner Bros." in movie.production

    # Summaries and synopses
    assert any("Thomas A. Anderson" in s for s in movie.summaries)


def test_parse_json_movie_truncates_fractional_runtime_minutes():
    raw_json = load_sample("sample_resource.json")
    raw_json = deepcopy(raw_json)
    raw_json["props"]["pageProps"]["aboveTheFoldData"]["runtime"]["seconds"] = 1045

    movie = parsers.parse_json_movie(raw_json)

    assert movie.duration == 17
    assert any("Neo" in s for s in movie.synopses)


def test_parse_json_search():
    raw_json = load_sample("sample_search.json")
    result = parsers.parse_json_search(raw_json)
    assert result is not None
    assert hasattr(result, "titles")
    assert hasattr(result, "names")

    # test title  0
    assert len(result.titles) > 0
    first_title = result.titles[0]
    assert first_title.cover_url.startswith("https://m.media-amazon.com/images/")
    assert first_title.id == "0133093"
    assert first_title.imdbId == "tt0133093"
    assert first_title.imdb_id == "0133093"
    assert first_title.kind == "movie"
    assert first_title.title == "The Matrix"
    assert first_title.url == "https://www.imdb.com/title/tt0133093/"
    assert first_title.year == 1999

    # test name 0
    assert len(result.names) > 0
    first_name = result.names[0]
    assert first_name.id == "0091443"
    assert first_name.imdbId == "nm0091443"
    assert first_name.imdb_id == "0091443"
    assert first_name.job == "Actor,Stunts,Writer"
    # assert first_name.name == "The Matrix"
    assert first_name.url == "https://www.imdb.com/name/nm0091443"


def test_parse_json_person_detail():
    raw_json = load_sample("sample_person.json")
    person = parsers.parse_json_person_detail(raw_json)
    assert person is not None
    assert person.name == "Kevin Costner"
    assert "Guardia del corpo" in person.knownfor


def test_parse_json_series():
    raw_json = load_sample("sample_series.json")
    series = parsers.parse_json_movie(raw_json)
    assert series is not None

    # basic checks for a series
    assert series.is_series()
    assert series.imdbId == "tt1520211"
    assert series.url == "https://www.imdb.com/title/tt1520211/"

    # info_series must be present and contain lists
    assert hasattr(series, "info_series")
    assert series.info_series is not None
    assert isinstance(series.info_series.display_seasons, list)
    assert len(series.info_series.display_seasons) == 11
    assert isinstance(series.info_series.display_years, list)
    assert len(series.info_series.display_years) == 13
    assert isinstance(series.info_series.creators, list)
    assert series.info_series.creators[0].id == "0001104"

    # at least seasons or years should be present
    assert (
        len(series.info_series.display_seasons) >= 1
        or len(series.info_series.display_years) >= 1
    )

    # categories should include cast
    # '0005342' id first cast member
    assert "cast" in series.categories


def test_series_without_creator_group_preserves_stars():
    raw_json = load_sample("sample_series.json")
    main_data = raw_json["props"]["pageProps"]["mainColumnData"]
    groups = main_data["principalCreditsV2"]
    main_data["principalCreditsV2"] = [groups[1]]

    series = parsers.parse_json_movie(raw_json)

    assert series.info_series.get_creators() == []
    assert [person.name for person in series.stars] == [
        "Andrew Lincoln",
        "Norman Reedus",
        "Melissa McBride",
    ]


def test_series_creator_group_after_stars():
    raw_json = load_sample("sample_series.json")
    groups = raw_json["props"]["pageProps"]["mainColumnData"]["principalCreditsV2"]
    groups[0]["grouping"]["text"] = "Ideazione"
    groups[0]["credits"].append(groups[1]["credits"][0])
    groups.reverse()

    series = parsers.parse_json_movie(raw_json)

    assert [person.name for person in series.info_series.get_creators()] == [
        "Frank Darabont",
        "Andrew Lincoln",
    ]
    assert [person.name for person in series.stars] == [
        "Andrew Lincoln",
        "Norman Reedus",
        "Melissa McBride",
    ]


def test_series_with_missing_creator_credits():
    raw_json = load_sample("sample_series.json")
    groups = raw_json["props"]["pageProps"]["mainColumnData"]["principalCreditsV2"]
    groups[0]["credits"] = None

    series = parsers.parse_json_movie(raw_json)

    assert series.info_series.get_creators() == []
    assert len(series.stars) == 3


def test_parse_awards_with_valid_data():
    awards = parsers._parse_awards_from_data(
        wins=5,
        nominations=10,
        prestigious={"award": {"text": "Oscar"}, "wins": 3, "nominations": 7},
    )
    assert awards.wins == 5
    assert awards.nominations == 10
    assert awards.prestigious_award["name"] == "Oscar"
    assert awards.prestigious_award["wins"] == 3
    assert awards.prestigious_award["nominations"] == 7


def test_parse_awards_with_missing_prestigious_award():
    awards = parsers._parse_awards_from_data(wins=2, nominations=4, prestigious=None)
    assert awards.wins == 2
    assert awards.nominations == 4
    assert awards.prestigious_award is None


def test_parse_awards_with_empty_node():
    awards = parsers._parse_awards_from_data(wins=None, nominations=None, prestigious=None)
    assert awards.wins == 0
    assert awards.nominations == 0
    assert awards.prestigious_award is None


def test_parse_awards_with_none_node():
    awards = parsers._parse_awards_from_data(wins=None, nominations=None, prestigious=None)
    assert awards.wins == 0
    assert awards.nominations == 0
    assert awards.prestigious_award is None


def test_parse_awards_with_partial_prestigious_award():
    awards = parsers._parse_awards_from_data(
        wins=1,
        nominations=2,
        prestigious={"award": {}, "wins": 0, "nominations": 1},
    )
    assert awards.wins == 1
    assert awards.nominations == 2
    assert awards.prestigious_award["name"] == ""
    assert awards.prestigious_award["wins"] == 0
    assert awards.prestigious_award["nominations"] == 1


def test_parse_awards_with_partial_prestigious_award_none():
    awards = parsers._parse_awards_from_data(wins=1, nominations=2, prestigious=None)
    assert awards.wins == 1
    assert awards.nominations == 2
    assert awards.prestigious_award is None


def test_parse_principal_credits_v2_stars_with_none_credits():
    """Test that _parse_principal_credits_v2_stars handles None credits gracefully.

    This reproduces a bug where movies with incomplete cast data (credits=None)
    would cause a TypeError: 'NoneType' object is not iterable.
    See: https://www.imdb.com/title/tt28629017/
    """
    # Case 1: credits is explicitly None
    data_with_none_credits = [
        {
            "grouping": {
                "text": "Stars",
                "groupingId": "amzn1.imdb.concept.name_credit_group.7510356e-fde9-438e-b3ad-0099ba6bc8ce",
            },
            "credits": None,
        }
    ]
    result = parsers._parse_principal_credits_v2_stars(data_with_none_credits)
    assert result == []

    # Case 2: credits key is missing entirely
    data_without_credits = [
        {
            "grouping": {
                "text": "Stars",
                "groupingId": "amzn1.imdb.concept.name_credit_group.7510356e-fde9-438e-b3ad-0099ba6bc8ce",
            }
        }
    ]
    result = parsers._parse_principal_credits_v2_stars(data_without_credits)
    assert result == []

    # Case 3: entire input is None
    result = parsers._parse_principal_credits_v2_stars(None)
    assert result == []

    # Case 4: empty list
    result = parsers._parse_principal_credits_v2_stars([])
    assert result == []


def test_parse_json_parental_guide_with_data():
    raw_json = {
        "parentsGuide": {
            "categories": [
                {
                    "category": {"id": "violence", "text": "Violence"},
                    "guideItems": {
                        "edges": [
                            {
                                "node": {
                                    "isSpoiler": False,
                                    "text": {"plaidHtml": "Fighting scenes"},
                                }
                            },
                            {
                                "node": {
                                    "isSpoiler": True,
                                    "text": {"plaidHtml": "Major spoiler"},
                                }
                            },
                        ]
                    },
                    "severityBreakdown": [
                        {"votedFor": 1, "voteType": "Mild"},
                        {"votedFor": 5, "voteType": "Severe"},
                    ],
                }
            ]
        }
    }
    pg = parsers.parse_json_parental_guide(raw_json)
    assert pg is not None
    assert isinstance(pg, ParentalGuideList)
    assert len(pg.categories) == 1
    # list_categories should map category id -> top severity type ('Severe' has highest votes)
    assert pg.summary == {"violence": "Severe"}
    # category helper checks
    cat = pg.categories[0]
    assert cat.id == "violence"
    assert cat.has_category_texts() is True
    assert cat.category_texts_list(spoiler=False) == ["Fighting scenes"]
    assert cat.category_texts_list(spoiler=True) == ["Major spoiler"]


def test_parse_json_parental_guide_with_empty_or_missing_returns_none():
    # missing parentsGuide
    assert parsers.parse_json_parental_guide({}) is None
    # parentsGuide explicitly None
    assert parsers.parse_json_parental_guide({"parentsGuide": None}) is None


def test_parse_json_quotes():
    from imdbinfo.models import Quote, QuoteLine, QuoteCharacter, InterestScore

    raw_json = load_sample("sample_quotes_lines.json")
    quotes = parsers.parse_json_quotes(raw_json)

    assert isinstance(quotes, list)
    assert len(quotes) == 3

    # --- first quote: "There is no spoon" exchange ---
    q0 = quotes[0]
    assert isinstance(q0, Quote)
    assert q0.id == "qt0324252"
    assert len(q0.lines) == 3
    assert isinstance(q0.lines[0], QuoteLine)

    # first line speakers
    assert q0.lines[0].characters[0].character == "Spoon boy"
    assert q0.lines[0].characters[0].id == "0936894"
    assert q0.lines[0].text.startswith("Do not try and bend")

    # second line (Neo)
    assert q0.lines[1].characters[0].character == "Neo"
    assert q0.lines[1].characters[0].id == "0000206"

    # interest score
    assert isinstance(q0.interest_score, InterestScore)
    assert q0.interest_score.users_interested == 364
    assert q0.interest_score.users_voted == 367

    # helpers
    assert set(q0.speakers) == {"Spoon boy", "Neo"}
    assert len(q0) == 3
    assert q0[0].text.startswith("Do not try")

    # --- second quote: single-line Morpheus ---
    q1 = quotes[1]
    assert q1.id == "qt0324307"
    assert len(q1.lines) == 1
    assert q1.lines[0].characters[0].character == "Morpheus"
    assert q1.interest_score.users_voted == 570

    # --- third quote: stage direction + no character line ---
    q2 = quotes[2]
    assert q2.id == "qt0324278"
    assert q2.lines[0].stage_direction == "last lines"
    assert q2.lines[0].text is None
    assert q2.lines[0].speaker_names == []

    # str/repr smoke tests
    assert "Neo" in str(q0)
    assert "qt0324252" in repr(q0)


def test_parse_json_quotes_empty():
    assert parsers.parse_json_quotes({}) == []
    assert parsers.parse_json_quotes({"quotes": {"edges": []}}) == []
    assert parsers.parse_json_quotes({"quotes": None}) == []
    # parentsGuide empty dict
    assert parsers.parse_json_parental_guide({"parentsGuide": {}}) is None


def test_parse_json_media_gallery():
    raw_json = load_sample("sample_media_gallery.json")
    title_data = raw_json.get("data", {}).get("title", {})
    gallery = parsers.parse_json_media_gallery(title_data)
    assert gallery is not None
    assert isinstance(gallery, MediaGallery)
    assert gallery.total == 557
    assert len(gallery.items) == 50

    first = gallery[0]
    assert isinstance(first, MediaItem)
    assert first.id == "rm401243905"
    assert first.url.startswith("https://m.media-amazon.com/images/")
    assert first.type == "still_frame"
    assert "Ben Burtt" in first.caption
    assert first.width == 1920
    assert first.height == 1080
    assert len(first.names) > 0
    assert first.names[0]["name"] == "Ben Burtt"
    assert len(first.titles) > 0
    assert first.titles[0]["title"] == "WALL·E"


def test_parse_json_media_gallery_with_missing_images():
    result = parsers.parse_json_media_gallery({})
    assert result is None

    result = parsers.parse_json_media_gallery({"images": None})
    assert result is None

    result = parsers.parse_json_media_gallery({"images": {}})
    assert result is None

    result = parsers.parse_json_media_gallery({"images": {"edges": []}})
    assert result is None


def test_parse_json_media_gallery_image_types():
    raw_json = load_sample("sample_media_gallery.json")
    title_data = raw_json.get("data", {}).get("title", {})
    gallery = parsers.parse_json_media_gallery(title_data)
    types = {item.type for item in gallery.items if item.type}
    assert "still_frame" in types
    assert "publicity" in types
    assert "event" in types


def test_parse_json_media_gallery_nullable_fields():
    raw_json = load_sample("sample_media_gallery.json")
    title_data = raw_json.get("data", {}).get("title", {})
    gallery = parsers.parse_json_media_gallery(title_data)

    copyright_items = [item for item in gallery.items if item.copyright]
    assert len(copyright_items) > 0

    some_have_names = any(len(item.names) > 0 for item in gallery.items)
    assert some_have_names

    items_no_names = [item for item in gallery.items if len(item.names) == 0]
    assert len(items_no_names) > 0
    assert items_no_names[0].names == []

    some_have_titles = any(len(item.titles) > 0 for item in gallery.items)
    assert some_have_titles
