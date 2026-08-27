import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

JSONL_FILE = (
    RAW_DATA_DIR
    / "tmdb_movie_details.jsonl"
)

CHECKPOINT_FILE = (
    PROCESSED_DATA_DIR
    / "details_checkpoint.json"
)


def main() -> None:

    if not JSONL_FILE.exists():
        raise FileNotFoundError(
            f"JSONL not found: {JSONL_FILE}"
        )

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

    checkpoint = {
        "completed_ids": sorted(ids),
        "failed_ids": [],
    }

    with CHECKPOINT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            checkpoint,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("=" * 60)
    print("CHECKPOINT SYNCHRONIZED")
    print("=" * 60)

    print(
        f"JSONL movies: "
        f"{len(ids)}"
    )

    print(
        f"Completed IDs: "
        f"{len(ids)}"
    )

    print(
        f"Failed IDs: "
        f"0"
    )

    print(
        f"Checkpoint: "
        f"{CHECKPOINT_FILE}"
    )


if __name__ == "__main__":
    main()