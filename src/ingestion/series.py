"""Download TV series from TMDB: the list, then the details of each one.

    python -m src.ingestion.series

Kept apart from films because TMDB numbers them separately: series 1399 and film 1399
are different titles. Safe to re-run: series already downloaded are not asked for again.
"""

import argparse
import json
import os
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from src.ingestion.build_candidate_pool import MAX_PAGES, RECENT_DAYS, WORKERS
from src.ingestion.normalize_movie_details import (
    MAX_CAST,
    SUPPORTED_LANGUAGES,
    WATCH_COUNTRIES,
)
from src.ingestion.tmdb_client import TMDBClient
from src.ranking.relevance import is_relevant

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DETAILS_FILE = PROJECT_ROOT / "data" / "raw" / "tmdb_series_details.jsonl"

FIRST_YEAR = 1950
# Far fewer people vote for series than for films on TMDB (films use 30).
DEFAULT_MIN_VOTES = 10
MIN_VOTES_SPANISH = 5
RECENT_PAGES = 10
# A safety limit so the web app keeps fitting on Vercel, not a way of choosing.
MAX_SERIES = 25_000
PROGRESS_INTERVAL = 200
# News and talk shows have no story to look for.
EXCLUDED_GENRES = {10763, 10767}

KEPT_FIELDS = (
    "id",
    "adult",
    "name",
    "original_name",
    "original_language",
    "overview",
    "tagline",
    "first_air_date",
    "last_air_date",
    "in_production",
    "status",
    "type",
    "number_of_seasons",
    "number_of_episodes",
    "episode_run_time",
    "genres",
    "origin_country",
    "networks",
    "poster_path",
    "backdrop_path",
    "popularity",
    "vote_average",
    "vote_count",
)


def sweeps(today: date, min_votes: int) -> list[dict]:
    """Every query needed, as keyword arguments of ``discover_series``."""

    by_votes = {"sort_by": "vote_count.desc", "vote_count_gte": min_votes}
    return [
        {**by_votes, "first_air_date_lte": f"{FIRST_YEAR - 1}-12-31"},
        *(
            {
                **by_votes,
                "first_air_date_gte": f"{year}-01-01",
                "first_air_date_lte": f"{year}-12-31",
            }
            for year in range(FIRST_YEAR, today.year + 1)
        ),
        {
            "sort_by": "vote_count.desc",
            "vote_count_gte": MIN_VOTES_SPANISH,
            "original_language": "es",
        },
        {
            "sort_by": "popularity.desc",
            "first_air_date_gte": (today - timedelta(days=RECENT_DAYS)).isoformat(),
            "max_pages": RECENT_PAGES,
        },
    ]


def fetch_sweep(client: TMDBClient, sweep: dict) -> Iterator[dict]:
    params = dict(sweep)
    limit = params.pop("max_pages", MAX_PAGES)
    page = 1
    while True:
        response = client.discover_series(page=page, **params)
        yield from response.get("results", [])
        if page >= min(response.get("total_pages", 1), limit):
            return
        page += 1


def select(found: list[dict], limit: int = MAX_SERIES) -> list[dict]:
    """Unique series worth showing, most voted first."""

    unique = {
        item["id"]: item
        for item in found
        if item.get("poster_path")
        and is_relevant(item)
        and not EXCLUDED_GENRES & set(item.get("genre_ids") or [])
    }
    ranked = sorted(
        unique.values(),
        key=lambda s: (s.get("vote_count") or 0, s.get("popularity") or 0),
        reverse=True,
    )
    return ranked[:limit]


def list_series(client: TMDBClient, min_votes: int) -> list[dict]:
    queries = sweeps(date.today(), min_votes)
    found: list[dict] = []
    # A failed sweep raises: a silent gap of a whole year would be hard to notice.
    with ThreadPoolExecutor(WORKERS) as pool:
        for items in pool.map(lambda q: list(fetch_sweep(client, q)), queries):
            found.extend(items)
    return select(found)


def normalize_series_details(series: dict) -> dict:
    """Keep only the TMDB fields the pipeline uses."""

    credits = series.get("aggregate_credits") or {}
    # The billing order of a long series is unreliable; the time on screen is not.
    cast = sorted(
        credits.get("cast") or [],
        key=lambda p: (-(p.get("total_episode_count") or 0), p.get("order", 9999)),
    )
    offers = (series.get("watch/providers") or {}).get("results") or {}
    return {
        **{key: series.get(key) for key in KEPT_FIELDS},
        "networks": [n.get("name") for n in series.get("networks") or []],
        "created_by": [
            {"id": p.get("id"), "name": p.get("name")}
            for p in series.get("created_by") or []
        ],
        "cast": [
            {"id": p.get("id"), "name": p.get("name")} for p in cast[:MAX_CAST]
        ],
        "keywords": [
            {"id": k.get("id"), "name": k.get("name")}
            for k in (series.get("keywords") or {}).get("results") or []
        ],
        "translations": [
            {
                "iso_639_1": item.get("iso_639_1"),
                "iso_3166_1": item.get("iso_3166_1"),
                "data": {
                    key: (item.get("data") or {}).get(key)
                    for key in ("name", "overview", "tagline")
                },
            }
            for item in (series.get("translations") or {}).get("translations") or []
            if item.get("iso_639_1") in SUPPORTED_LANGUAGES
        ],
        "watch/providers": {
            "results": {k: v for k, v in offers.items() if k in WATCH_COUNTRIES}
        },
    }


def downloaded_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as file:
        return {json.loads(line)["id"] for line in file if line.strip()}


def download_details(
    client: TMDBClient, wanted: list[dict], path: Path = DETAILS_FILE
) -> int:
    """Append the missing series to ``path``. Returns how many failed."""

    done = downloaded_ids(path)
    remaining = [item["id"] for item in wanted if item["id"] not in done]
    print(f"Series: {len(wanted)} wanted, {len(remaining)} to download")

    def fetch(series_id: int) -> dict | None:
        try:
            return normalize_series_details(client.get_series_details(series_id))
        except Exception as error:  # one bad record must not stop the rest
            print(f"    {series_id}: {error}")
            return None

    failed = 0
    started = time.monotonic()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Downloads run in parallel; only this thread writes to disk.
    with ThreadPoolExecutor(WORKERS) as pool, path.open("a", encoding="utf-8") as file:
        for index, details in enumerate(pool.map(fetch, remaining), start=1):
            if details is None:
                failed += 1
            else:
                file.write(json.dumps(details, ensure_ascii=False) + "\n")
                file.flush()
            if index % PROGRESS_INTERVAL == 0 or index == len(remaining):
                pace = (time.monotonic() - started) / index
                left = pace * (len(remaining) - index) / 60
                print(f"[{index}/{len(remaining)}] about {left:.0f} min left")
    return failed


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Download TV series from TMDB.")
    parser.add_argument("--output", type=Path, default=DETAILS_FILE)
    output = parser.parse_args(argv).output

    min_votes = int(os.getenv("SERIES_MIN_VOTES") or DEFAULT_MIN_VOTES)
    client = TMDBClient()
    wanted = list_series(client, min_votes)
    failed = download_details(client, wanted, output)
    print(f"Series details in {output} ({failed} failed)")


if __name__ == "__main__":
    main()
