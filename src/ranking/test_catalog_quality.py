import sqlite3

import pytest

from src.ranking.catalog_quality import (
    get_movie_quality_scores,
)


@pytest.fixture
def connection():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    connection.execute(
        """
        CREATE TABLE films (
            tmdb_id INTEGER PRIMARY KEY,
            vote_average REAL,
            vote_count INTEGER
        )
        """
    )

    connection.executemany(
        """
        INSERT INTO films (
            tmdb_id,
            vote_average,
            vote_count
        )
        VALUES (?, ?, ?)
        """,
        [
            (1, 8.0, 100),
            (2, 9.0, 10000),
            (3, 7.0, 50),
        ],
    )

    connection.commit()

    yield connection

    connection.close()


def test_empty_movie_ids(connection):

    scores = get_movie_quality_scores(
        connection,
        [],
    )

    assert scores == {}


def test_quality_scores_are_returned(
    connection,
):

    scores = get_movie_quality_scores(
        connection,
        [1, 2, 3],
    )

    assert len(scores) == 3

    assert 1 in scores
    assert 2 in scores
    assert 3 in scores


def test_quality_scores_are_floats(
    connection,
):

    scores = get_movie_quality_scores(
        connection,
        [1, 2, 3],
    )

    assert all(
        isinstance(score, float)
        for score in scores.values()
    )


def test_high_vote_movie_has_strong_rating(
    connection,
):

    scores = get_movie_quality_scores(
        connection,
        [1, 2],
    )

    assert scores[2] > scores[1]


def test_duplicate_ids_are_removed(
    connection,
):

    scores = get_movie_quality_scores(
        connection,
        [1, 1, 2, 2],
    )

    assert len(scores) == 2