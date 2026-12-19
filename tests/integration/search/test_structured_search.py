import sqlite3
from pathlib import Path

from src.search.structured_search import (
    search_by_actor,
    search_by_director,
    search_by_genre,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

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
    title,
    results,
):

    print()
    print("=" * 60)
    print(title)
    print("=" * 60)

    print(
        f"Results: {len(results)}"
    )

    print("-" * 60)

    for movie in results:

        print(
            f"{movie['tmdb_id']:<8} "
            f"{movie['title_en'][:40]:<40} "
            f"{movie['release_year'] or '':<6} "
            f"{movie['vote_average']:<6.2f}"
        )


def test_director(connection):

    results = search_by_director(
        connection,
        "Christopher Nolan",
    )

    assert results

    assert all(
        connection.execute(
            """
            SELECT 1
            FROM film_credits fc
            JOIN people p
                ON p.person_id = fc.person_id
            WHERE fc.tmdb_id = ?
              AND LOWER(p.name) = LOWER(?)
              AND (
                  LOWER(fc.job) = 'director'
                  OR LOWER(fc.role) = 'director'
              )
            """,
            (
                movie["tmdb_id"],
                "Christopher Nolan",
            ),
        ).fetchone()
        for movie in results
    )

    print_results(
        "DIRECTOR — CHRISTOPHER NOLAN",
        results,
    )


def test_actor(connection):

    results = search_by_actor(
        connection,
        "Leonardo DiCaprio",
    )

    assert results

    print_results(
        "ACTOR — LEONARDO DICAPRIO",
        results,
    )


def test_genre(connection):

    results = search_by_genre(
        connection,
        "Science Fiction",
    )

    assert results

    assert all(
        connection.execute(
            """
            SELECT 1
            FROM film_genres fg
            JOIN genres g
                ON g.genre_id = fg.genre_id
            WHERE fg.tmdb_id = ?
              AND LOWER(g.name) = LOWER(?)
            """,
            (
                movie["tmdb_id"],
                "Science Fiction",
            ),
        ).fetchone()
        for movie in results
    )

    print_results(
        "GENRE — SCIENCE FICTION",
        results,
    )


def main():

    print("=" * 60)
    print("STRUCTURED SEARCH TEST")
    print("=" * 60)

    connection = get_connection()

    try:

        test_director(connection)

        test_actor(connection)

        test_genre(connection)

    finally:

        connection.close()

    print()
    print("=" * 60)
    print("ALL STRUCTURED SEARCH TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()