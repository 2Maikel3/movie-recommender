import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from typing import Any

from src.ranking.relevance import RECENT_DAYS, RECENT_MIN_POPULARITY, is_relevant


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"


# A safety limit so the web app keeps fitting on Vercel, not a way of choosing.
DEFAULT_TARGET_SIZE = 60_000

def load_latest_candidate_pool() -> Path:
    """Return the latest TMDB candidate pool."""

    files = sorted(
        RAW_DATA_DIR.glob(
            "tmdb_candidate_pool_*.json"
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not files:
        raise FileNotFoundError(
            "No TMDB candidate pool files found."
        )

    return files[0]


def load_movies(path: Path) -> list[dict[str, Any]]:
    """Load movies from a discovery snapshot."""

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    return data["movies"]


def deduplicate_movies(
    movies: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Deduplicate movies by TMDB ID."""

    unique_movies: dict[int, dict[str, Any]] = {}

    for movie in movies:
        movie_id = movie.get("id")

        if movie_id is None:
            continue

        unique_movies[movie_id] = movie

    return list(unique_movies.values())


def get_year(
    movie: dict[str, Any],
) -> int | None:
    """Extract release year."""

    release_date = movie.get("release_date")

    if not release_date:
        return None

    try:
        return int(release_date[:4])
    except (ValueError, TypeError):
        return None


def quality_score(
    movie: dict[str, Any],
) -> float:
    """
    Calculate a confidence-adjusted quality score.

    This is only used for catalogue selection.
    The final recommendation quality model will be
    implemented later.
    """

    rating = float(
        movie.get("vote_average") or 0
    )

    vote_count = int(
        movie.get("vote_count") or 0
    )

    # Minimum vote count used as a soft confidence factor.
    confidence = min(
        vote_count / 5000,
        1.0,
    )

    return rating * confidence


def popularity_score(
    movie: dict[str, Any],
) -> float:
    """Return normalized popularity signal."""

    return float(
        movie.get("popularity") or 0
    )


def build_diversity_buckets(
    movies: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """
    Group movies into broad diversity buckets.

    A movie can contribute to several dimensions,
    but selection itself remains one-record-per-film.
    """

    buckets: dict[str, list[dict[str, Any]]] = {}

    for movie in movies:
        year = get_year(movie)
        language = movie.get(
            "original_language"
        )

        if year is not None:
            decade = f"{(year // 10) * 10}s"

            buckets.setdefault(
                f"decade:{decade}",
                [],
            ).append(movie)

        if language:
            buckets.setdefault(
                f"language:{language}",
                [],
            ).append(movie)

    return buckets


def select_candidates(
    movies: list[dict[str, Any]],
    target_size: int = DEFAULT_TARGET_SIZE,
) -> list[dict[str, Any]]:
    """
    Select a diverse catalogue from the candidate pool.

    The selection prioritizes quality while ensuring
    representation across decades and languages.
    """

    if target_size <= 0:
        raise ValueError(
            "target_size must be greater than zero."
        )

    movies = [movie for movie in deduplicate_movies(movies) if is_relevant(movie)]

    if len(movies) <= target_size:
        return sorted(
            movies,
            key=quality_score,
            reverse=True,
        )

    for movie in movies:
        movie["_quality_score"] = (
            quality_score(movie)
        )

    buckets = build_diversity_buckets(
        movies
    )

    recent = (date.today() - timedelta(days=RECENT_DAYS)).isoformat()
    selected: dict[int, dict[str, Any]] = {
        movie["id"]: movie
        for movie in movies
        if (movie.get("release_date") or "") >= recent
        and popularity_score(movie) >= RECENT_MIN_POPULARITY
    }

    # -------------------------------------------------
    # Phase 1: guarantee representation by decade
    # -------------------------------------------------

    decade_buckets = {
        key: value
        for key, value in buckets.items()
        if key.startswith("decade:")
    }

    decade_target = max(
        50,
        target_size // max(
            len(decade_buckets),
            1,
        ),
    )

    for bucket_movies in decade_buckets.values():
        ranked = sorted(
            bucket_movies,
            key=quality_score,
            reverse=True,
        )

        for movie in ranked[:decade_target]:
            movie_id = movie["id"]

            if movie_id not in selected:
                selected[movie_id] = movie

    # -------------------------------------------------
    # Phase 2: guarantee language diversity
    # -------------------------------------------------

    language_buckets = {
        key: value
        for key, value in buckets.items()
        if key.startswith("language:")
    }

    language_target = max(
        10,
        target_size // max(
            len(language_buckets),
            1,
        ),
    )

    for bucket_movies in language_buckets.values():
        ranked = sorted(
            bucket_movies,
            key=quality_score,
            reverse=True,
        )

        for movie in ranked[:language_target]:
            movie_id = movie["id"]

            if (
                movie_id not in selected
                and len(selected) < target_size
            ):
                selected[movie_id] = movie

    # -------------------------------------------------
    # Phase 3: fill remaining slots by quality
    # -------------------------------------------------

    ranked_all = sorted(
        movies,
        key=lambda movie: (
            quality_score(movie),
            popularity_score(movie),
        ),
        reverse=True,
    )

    for movie in ranked_all:
        if len(selected) >= target_size:
            break

        movie_id = movie["id"]

        if movie_id not in selected:
            selected[movie_id] = movie

    result = list(selected.values())

    for movie in result:
        movie.pop(
            "_quality_score",
            None,
        )

    return result[:target_size]


def save_selection(
    movies: list[dict[str, Any]],
    source_file: Path,
) -> Path:
    """Save selected catalogue candidates."""

    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        PROCESSED_DATA_DIR
        / "selected_catalog.json"
    )

    decade_counts = Counter()
    language_counts = Counter()

    for movie in movies:
        year = get_year(movie)

        if year:
            decade_counts[
                f"{(year // 10) * 10}s"
            ] += 1

        language = movie.get(
            "original_language"
        )

        if language:
            language_counts[
                language
            ] += 1

    payload = {
        "source_file": str(source_file),
        "candidate_count": len(movies),
        "decades": dict(
            decade_counts
        ),
        "languages": dict(
            language_counts
        ),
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


def main() -> None:
    source_file = load_latest_candidate_pool()

    movies = load_movies(
        source_file
    )

    print(
        f"Source: {source_file}"
    )

    print(
        f"Candidate movies: {len(movies)}"
    )

    selected = select_candidates(
        movies,
        target_size=DEFAULT_TARGET_SIZE,
    )

    output_path = save_selection(
        selected,
        source_file,
    )

    print()
    print("=" * 60)
    print("CATALOGUE SELECTION")
    print("=" * 60)

    print(
        f"Candidates: {len(movies)}"
    )

    print(
        f"Selected:   {len(selected)}"
    )

    print(
        f"Output:     {output_path}"
    )


if __name__ == "__main__":
    main()
