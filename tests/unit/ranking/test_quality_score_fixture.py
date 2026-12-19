"""Bayesian weighted rating, checked by hand and against the fixture catalogue."""

import pytest

from src.ranking.quality_score import (
    RatingParameters,
    calculate_global_mean,
    calculate_vote_threshold,
    get_rating_parameters,
    weighted_rating,
)


def test_weighted_rating_formula():
    parameters = RatingParameters(global_mean=6.0, min_votes=100)

    # (100/200) * 8 + (100/200) * 6 = 7
    assert weighted_rating(8.0, 100, parameters) == pytest.approx(7.0)


def test_no_votes_falls_back_to_catalogue_mean():
    parameters = RatingParameters(global_mean=6.5, min_votes=0)

    assert weighted_rating(9.0, 0, parameters) == pytest.approx(6.5)


def test_more_votes_pull_towards_own_rating():
    parameters = RatingParameters(global_mean=6.0, min_votes=1000)

    few = weighted_rating(9.0, 10, parameters)
    many = weighted_rating(9.0, 100_000, parameters)

    assert few < many < 9.0


def test_invalid_inputs_are_rejected():
    parameters = RatingParameters(global_mean=6.0, min_votes=10)

    with pytest.raises(ValueError):
        weighted_rating(None, 10, parameters)

    with pytest.raises(ValueError):
        weighted_rating(7.0, -1, parameters)

    with pytest.raises(ValueError):
        calculate_global_mean([])

    with pytest.raises(ValueError):
        calculate_vote_threshold([(7.0, 10)], percentile=1.5)


def test_parameters_from_catalogue(catalog_db):
    parameters = get_rating_parameters(catalog_db)

    ratings = [
        (row[0], row[1])
        for row in catalog_db.execute(
            "SELECT vote_average, vote_count FROM films"
        )
    ]

    assert parameters.global_mean == pytest.approx(calculate_global_mean(ratings))
    assert parameters.min_votes == calculate_vote_threshold(ratings)
