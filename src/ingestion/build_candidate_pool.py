"""List the films worth having, sweeping TMDB year by year.

TMDB serves at most 500 pages per query, so one query can never list the whole
catalogue. Splitting by release year and asking for a minimum number of votes
returns every film people actually know, instead of only the top of a few charts.
"""

import json
import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.ingestion.tmdb_client import TMDBClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

MAX_PAGES = 500
WORKERS = 8
FIRST_YEAR = 1920

# Lower it (CATALOG_MIN_VOTES=20) for a bigger catalogue of lesser-known films.
DEFAULT_MIN_VOTES = 30
# Spanish-language cinema gets fewer votes on TMDB, so the same bar would leave most of it out.
MIN_VOTES_SPANISH = 5
RECENT_DAYS = 180
RECENT_PAGES = 25


def sweeps(today: date, min_votes: int) -> list[dict]:
    """Every query needed, as keyword arguments of ``discover_movies``."""

    by_votes = {"sort_by": "vote_count.desc", "vote_count_gte": min_votes}
    result = [
        {**by_votes, "release_date_lte": f"{FIRST_YEAR - 1}-12-31"},
        *(
            {
                **by_votes,
                "release_date_gte": f"{year}-01-01",
                "release_date_lte": f"{year}-12-31",
            }
            for year in range(FIRST_YEAR, today.year + 1)
        ),
        {
            "sort_by": "vote_count.desc",
            "vote_count_gte": MIN_VOTES_SPANISH,
            "original_language": "es",
        },
        # New and upcoming films: they have an audience before they have votes.
        {
            "sort_by": "popularity.desc",
            "release_date_gte": (today - timedelta(days=RECENT_DAYS)).isoformat(),
            "max_pages": RECENT_PAGES,
        },
    ]
    return result


def fetch_sweep(client: TMDBClient, sweep: dict) -> Iterator[dict]:
    params = dict(sweep)
    limit = params.pop("max_pages", MAX_PAGES)
    page = 1
    while True:
        response = client.discover_movies(page=page, **params)
        yield from response.get("results", [])
        if page >= min(response.get("total_pages", 1), limit):
            return
        page += 1


def build_pool(min_votes: int | None = None) -> Path:
    if min_votes is None:
        min_votes = int(os.getenv("CATALOG_MIN_VOTES") or DEFAULT_MIN_VOTES)

    client = TMDBClient()
    queries = sweeps(date.today(), min_votes)
    movies: dict[int, dict] = {}

    # A failed sweep raises: a silent gap of a whole year would be hard to notice.
    with ThreadPoolExecutor(WORKERS) as pool:
        results = pool.map(lambda q: list(fetch_sweep(client, q)), queries)
        for number, (query, found) in enumerate(zip(queries, results), start=1):
            movies.update({m["id"]: m for m in found if m.get("id") is not None})
            label = (
                query.get("original_language")
                or query.get("release_date_gte")
                or "older"
            )
            print(f"[{number}/{len(queries)}] {label}: {len(found)} films")

    now = datetime.now(timezone.utc)
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RAW_DATA_DIR / f"tmdb_candidate_pool_{now:%Y%m%dT%H%M%SZ}.json"
    payload = {
        "source": "tmdb",
        "retrieved_at": now.isoformat(),
        "min_votes": min_votes,
        "unique_movies": len(movies),
        "movies": list(movies.values()),
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Unique movies: {len(movies)}\nOutput: {output_path}")
    return output_path


if __name__ == "__main__":
    build_pool()
