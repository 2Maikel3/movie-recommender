import sqlite3
from pathlib import Path

from quality_score import (
    calculate_global_mean,
    calculate_vote_threshold,
    get_rating_parameters,
    weighted_rating,
)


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


def test_basic_formula():

    parameters = get_rating_parameters(
        get_connection()
    )

    score = weighted_rating(
        vote_average=10.0,
        vote_count=5,
        parameters=parameters,
    )

    assert score < 10.0

    print(
        "10.0 rating / 5 votes → "
        f"{score:.3f}"
    )


def test_high_vote_movie():

    parameters = get_rating_parameters(
        get_connection()
    )

    score = weighted_rating(
        vote_average=8.7,
        vote_count=50000,
        parameters=parameters,
    )

    assert score > parameters.global_mean

    print(
        "8.7 rating / 50,000 votes → "
        f"{score:.3f}"
    )


def test_more_votes_increase_confidence():

    parameters = get_rating_parameters(
        get_connection()
    )

    low_votes = weighted_rating(
        vote_average=9.0,
        vote_count=10,
        parameters=parameters,
    )

    high_votes = weighted_rating(
        vote_average=9.0,
        vote_count=10000,
        parameters=parameters,
    )

    assert high_votes > low_votes

    print(
        "9.0 / 10 votes → "
        f"{low_votes:.3f}"
    )

    print(
        "9.0 / 10,000 votes → "
        f"{high_votes:.3f}"
    )


def test_catalogue_parameters():

    connection = get_connection()

    try:

        parameters = get_rating_parameters(
            connection
        )

        assert (
            0
            <= parameters.global_mean
            <= 10
        )

        assert (
            parameters.min_votes
            >= 0
        )

        print()
        print(
            "CATALOGUE PARAMETERS"
        )
        print("-" * 40)

        print(
            "Global mean:",
            f"{parameters.global_mean:.3f}",
        )

        print(
            "Vote threshold:",
            parameters.min_votes,
        )

    finally:

        connection.close()


def test_rating_ordering():

    parameters = get_rating_parameters(
        get_connection()
    )

    # A well-established high-rated movie
    # should beat a movie with a perfect score
    # but almost no votes.

    established = weighted_rating(
        vote_average=8.5,
        vote_count=50000,
        parameters=parameters,
    )

    tiny_sample = weighted_rating(
        vote_average=10.0,
        vote_count=3,
        parameters=parameters,
    )

    assert established > tiny_sample

    print()
    print(
        "ESTABLISHED VS TINY SAMPLE"
    )
    print("-" * 40)

    print(
        "8.5 / 50,000 votes → "
        f"{established:.3f}"
    )

    print(
        "10.0 / 3 votes → "
        f"{tiny_sample:.3f}"
    )


def main():

    print("=" * 60)
    print("QUALITY SCORE TEST")
    print("=" * 60)

    test_catalogue_parameters()

    test_basic_formula()

    test_high_vote_movie()

    test_more_votes_increase_confidence()

    test_rating_ordering()

    print()
    print("=" * 60)
    print("ALL QUALITY SCORE TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()