import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

INPUT_FILE = (
    RAW_DATA_DIR
    / "tmdb_movie_details_latest.json"
)

OUTPUT_FILE = (
    RAW_DATA_DIR
    / "tmdb_movie_details.jsonl"
)


def main() -> None:

    print(f"Reading: {INPUT_FILE}")

    with INPUT_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    movies = data.get(
        "movies",
        [],
    )

    print(
        f"Movies found: {len(movies)}"
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        for movie in movies:

            file.write(
                json.dumps(
                    movie,
                    ensure_ascii=False,
                )
            )

            file.write("\n")

    print(
        f"Created: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()