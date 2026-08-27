import json
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SELECTION_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "selected_catalog.json"
)


def get_decade(
    release_date: str | None,
) -> str:
    if not release_date:
        return "unknown"

    try:
        year = int(release_date[:4])
    except (ValueError, TypeError):
        return "unknown"

    return f"{(year // 10) * 10}s"


def main() -> None:

    with SELECTION_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    movies = data["movies"]

    decades = Counter()
    languages = Counter()
    genres = Counter()

    for movie in movies:

        decades[
            get_decade(
                movie.get("release_date")
            )
        ] += 1

        language = movie.get(
            "original_language"
        )

        if language:
            languages[language] += 1

        for genre_id in movie.get(
            "genre_ids",
            [],
        ):
            genres[genre_id] += 1

    print("=" * 60)
    print("CATALOGUE DISTRIBUTION")
    print("=" * 60)

    print(
        f"\nTotal movies: {len(movies)}"
    )

    print("\nDECADES")
    print("-" * 60)

    for decade, count in sorted(
        decades.items()
    ):
        percentage = (
            count / len(movies) * 100
        )

        print(
            f"{decade:<10} "
            f"{count:>5} "
            f"({percentage:>5.1f}%)"
        )

    print("\nLANGUAGES")
    print("-" * 60)

    for language, count in (
        languages.most_common(20)
    ):
        percentage = (
            count / len(movies) * 100
        )

        print(
            f"{language:<10} "
            f"{count:>5} "
            f"({percentage:>5.1f}%)"
        )

    print("\nGENRES")
    print("-" * 60)

    for genre_id, count in (
        genres.most_common()
    ):
        percentage = (
            count / len(movies) * 100
        )

        print(
            f"{genre_id:<10} "
            f"{count:>5} "
            f"({percentage:>5.1f}%)"
        )


if __name__ == "__main__":
    main()