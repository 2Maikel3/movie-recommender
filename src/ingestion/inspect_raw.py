import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def get_latest_raw_file() -> Path:
    """Return the most recently generated TMDB raw file."""

    files = sorted(
        RAW_DATA_DIR.glob("tmdb_movies_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not files:
        raise FileNotFoundError(
            "No TMDB raw files were found."
        )

    return files[0]


def inspect_movie(movie: dict) -> None:
    """Print the available fields for one movie."""

    print("\nMOVIE SAMPLE")
    print("=" * 50)

    for key, value in movie.items():
        print(f"{key}: {value}")


def main() -> None:
    raw_file = get_latest_raw_file()

    print(f"Reading: {raw_file}")

    with raw_file.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    movies = data["movies"]

    print(f"\nNumber of movies: {len(movies)}")

    print("\nTop-level dataset fields:")
    print(list(data.keys()))

    inspect_movie(movies[0])


if __name__ == "__main__":
    main()