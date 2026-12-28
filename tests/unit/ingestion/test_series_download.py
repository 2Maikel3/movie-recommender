"""Discovery and download of TV series, without network access."""

import json
from datetime import date

from src.ingestion.series import (
    download_details,
    list_series,
    normalize_series_details,
    select,
    sweeps,
)


def test_sweeps_cover_every_year():
    years = {q["first_air_date_gte"][:4] for q in sweeps(date(2026, 6, 1), 10) if q.get("vote_count_gte") == 10 and "first_air_date_gte" in q}

    assert years == {str(y) for y in range(1950, 2027)}


def test_selection_drops_duplicates_news_and_missing_posters():
    found = [
        {"id": 1, "poster_path": "/a", "vote_count": 5, "vote_average": 7},
        {"id": 1, "poster_path": "/a", "vote_count": 5, "vote_average": 7},
        {"id": 2, "poster_path": "/b", "vote_count": 90, "vote_average": 7},
        {"id": 3, "poster_path": None, "vote_count": 90, "vote_average": 7},
        {"id": 4, "poster_path": "/d", "vote_count": 90, "vote_average": 7, "genre_ids": [10767]},
    ]

    assert [s["id"] for s in select(found)] == [2, 1]
    assert [s["id"] for s in select(found, limit=1)] == [2]


def test_listing_reads_every_page():
    class Client:
        def discover_series(self, page, **params):
            return {"results": [{"id": page, "poster_path": "/x", "vote_average": 7}], "total_pages": 3}

    assert {s["id"] for s in list_series(Client(), 10)} == {1, 2, 3}


def test_details_keep_the_main_cast_and_spanish_offers():
    details = normalize_series_details(
        {
            "id": 7,
            "name": "X",
            "aggregate_credits": {
                "cast": [
                    {"id": 1, "name": "Guest", "total_episode_count": 1, "order": 0},
                    {"id": 2, "name": "Lead", "total_episode_count": 60, "order": 5},
                ]
            },
            "keywords": {"results": [{"id": 9, "name": "space"}]},
            "translations": {"translations": [{"iso_639_1": "fr"}, {"iso_639_1": "es", "data": {"name": "Y"}}]},
            "watch/providers": {"results": {"ES": {}, "US": {}}},
        }
    )

    assert [p["name"] for p in details["cast"]] == ["Lead", "Guest"]
    assert details["keywords"] == [{"id": 9, "name": "space"}]
    assert [t["iso_639_1"] for t in details["translations"]] == ["es"]
    assert list(details["watch/providers"]["results"]) == ["ES"]


def test_download_resumes_and_survives_failures(tmp_path):
    path = tmp_path / "series.jsonl"
    path.write_text('{"id": 1}\n')

    class Client:
        def get_series_details(self, series_id):
            if series_id == 3:
                raise RuntimeError("boom")
            return {"id": series_id}

    assert download_details(Client(), [{"id": i} for i in (1, 2, 3)], path) == 1
    assert [json.loads(x)["id"] for x in path.read_text().splitlines()] == [1, 2]
