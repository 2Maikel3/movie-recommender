import json
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb_client import TMDBClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def deduplicate_movies(
    movies: list[dict],
) -> tuple[list[dict], int]:
    """
    Remove duplicate movies using TMDB ID.

    Returns
    -------
    unique_movies:
        Deduplicated movie list.
    duplicates_removed:
        Number of duplicate records removed.
    """

    unique_movies = []
    seen_ids = set()
    duplicates_removed = 0

    for movie in movies:
        movie_id = movie.get("id")

        if movie_id is None:
            continue

        if movie_id in seen_ids:
            duplicates_removed += 1
            continue

        seen_ids.add(movie_id)
        unique_movies.append(movie)

    return unique_movies, duplicates_removed


def ingest_movies(
    pages: int = 5,
    sort_by: str = "popularity.desc",
) -> Path:
    """
    Download movie discovery data from TMDB.

    Results are deduplicated by TMDB ID before being saved.
    """

    if pages < 1:
        raise ValueError(
            "pages must be greater than 0."
        )

    RAW_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    client = TMDBClient()

    movies = []

    for page in range(1, pages + 1):
        print(
            f"Downloading page {page}/{pages}..."
        )

        response = client.discover_movies(
            page=page,
            sort_by=sort_by,
        )

        page_movies = response.get(
            "results",
            [],
        )

        print(
            f"  Movies received: "
            f"{len(page_movies)}"
        )

        movies.extend(page_movies)

    total_received = len(movies)

    movies, duplicates_removed = (
        deduplicate_movies(movies)
    )

    unique_movies = len(movies)

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%SZ")

    output_path = (
        RAW_DATA_DIR
        / f"tmdb_movies_{timestamp}.json"
    )

    payload = {
        "source": "tmdb",
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "pages": pages,
        "sort_by": sort_by,
        "movies_received": total_received,
        "duplicates_removed": duplicates_removed,
        "movie_count": unique_movies,
        "movies": movies,
    }

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            payload,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print()
    print("=" * 60)
    print("DISCOVERY INGESTION SUMMARY")
    print("=" * 60)
    print(
        f"Pages requested:   {pages}"
    )
    print(
        f"Movies received:   {total_received}"
    )
    print(
        f"Unique movies:     {unique_movies}"
    )
    print(
        f"Duplicates removed: {duplicates_removed}"
    )
    print(
        f"Output: {output_path}"
    )

    return output_path


if __name__ == "__main__":
    ingest_movies(
        pages=50,
        sort_by="popularity.desc",
    )