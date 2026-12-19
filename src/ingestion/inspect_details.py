import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def get_latest_details_file() -> Path:
    """Return the latest enriched TMDB file."""

    files = sorted(
        RAW_DATA_DIR.glob("tmdb_movie_details_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not files:
        raise FileNotFoundError(
            "No enriched TMDB files were found."
        )

    return files[0]


def inspect_structure(
    value,
    prefix: str = "",
) -> None:
    """Recursively print the structure of a JSON object."""

    if isinstance(value, dict):
        for key, child in value.items():
            current_path = (
                f"{prefix}.{key}"
                if prefix
                else key
            )

            if isinstance(child, dict):
                print(f"{current_path}: dict")
                inspect_structure(
                    child,
                    current_path,
                )

            elif isinstance(child, list):
                print(
                    f"{current_path}: "
                    f"list[{len(child)}]"
                )

                if child:
                    inspect_structure(
                        child[0],
                        f"{current_path}[]",
                    )

            else:
                print(
                    f"{current_path}: "
                    f"{type(child).__name__}"
                )

    elif isinstance(value, list):
        print(
            f"{prefix}: list[{len(value)}]"
        )


def main() -> None:
    path = get_latest_details_file()

    print(f"Reading: {path}")

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    print()
    print(
        f"Movies: {len(data['movies'])}"
    )

    movie = data["movies"][0]

    print()
    print(
        f"Movie: {movie.get('title')}"
    )

    print()
    print("STRUCTURE")
    print("=" * 60)

    inspect_structure(movie)


if __name__ == "__main__":
    main()