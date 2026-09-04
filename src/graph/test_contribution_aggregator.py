import pytest

from src.graph.contribution_aggregator import (
    ContributionAggregator,
)


def test_first_position_has_full_weight():
    assert (
        ContributionAggregator.diminishing_factor(1)
        == pytest.approx(1.0)
    )


def test_second_position_has_lower_weight():
    assert (
        ContributionAggregator.diminishing_factor(2)
        < 1.0
    )


def test_later_positions_have_lower_weight():
    first = ContributionAggregator.diminishing_factor(1)
    second = ContributionAggregator.diminishing_factor(2)
    third = ContributionAggregator.diminishing_factor(3)

    assert first > second > third


def test_invalid_position():
    with pytest.raises(ValueError):
        ContributionAggregator.diminishing_factor(0)


def test_invalid_position_type():
    with pytest.raises(TypeError):
        ContributionAggregator.diminishing_factor("1")


def test_empty_contributions():
    assert (
        ContributionAggregator.aggregate([])
        == 0.0
    )


def test_single_contribution_is_unchanged():
    result = ContributionAggregator.aggregate(
        [10.0]
    )

    assert result == pytest.approx(10.0)


def test_multiple_contributions_have_diminishing_returns():
    result = ContributionAggregator.aggregate(
        [10.0, 10.0, 10.0]
    )

    naive = 30.0

    assert result < naive
    assert result > 10.0


def test_order_does_not_change_result():
    first = ContributionAggregator.aggregate(
        [10.0, 5.0, 2.0]
    )

    second = ContributionAggregator.aggregate(
        [2.0, 10.0, 5.0]
    )

    assert first == pytest.approx(second)


def test_negative_contribution():
    with pytest.raises(ValueError):
        ContributionAggregator.aggregate(
            [10.0, -2.0]
        )


def test_non_numeric_contribution():
    with pytest.raises(TypeError):
        ContributionAggregator.aggregate(
            [10.0, "5"]
        )


def test_aggregate_by_type():
    result = ContributionAggregator.aggregate_by_type(
        {
            "actor": [10.0, 10.0],
            "genre": [5.0],
        }
    )

    assert result["actor"] > 10.0
    assert result["actor"] < 20.0
    assert result["genre"] == pytest.approx(5.0)