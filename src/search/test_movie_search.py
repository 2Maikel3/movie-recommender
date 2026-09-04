import sqlite3

import pytest

from src.search.movie_search import MovieSearch


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    connection.execute(
        """
        CREATE TABLE films (
            tmdb_id INTEGER PRIMARY KEY,
            title_en TEXT,
            title_original TEXT,
            release_date TEXT
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE film_search (
            tmdb_id INTEGER PRIMARY KEY,
            search_text TEXT
        )
        """
    )

    connection.execute(
        """
        CREATE VIRTUAL TABLE film_search_fts
        USING fts5(
            search_text,
            content='film_search',
            content_rowid='tmdb_id'
        )
        """
    )

    movies = [
        (
            157336,
            "Interstellar",
            "Interstellar",
            "2014-11-07",
        ),
        (
            272,
            "Batman Begins",
            "Batman Begins",
            "2005-06-10",
        ),
        (
            155,
            "The Dark Knight",
            "The Dark Knight",
            "2008-07-18",
        ),
    ]

    connection.executemany(
        """
        INSERT INTO films
        VALUES (?, ?, ?, ?)
        """,
        movies,
    )

    search_data = [
        (
            157336,
            "Interstellar",
        ),
        (
            272,
            "Batman Begins",
        ),
        (
            155,
            "The Dark Knight",
        ),
    ]

    connection.executemany(
        """
        INSERT INTO film_search
        VALUES (?, ?)
        """,
        search_data,
    )

    connection.execute(
        """
        INSERT INTO film_search_fts(
            rowid,
            search_text
        )
        SELECT
            tmdb_id,
            search_text
        FROM film_search
        """
    )

    connection.commit()

    yield connection

    connection.close()


def test_search_exact_title(connection):
    search = MovieSearch(connection)

    results = search.search("Interstellar")

    assert len(results) == 1
    assert results[0]["tmdb_id"] == 157336
    assert results[0]["title"] == "Interstellar"


def test_search_partial_title(connection):
    search = MovieSearch(connection)

    results = search.search("Dark")

    assert len(results) == 1
    assert results[0]["tmdb_id"] == 155


def test_search_unknown_movie(connection):
    search = MovieSearch(connection)

    results = search.search("This Movie Does Not Exist")

    assert results == []


def test_empty_query(connection):
    search = MovieSearch(connection)

    assert search.search("") == []
    assert search.search("   ") == []


def test_invalid_limit(connection):
    search = MovieSearch(connection)

    with pytest.raises(ValueError):
        search.search("Interstellar", limit=0)