import sqlite3
from pathlib import Path

from src.search.filters import MovieFilters
from src.search.search_engine import search_movies


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_PATH = (
    PROJECT_ROOT
    / "data"
    / "movie_catalog.db"
)


def get_connection():
    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.row_factory = sqlite3.Row

    return connection


def print_results(
    title: str,
    results,
):

    print()
    print("=" * 80)
    print(title)
    print("=" * 80)

    print(
        f"Results: {len(results)}"
    )

    print("-" * 80)

    for result in results:

        print(
            f"{result.tmdb_id:<8} "
            f"{result.title[:38]:<38} "
            f"{str(result.release_year or ''):<6} "
            f"{result.vote_average:<5.2f} "
            f"Q={result.quality_score:<6.3f} "
            f"P={result.popularity_score:<6.3f} "
            f"FINAL={result.final_score:<6.3f}"
        )

def test_basic_search(connection):

    results = search_movies(
        connection,
        query='"Spider-Man"',
        limit=10,
    )

    assert results

    print_results(
        "BASIC SEARCH — SPIDER-MAN",
        results,
    )


def test_search_with_runtime_filter(
    connection,
):

    filters = MovieFilters(
        runtime_max=100,
    )

    results = search_movies(
        connection,
        query="space",
        filters=filters,
        limit=20,
    )

    assert results

    assert all(
        movie.runtime_minutes is not None
        and movie.runtime_minutes <= 100
        for movie in results
    )

    print_results(
        "SEARCH + RUNTIME <= 100",
        results,
    )


def test_search_with_genres(
    connection,
):

    filters = MovieFilters(
        genres_include=[
            "Science Fiction",
        ],
        genres_exclude=[
            "Horror",
        ],
    )

    results = search_movies(
        connection,
        query="space",
        filters=filters,
        limit=20,
    )

    assert results

    print_results(
        "SEARCH + SCI-FI + NO HORROR",
        results,
    )


def test_search_with_multiple_filters(
    connection,
):

    filters = MovieFilters(
        genres_include=[
            "Science Fiction",
        ],
        genres_exclude=[
            "Horror",
        ],
        year_min=2000,
        year_max=2025,
        runtime_max=120,
        min_rating=7.0,
    )

    results = search_movies(
        connection,
        query="space survival",
        filters=filters,
        limit=20,
    )

    assert results

    assert all(
        movie.release_year is not None
        and 2000
        <= movie.release_year
        <= 2025
        for movie in results
    )

    assert all(
        movie.runtime_minutes is not None
        and movie.runtime_minutes <= 120
        for movie in results
    )

    assert all(
        movie.vote_average >= 7.0
        for movie in results
    )

    print_results(
        "SEARCH + MULTIPLE HARD FILTERS",
        results,
    )


def test_korean_search(connection):

    filters = MovieFilters(
        original_language="ko",
    )

    results = search_movies(
        connection,
        query="crime",
        filters=filters,
        limit=10,
    )

    assert results

    assert all(
        movie.tmdb_id > 0
        for movie in results
    )

    print_results(
        "KOREAN CRIME",
        results,
    )

def test_quality_score_is_present(
    connection,
):

    results = search_movies(
        connection,
        query='"Spider-Man"',
        limit=10,
    )

    assert results

    assert all(
        result.quality_score > 0
        for result in results
    )

    print()
    print(
        "QUALITY SCORE CHECK"
    )

    for result in results[:5]:

        print(
            f"{result.title:<40} "
            f"rating={result.vote_average:.2f} "
            f"votes={result.vote_count:<7} "
            f"quality={result.quality_score:.3f}"
        )


def test_results_are_ranked(
    connection,
):

    results = search_movies(
        connection,
        query='"Spider-Man"',
        limit=10,
    )

    assert results

    scores = [
        result.final_score
        for result in results
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )

    print()
    print(
        "RANKING ORDER CHECK"
    )

    for result in results:

        print(
            f"{result.title:<40} "
            f"FINAL={result.final_score:.4f}"
        )


def main():

    print("=" * 60)
    print("SEARCH ENGINE TEST")
    print("=" * 60)

    connection = get_connection()

    try:

        test_basic_search(
            connection
        )

        test_search_with_runtime_filter(
            connection
        )

        test_search_with_genres(
            connection
        )

        test_search_with_multiple_filters(
            connection
        )

        test_korean_search(
            connection
        )

        test_quality_score_is_present(
            connection
        )

        test_results_are_ranked(
            connection
        )
        
    finally:

        connection.close()

    print()
    print("=" * 60)
    print("ALL SEARCH ENGINE TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()