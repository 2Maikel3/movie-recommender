import sqlite3

import pytest

from src.graph.movie_graph import MovieGraph


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    connection.executescript(
        """
        CREATE TABLE films (
            tmdb_id INTEGER PRIMARY KEY,
            title_en TEXT,
            title_original TEXT,
            release_date TEXT
        );

        CREATE TABLE film_genres (
            tmdb_id INTEGER,
            genre_id INTEGER
        );

        CREATE TABLE film_credits (
            tmdb_id INTEGER,
            person_id INTEGER
        );

        CREATE TABLE film_keywords (
            tmdb_id INTEGER,
            keyword_id INTEGER
        );

        CREATE TABLE film_countries (
            tmdb_id INTEGER,
            country_code TEXT
        );
        """
    )

    connection.executemany(
        "INSERT INTO films VALUES (?, ?, ?, ?)",
        [
            (1, "Movie A", "Movie A", "2020-01-01"),
            (2, "Movie B", "Movie B", "2021-01-01"),
            (3, "Movie C", "Movie C", "2022-01-01"),
            (4, "Movie D", "Movie D", "2023-01-01"),
        ],
    )

    connection.executemany(
        "INSERT INTO film_genres VALUES (?, ?)",
        [
            (1, 10),
            (1, 20),
            (2, 10),
            (2, 30),
            (3, 20),
            (3, 30),
            (4, 40),
        ],
    )

    connection.executemany(
        "INSERT INTO film_credits VALUES (?, ?)",
        [
            (1, 100),
            (2, 100),
            (3, 200),
            (4, 300),
        ],
    )

    connection.executemany(
        "INSERT INTO film_keywords VALUES (?, ?)",
        [
            (1, 1000),
            (2, 1000),
            (3, 2000),
            (4, 3000),
        ],
    )

    connection.executemany(
        "INSERT INTO film_countries VALUES (?, ?)",
        [
            (1, "US"),
            (2, "US"),
            (3, "GB"),
            (4, "FR"),
        ]
    )

    connection.commit()

    yield connection

    connection.close()


def test_shared_entities(connection):
    graph = MovieGraph(connection)

    results = graph.get_neighbors(
        movie_id=1,
        limit=10,
    )

    assert len(results) == 2

    movie_b = next(
        result
        for result in results
        if result["tmdb_id"] == 2
    )

    assert movie_b["shared_genres"] == 1
    assert movie_b["shared_people"] == 1
    assert movie_b["shared_keywords"] == 1
    assert movie_b["shared_countries"] == 1


def test_connection_score(connection):
    graph = MovieGraph(connection)

    results = graph.get_neighbors(
        movie_id=1,
        limit=10,
    )

    movie_b = next(
        result
        for result in results
        if result["tmdb_id"] == 2
    )

    assert movie_b["connection_score"] == 4


def test_unrelated_movies_are_excluded(connection):
    graph = MovieGraph(connection)

    results = graph.get_neighbors(
        movie_id=1,
        limit=10,
    )

    ids = {
        result["tmdb_id"]
        for result in results
    }

    assert 4 not in ids


def test_movie_itself_is_excluded(connection):
    graph = MovieGraph(connection)

    results = graph.get_neighbors(
        movie_id=1,
        limit=10,
    )

    ids = {
        result["tmdb_id"]
        for result in results
    }

    assert 1 not in ids


def test_limit(connection):
    graph = MovieGraph(connection)

    results = graph.get_neighbors(
        movie_id=1,
        limit=1,
    )

    assert len(results) == 1


def test_invalid_movie_id(connection):
    graph = MovieGraph(connection)

    with pytest.raises(ValueError):
        graph.get_neighbors(
            movie_id=0,
        )


def test_invalid_limit(connection):
    graph = MovieGraph(connection)

    with pytest.raises(ValueError):
        graph.get_neighbors(
            movie_id=1,
            limit=0,
        )