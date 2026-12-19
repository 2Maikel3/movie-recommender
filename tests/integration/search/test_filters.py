import sqlite3
from pathlib import Path

from src.search.filters import MovieFilters, get_filtered_movies


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATABASE_PATH = PROJECT_ROOT / "data" / "movie_catalog.db"


def get_connection():
    connection = sqlite3.connect(
        DATABASE_PATH
    )
    connection.row_factory = sqlite3.Row
    return connection


def print_test(
    name: str,
    movies,
):
    print()
    print("=" * 60)
    print(name)
    print("=" * 60)
    print(f"Results: {len(movies)}")
    print("-" * 60)

    for movie in movies[:10]:
        print(
            f"{movie['tmdb_id']:<8} "
            f"{(movie['title_en'] or '')[:40]:<40} "
            f"{movie['release_year'] or '':<6} "
            f"{movie['runtime_minutes'] or '':<5} "
            f"{movie['vote_average']:.2f}"
        )


def test_runtime_max(connection):
    filters = MovieFilters(
        runtime_max=100,
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    assert all(
        movie["runtime_minutes"] is None
        or movie["runtime_minutes"] <= 100
        for movie in movies
    )

    print_test(
        "RUNTIME <= 100 MINUTES",
        movies,
    )


def test_year_range(connection):
    filters = MovieFilters(
        year_min=2000,
        year_max=2010,
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    assert all(
        movie["release_year"] is not None
        and 2000 <= movie["release_year"] <= 2010
        for movie in movies
    )

    print_test(
        "YEAR 2000-2010",
        movies,
    )


def test_min_rating(connection):
    filters = MovieFilters(
        min_rating=8.0,
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    assert all(
        movie["vote_average"] >= 8.0
        for movie in movies
    )

    print_test(
        "RATING >= 8.0",
        movies,
    )


def test_min_vote_count(connection):
    filters = MovieFilters(
        min_vote_count=10000,
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    assert all(
        movie["vote_count"] >= 10000
        for movie in movies
    )

    print_test(
        "VOTE COUNT >= 10,000",
        movies,
    )


def test_language(connection):
    filters = MovieFilters(
        original_language="ko",
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    assert all(
        movie["original_language"] == "ko"
        for movie in movies
    )

    print_test(
        "ORIGINAL LANGUAGE = KOREAN",
        movies,
    )


def test_genre_include(connection):
    filters = MovieFilters(
        genres_include=[
            "Science Fiction",
        ],
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    for movie in movies:

        genre_rows = connection.execute(
            """
            SELECT g.name
            FROM genres g
            JOIN film_genres fg
                ON fg.genre_id = g.genre_id
            WHERE fg.tmdb_id = ?
            """,
            (movie["tmdb_id"],),
        ).fetchall()

        genres = {
            row[0]
            for row in genre_rows
        }

        assert "Science Fiction" in genres

    print_test(
        "GENRE = SCIENCE FICTION",
        movies,
    )


def test_genre_exclude(connection):
    filters = MovieFilters(
        genres_exclude=[
            "Horror",
        ],
    )

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    for movie in movies:

        genre_rows = connection.execute(
            """
            SELECT g.name
            FROM genres g
            JOIN film_genres fg
                ON fg.genre_id = g.genre_id
            WHERE fg.tmdb_id = ?
            """,
            (movie["tmdb_id"],),
        ).fetchall()

        genres = {
            row[0]
            for row in genre_rows
        }

        assert "Horror" not in genres

    print_test(
        "EXCLUDE HORROR",
        movies,
    )


def test_combined_filters(connection):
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

    movies = get_filtered_movies(
        connection,
        filters,
    )

    assert movies

    for movie in movies:

        assert movie["release_year"] is not None
        assert 2000 <= movie["release_year"] <= 2025

        assert movie["runtime_minutes"] is not None
        assert movie["runtime_minutes"] <= 120

        assert movie["vote_average"] >= 7.0

        genre_rows = connection.execute(
            """
            SELECT g.name
            FROM genres g
            JOIN film_genres fg
                ON fg.genre_id = g.genre_id
            WHERE fg.tmdb_id = ?
            """,
            (movie["tmdb_id"],),
        ).fetchall()

        genres = {
            row[0]
            for row in genre_rows
        }

        assert "Science Fiction" in genres
        assert "Horror" not in genres

    print_test(
        "COMBINED FILTERS",
        movies,
    )


def main():

    print("=" * 60)
    print("HARD FILTER TESTS")
    print("=" * 60)

    connection = get_connection()

    try:

        test_runtime_max(connection)
        test_year_range(connection)
        test_min_rating(connection)
        test_min_vote_count(connection)
        test_language(connection)
        test_genre_include(connection)
        test_genre_exclude(connection)
        test_combined_filters(connection)

    finally:
        connection.close()

    print()
    print("=" * 60)
    print("ALL FILTER TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()