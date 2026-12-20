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
"""Adapt GraphQL payloads to the ``__NEXT_DATA__`` shapes read by ``parsers.py``."""

from typing import Any, Dict, List, Optional, Union

from .parsers import OldCategoryIdToNewCategoryIdObject

_CAST_CATEGORIES = {"actor", "actress", "self", "archive_footage", "archive_sound"}


def _edges(node: Any) -> List[dict]:
    return [e["node"] for e in ((node or {}).get("edges") or []) if e.get("node")]


def _credit_sections(credits: Any) -> List[dict]:
    """Group flat GraphQL credits into the ``categories`` sections of the HTML page."""
    sections: Dict[str, dict] = {}
    for node in _edges(credits):
        name = node.get("name") or {}
        category = node.get("category") or {}
        if not name.get("id") or not category.get("id"):
            continue
        is_cast = node.get("__typename") == "Cast" or category["id"] in _CAST_CATEGORIES
        attributes = [a["text"] for a in (node.get("attributes") or []) if a.get("text")]
        jobs = [j["text"] for j in (node.get("jobs") or []) if j.get("text")]
        item = {
            "id": name["id"],
            "rowTitle": (name.get("nameText") or {}).get("text", ""),
            "isCast": is_cast,
            "characters": [c["name"] for c in (node.get("characters") or []) if c.get("name")],
            "attributes": f"({', '.join(attributes)})" if attributes else None,
            "jobs": jobs,
        }
        section = sections.setdefault(
            category["id"],
            {"id": category["id"], "name": category.get("text", ""), "section": {"items": []}},
        )
        section["section"]["items"].append(item)
    return list(sections.values())


def _directors_group(credits: Any) -> List[dict]:
    seen, people = set(), []
    for node in _edges(credits):
        name = node.get("name") or {}
        if (node.get("category") or {}).get("id") == "director" and name.get("id") not in seen:
            seen.add(name.get("id"))
            people.append({"name": name})
    if not people:
        return []
    return [
        {
            "grouping": {"groupingId": OldCategoryIdToNewCategoryIdObject["director"]},
            "credits": people,
        }
    ]


def _company_categories(company_credits: Any) -> List[dict]:
    grouped: Dict[str, dict] = {}
    for node in _edges(company_credits):
        category = node.get("category") or {}
        if not category.get("id"):
            continue
        group = grouped.setdefault(
            category["id"],
            {"category": {"id": category["id"], "text": category.get("text")}, "companyCredits": {"edges": []}},
        )
        group["companyCredits"]["edges"].append({"node": node})
    return list(grouped.values())


def _prestigious_award(summary: Any):
    if not summary:
        return None
    award = ((summary.get("awardNomination") or {}).get("award")) or {}
    return {
        "wins": summary.get("wins", 0),
        "nominations": summary.get("nominations", 0),
        "award": {"text": award.get("text", "")},
    }


def graphql_title_to_next_data(title: dict) -> dict:
    """Return ``{"props": {"pageProps": {...}}}`` built from a GraphQL ``title`` object."""
    company_categories = _company_categories(title.get("companyCredits"))
    production = [
        {"node": n}
        for n in _edges(title.get("companyCredits"))
        if (n.get("category") or {}).get("id") == "production"
    ]
    keywords = [
        {"node": {"text": ((n.get("keyword") or {}).get("text") or {}).get("text")}}
        for n in _edges(title.get("keywords"))
    ]

    main = {"akas": {"edges": []}, "filmingLocations": {"edges": []}, **title}
    episodes = dict(title.get("episodes") or {})
    for key in ("displayableYears", "displayableSeasons"):
        if episodes.get(key):
            episodes[key] = {"edges": list(reversed(episodes[key].get("edges") or []))}
    main["episodes"] = episodes or None
    main.update(
        {
            "countriesDetails": title.get("countriesOfOrigin"),
            "storylineKeywords": {"edges": keywords},
            "production": {"edges": production},
            "companyCreditCategories": company_categories,
            "categories": _credit_sections(title.get("credits")),
            "crewV2": _directors_group(title.get("credits")),
            "prestigiousAwardSummary": _prestigious_award(title.get("prestigiousAwardSummary")),
        }
    )
    above = {
        "originalTitleText": title.get("originalTitleText"),
        "titleText": title.get("titleText"),
        "primaryImage": title.get("primaryImage"),
        "releaseYear": title.get("releaseYear"),
        "runtime": title.get("runtime"),
    }
    return {"props": {"pageProps": {"mainColumnData": main, "aboveTheFoldData": above}}}


def _award_nominees_sublist(awarded_entities: Any) -> List[dict]:
    if not isinstance(awarded_entities, dict):
        return []
    sub_list: List[dict] = []
    for item in awarded_entities.get("secondaryAwardNames") or []:
        name_text = ((item.get("name") or {}).get("nameText") or {}).get("text")
        if name_text:
            note = (item.get("note") or {}).get("plainText")
            sub_list.append({"text": name_text, "subText": f" ({note})" if note else None})
    for item in awarded_entities.get("names") or []:
        name_text = (item.get("nameText") or {}).get("text")
        if name_text:
            sub_list.append({"text": name_text, "subText": None})
    return sub_list


def graphql_awards_to_next_data(edges: List[dict]) -> dict:
    """Return ``{"props": {"pageProps": {"contentData": {"categories": ...}}}}`` from GraphQL award edges."""
    events: Dict[str, dict] = {}
    for edge in edges or []:
        node = (edge or {}).get("node") or {}
        if not node:
            continue
        award_obj = node.get("award") or {}
        edition = award_obj.get("eventEdition") or {}
        event_obj = award_obj.get("event") or edition.get("event") or {}
        event_name = event_obj.get("text") or ""
        event_key = event_obj.get("id") or event_name

        year = edition.get("year")
        outcome = "Winner" if node.get("isWinner") else "Nominee"
        status = f"{year} {outcome}" if year else outcome

        cat_text = (node.get("category") or {}).get("text")
        list_content = [{"text": cat_text}] if cat_text else []

        item = {
            "rowTitle": status,
            "rowSubTitle": award_obj.get("text") or "",
            "listContent": list_content,
            "subListContent": _award_nominees_sublist(node.get("awardedEntities")),
        }
        group = events.setdefault(
            event_key,
            {"id": event_key, "name": event_name, "section": {"items": []}},
        )
        group["section"]["items"].append(item)
    return {"props": {"pageProps": {"contentData": {"categories": list(events.values())}}}}


def _normalize_credit_title(title: dict) -> dict:
    title_text = title.get("titleText") or {"text": ""}
    return {
        **title,
        "titleText": title_text,
        "originalTitleText": title.get("originalTitleText") or title_text,
        "titleType": title.get("titleType") or {"id": None},
    }


def graphql_name_to_next_data(name: dict) -> dict:
    """Return ``{"props": {"pageProps": {...}}}`` built from a GraphQL ``name`` object."""
    released_edges: List[dict] = []
    unreleased_edges: List[dict] = []

    for group_node in _edges(name.get("creditGroupings")):
        grouping = group_node.get("grouping") or {}
        rel_credits: List[dict] = []
        unrel_credits: List[dict] = []
        for credit_node in _edges(group_node.get("credits")):
            title = credit_node.get("title") or {}
            if not title.get("id"):
                continue
            norm_credit = {**credit_node, "title": _normalize_credit_title(title)}
            stage_id = ((title.get("productionStatus") or {}).get("currentProductionStage") or {}).get("id")
            if stage_id is None or stage_id == "released":
                rel_credits.append({"node": norm_credit})
            else:
                unrel_credits.append({"node": norm_credit})
        if rel_credits:
            released_edges.append({"node": {"grouping": grouping, "credits": {"edges": rel_credits}}})
        if unrel_credits:
            unreleased_edges.append({"node": {"grouping": grouping, "credits": {"edges": unrel_credits}}})

    above = {
        "id": name.get("id", ""),
        "nameText": name.get("nameText") or {"text": ""},
        "primaryImage": name.get("primaryImage"),
        "bio": name.get("bio"),
        "primaryProfessions": name.get("primaryProfessions") or [],
        "birthDate": name.get("birthDate"),
        "deathDate": name.get("deathDate"),
    }
    main = {
        "id": name.get("id", ""),
        "knownForFeatureV2": {"credits": (name.get("knownForV2") or {}).get("credits") or []},
        "height": name.get("height"),
        "birthLocation": name.get("birthLocation"),
        "deathLocation": name.get("deathLocation"),
        "deathReason": name.get("deathReason") or name.get("deathCause"),
        "professions": name.get("professions") or [],
        "released": {"edges": released_edges},
        "unreleased": {"edges": unreleased_edges},
    }
    return {"props": {"pageProps": {"aboveTheFold": above, "mainColumnData": main}}}


def _episode_common_fields(node: dict) -> dict:
    image_url = (node.get("primaryImage") or {}).get("url")
    ratings = node.get("ratingsSummary") or {}
    return {
        "id": node["id"],
        "titleText": (node.get("titleText") or {}).get("text") or "",
        "plot": ((node.get("plot") or {}).get("plotText") or {}).get("plainText") or "",
        "image": {"url": image_url} if image_url else {},
        "aggregateRating": ratings.get("aggregateRating"),
        "voteCount": ratings.get("voteCount"),
        "releaseYear": (node.get("releaseYear") or {}).get("year"),
        "releaseDate": node.get("releaseDate"),
        "type": (node.get("titleType") or {}).get("id"),
        "ratingsSummary": ratings,
    }


def graphql_season_episodes_to_next_data(
    title: dict,
    season: Union[int, str],
    edges: Optional[List[dict]] = None,
) -> dict:
    """Return ``{"props": {"pageProps": {"contentData": ...}}}`` from a GraphQL season episodes payload."""
    episodes_block = title.get("episodes") or {}
    ep_edges = edges if edges is not None else ((episodes_block.get("episodes") or {}).get("edges") or [])
    items: List[dict] = []
    for edge in ep_edges:
        node = (edge or {}).get("node") or {}
        if not node.get("id"):
            continue
        common = _episode_common_fields(node)
        ep_num = (node.get("series") or {}).get("episodeNumber") or {}
        ep_season = ep_num.get("seasonNumber")
        ep_number = ep_num.get("episodeNumber")
        items.append(
            {
                "id": common["id"],
                "titleText": common["titleText"],
                "season": ep_season if ep_season is not None else season,
                "episode": ep_number if ep_number is not None else 0,
                "plot": common["plot"],
                "image": common["image"],
                "aggregateRating": common["aggregateRating"],
                "voteCount": common["voteCount"],
                "releaseYear": common["releaseYear"],
                "releaseDate": common["releaseDate"],
                "type": common["type"],
            }
        )

    title_data = {
        "id": title.get("id", ""),
        "episodes": {
            "seasons": episodes_block.get("seasons") or [],
            "totalEpisodes": episodes_block.get("totalEpisodes") or {"total": None},
            "topRated": episodes_block.get("topRated") or {"edges": []},
            "topTenEpisodes": episodes_block.get("topTenEpisodes") or {"edges": []},
        },
    }
    return {
        "props": {
            "pageProps": {
                "contentData": {
                    "data": {"title": title_data},
                    "section": {
                        "currentSeason": season,
                        "episodes": {"items": items},
                    },
                }
            }
        }
    }


def graphql_all_episodes_to_next_data(edges: List[dict]) -> dict:
    """Return ``{"props": {"pageProps": {"searchResults": ...}}}`` from GraphQL episode edges."""
    items: List[dict] = []
    for edge in edges or []:
        node = (edge or {}).get("node") or {}
        if not node.get("id"):
            continue
        common = _episode_common_fields(node)
        ep_num = (node.get("series") or {}).get("episodeNumber") or {}
        genres = [
            g["genre"]["text"]
            for g in ((node.get("titleGenres") or {}).get("genres") or [])
            if (g.get("genre") or {}).get("text")
        ]
        items.append(
            {
                "titleId": common["id"],
                "titleText": common["titleText"],
                "series": {
                    "seasonNumber": ep_num.get("seasonNumber"),
                    "episodeNumber": ep_num.get("episodeNumber"),
                },
                "genres": genres,
                "plot": common["plot"],
                "primaryImage": common["image"],
                "ratingSummary": common["ratingsSummary"],
                "releaseYear": common["releaseYear"],
                "releaseDate": common["releaseDate"],
                "titleType": {"id": common["type"]} if common["type"] else {},
                "runtime": (node.get("runtime") or {}).get("seconds"),
            }
        )
    return {"props": {"pageProps": {"searchResults": {"titleResults": {"titleListItems": items}}}}}
