import random

import niquests
import json
from lxml import html
import re

from imdbinfo.services import _request_json_url

IMDB_URL = "https://www.imdb.com/title/tt0034583/awards/"


def url_to_filename(url):
    # Remove the full 'https://www.imdb.com/' prefix
    url = re.sub(r"^https?://www\.imdb\.com/", "", url)
    # Remove query params and fragments
    url = re.sub(r"[\?#].*$", "", url)
    # Replace / with _
    url = url.replace("/", "_")
    return url + ".json"


def fetch_and_save_json(url):
    raw_json = _request_json_url(url)
    filename = url_to_filename(url)
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(raw_json, f, ensure_ascii=False, indent=2)
    print(f"Saved JSON to {filename}")


if __name__ == "__main__":
    fetch_and_save_json(IMDB_URL)
