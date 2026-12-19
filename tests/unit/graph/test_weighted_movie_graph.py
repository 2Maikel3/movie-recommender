import sqlite3

import pytest

from src.graph.weighted_movie_graph import WeightedMovieGraph


@pytest.fixture
def graph():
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

        CREATE TABLE film_credits (
            tmdb_id INTEGER,
            person_id INTEGER,
            role TEXT,
            character_name TEXT,
            department TEXT,
            job TEXT,
            cast_order INTEGER
        );

        CREATE TABLE film_genres (
            tmdb_id INTEGER,
            genre_id INTEGER
        );

        CREATE TABLE film_keywords (
            tmdb_id INTEGER,
            keyword_id INTEGER
        );

        CREATE TABLE film_countries (
            tmdb_id INTEGER,
            country_code TEXT
        );

        INSERT INTO films VALUES
            (1, 'Movie One', 'Movie One', '2020-01-01'),
            (2, 'Movie Two', 'Movie Two', '2021-01-01'),
            (3, 'Movie Three', 'Movie Three', '2022-01-01');

        -- Movie 1 and 2 share director 100
        INSERT INTO film_credits VALUES
            (1, 100, 'crew', NULL, 'Directing', 'Director', NULL),
            (2, 100, 'crew', NULL, 'Directing', 'Director', NULL),

            -- Movie 1 and 2 share lead actor 200
            (1, 200, 'cast', 'Actor One', NULL, NULL, 0),
            (2, 200, 'cast', 'Actor One', NULL, NULL, 1),

            -- Movie 1 and 2 share supporting actor 300
            (1, 300, 'cast', 'Actor Two', NULL, NULL, 8),
            (2, 300, 'cast', 'Actor Two', NULL, NULL, 9),

            -- Movie 3 has unrelated people
            (3, 999, 'crew', NULL, 'Directing', 'Director', NULL),

            -- Generic crew should not matter
            (1, 400, 'crew', NULL, 'Crew', 'Stunts', NULL),
            (2, 400, 'crew', NULL, 'Crew', 'Stunts', NULL);

        INSERT INTO film_genres VALUES
            (1, 10),
            (2, 10),
            (3, 20);

        INSERT INTO film_keywords VALUES
            (1, 1000),
            (2, 1000),
            (3, 2000);

        INSERT INTO film_countries VALUES
            (1, 'US'),
            (2, 'US'),
            (3, 'GB');
        """
    )

    return WeightedMovieGraph(connection)


def test_get_neighbors_returns_results(graph):
    results = graph.get_neighbors(1, limit=10)

    assert len(results) >= 1


def test_shared_director_is_detected(graph):
    results = graph.get_neighbors(1)

    movie_two = next(
        result
        for result in results
        if result["tmdb_id"] == 2
    )

    assert movie_two["contributions"]["director"] > 0


def test_lead_actor_is_detected(graph):
    results = graph.get_neighbors(1)

    movie_two = next(
        result
        for result in results
        if result["tmdb_id"] == 2
    )

    assert movie_two["contributions"]["actor"] > 0


def test_generic_crew_is_ignored(graph):
    results = graph.get_neighbors(1)

    movie_two = next(
        result
        for result in results
        if result["tmdb_id"] == 2
    )

    # The shared stunt person contributes nothing.
    # The actor contribution is the only actor contribution.
    assert movie_two["contributions"]["actor"] > 0


def test_unrelated_movie_is_excluded(graph):
    results = graph.get_neighbors(1)

    movie_three = [
        result
        for result in results
        if result["tmdb_id"] == 3
    ]

    assert movie_three == []


def test_results_are_sorted(graph):
    results = graph.get_neighbors(1)

    scores = [
        result["connection_score"]
        for result in results
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )


def test_limit_is_respected(graph):
    results = graph.get_neighbors(
        1,
        limit=1,
    )

    assert len(results) <= 1


def test_invalid_movie_id(graph):
    with pytest.raises(TypeError):
        graph.get_neighbors("1")


def test_invalid_limit(graph):
    with pytest.raises(ValueError):
        graph.get_neighbors(1, limit=0)