import json
import time
from datetime import datetime, timezone
from pathlib import Path

from tmdb_client import TMDBClient


RAW_DATA_DIR = Path("data/raw")

REQUEST_DELAY_SECONDS = 0.1


def get_latest_discovery_file() -> Path:
    """Return the latest TMDB discovery file."""

    files = sorted(
        RAW_DATA_DIR.glob("tmdb_movies_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not files:
        raise FileNotFoundError(
            "No TMDB discovery files were found."
        )

    return files[0]


def load_movie_ids(path: Path) -> list[int]:
    """Load TMDB movie IDs from a discovery file."""

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    movie_ids = [
        movie["id"]
        for movie in data["movies"]
        if movie.get("id") is not None
    ]

    return movie_ids


def save_details(
    movies: list[dict],
    source_file: Path,
) -> Path:
    """Save enriched movie data as a raw JSON snapshot."""

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%SZ")

    output_path = (
        RAW_DATA_DIR
        / f"tmdb_movie_details_{timestamp}.json"
    )

    payload = {
        "source": "tmdb",
        "source_file": str(source_file),
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "movie_count": len(movies),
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

    return output_path


def ingest_movie_details(
    limit: int | None = None,
) -> Path:
    """
    Download enriched details for movies in the latest
    discovery snapshot.
    """

    source_file = get_latest_discovery_file()

    movie_ids = load_movie_ids(source_file)

    if limit is not None:
        movie_ids = movie_ids[:limit]

    print(f"Source file: {source_file}")
    print(f"Movies to enrich: {len(movie_ids)}")
    print()

    client = TMDBClient()

    movies = []
    failed_ids = []

    for index, movie_id in enumerate(
        movie_ids,
        start=1,
    ):
        print(
            f"[{index}/{len(movie_ids)}] "
            f"Downloading movie {movie_id}..."
        )

        try:
            movie = client.get_movie_details(
                movie_id
            )

            movies.append(movie)

            print(
                f"    ✓ {movie.get('title', 'Unknown')}"
            )

        except Exception as exc:
            print(
                f"    ✗ Failed: {exc}"
            )

            failed_ids.append(movie_id)

        time.sleep(
            REQUEST_DELAY_SECONDS
        )

    output_path = save_details(
        movies,
        source_file,
    )

    print()
    print("=" * 60)
    print("INGESTION SUMMARY")
    print("=" * 60)
    print(f"Requested: {len(movie_ids)}")
    print(f"Successful: {len(movies)}")
    print(f"Failed: {len(failed_ids)}")
    print(f"Output: {output_path}")

    if failed_ids:
        print()
        print("Failed movie IDs:")
        for movie_id in failed_ids:
            print(f"  - {movie_id}")

    return output_path


if __name__ == "__main__":
    ingest_movie_details()