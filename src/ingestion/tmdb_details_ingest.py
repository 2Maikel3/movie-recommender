import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb_client import TMDBClient
from src.ingestion.normalize_movie_details import (
    normalize_movie_details,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

CATALOG_FILE = (
    PROCESSED_DATA_DIR
    / "selected_catalog.json"
)

JSONL_FILE = (
    RAW_DATA_DIR
    / "tmdb_movie_details.jsonl"
)

CHECKPOINT_FILE = (
    PROCESSED_DATA_DIR
    / "details_checkpoint.json"
)

WORKERS = 8

TEST_MODE = False
TEST_LIMIT = 10

CHECKPOINT_INTERVAL = 200


def load_catalog() -> list[dict]:
    """Load the selected catalogue."""

    if not CATALOG_FILE.exists():
        raise FileNotFoundError(
            f"Catalogue not found: {CATALOG_FILE}"
        )

    with CATALOG_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    return data["movies"]


def load_checkpoint() -> dict:
    """Load ingestion checkpoint."""

    if not CHECKPOINT_FILE.exists():
        return {
            "completed_ids": [],
            "failed_ids": [],
        }

    with CHECKPOINT_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:
        return json.load(file)


def save_checkpoint(
    completed_ids: set[int],
    failed_ids: set[int],
) -> None:
    """Persist ingestion progress."""

    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    checkpoint = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "completed_ids": sorted(
            completed_ids
        ),
        "failed_ids": sorted(
            failed_ids
        ),
    }

    temporary_file = (
        CHECKPOINT_FILE.with_suffix(
            ".tmp"
        )
    )

    with temporary_file.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            checkpoint,
            file,
            ensure_ascii=False,
            indent=2,
        )

    temporary_file.replace(
        CHECKPOINT_FILE
    )


def load_jsonl_ids() -> set[int]:
    """
    Read IDs already stored in JSONL.

    JSONL is the source of truth for successful
    detail downloads.
    """

    if not JSONL_FILE.exists():
        return set()

    ids: set[int] = set()

    with JSONL_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:

        for line in file:

            if not line.strip():
                continue

            movie = json.loads(line)

            movie_id = movie.get("id")

            if movie_id is not None:
                ids.add(movie_id)

    return ids


def append_detail(
    movie: dict,
) -> None:
    """Append one movie detail record to JSONL."""

    RAW_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with JSONL_FILE.open(
        "a",
        encoding="utf-8",
    ) as file:

        file.write(
            json.dumps(
                movie,
                ensure_ascii=False,
            )
        )

        file.write("\n")

        file.flush()


def fetch_movie_details(
    client: TMDBClient,
    movie_id: int,
) -> dict | None:
    """Fetch one film. The client already retries rate limits and brief failures."""

    try:
        return normalize_movie_details(client.get_movie_details(movie_id))
    except Exception as error:
        print(f"    {movie_id}: {error}")
        return None


def ingest_details() -> None:
    """Run resumable incremental detail ingestion."""

    movies = load_catalog()

    if TEST_MODE:
        movies = movies[:TEST_LIMIT]

    checkpoint = load_checkpoint()

    checkpoint_completed = set(
        checkpoint.get(
            "completed_ids",
            [],
        )
    )

    failed_ids = set(
        checkpoint.get(
            "failed_ids",
            [],
        )
    )

    jsonl_ids = load_jsonl_ids()

    # JSONL is the source of truth.
    completed_ids = jsonl_ids

    # If checkpoint contained IDs that are not in
    # JSONL, they are considered incomplete.
    stale_checkpoint_ids = (
        checkpoint_completed
        - completed_ids
    )

    if stale_checkpoint_ids:

        print(
            f"WARNING: "
            f"{len(stale_checkpoint_ids)} "
            f"checkpoint IDs are missing "
            f"from JSONL."
        )

        checkpoint_completed = completed_ids

    client = TMDBClient()

    total = len(movies)

    remaining = [
        movie
        for movie in movies
        if movie["id"]
        not in completed_ids
    ]

    print("=" * 60)
    print("TMDB DETAILS INGESTION")
    print("=" * 60)

    print(
        f"Catalogue size: "
        f"{total}"
    )

    print(
        f"Details in JSONL: "
        f"{len(completed_ids)}"
    )

    print(
        f"Previously failed: "
        f"{len(failed_ids)}"
    )

    print(
        f"Remaining: "
        f"{len(remaining)}"
    )

    print()

    def fetch(movie: dict) -> tuple[dict, dict | None]:
        return movie, fetch_movie_details(client, movie["id"])

    started = time.monotonic()

    # Downloads run in parallel; only this thread writes to disk.
    with ThreadPoolExecutor(WORKERS) as pool:
        for index, (movie, details) in enumerate(
            pool.map(fetch, remaining), start=1
        ):
            if details is None:
                failed_ids.add(movie["id"])
            else:
                append_detail(details)
                completed_ids.add(movie["id"])
                failed_ids.discard(movie["id"])

            if index % CHECKPOINT_INTERVAL == 0 or index == len(remaining):
                save_checkpoint(completed_ids, failed_ids)
                pace = (time.monotonic() - started) / index
                left = pace * (len(remaining) - index) / 60
                print(f"[{index}/{len(remaining)}] about {left:.0f} min left")

    print()
    print("=" * 60)
    print("INGESTION SUMMARY")
    print("=" * 60)

    print(
        f"Catalogue: "
        f"{total}"
    )

    print(
        f"Successful: "
        f"{len(completed_ids)}"
    )

    print(
        f"Failed: "
        f"{len(failed_ids)}"
    )

    pending = sum(1 for movie in movies if movie["id"] not in completed_ids)

    print(
        f"Remaining: "
        f"{pending}"
    )

    print(
        f"Output: "
        f"{JSONL_FILE}"
    )

    print(
        f"Checkpoint: "
        f"{CHECKPOINT_FILE}"
    )


if __name__ == "__main__":
    ingest_details()
