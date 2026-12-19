import pytest

from src.graph.entity_weights import EntityWeights


def test_director_weight():
    weight = EntityWeights.crew_weight(
        "Directing",
        "Director",
    )

    assert weight == 8.0


def test_writer_weight():
    assert EntityWeights.crew_weight(
        "Writing",
        "Writer",
    ) == 4.0

    assert EntityWeights.crew_weight(
        "Writing",
        "Screenplay",
    ) == 4.0

    assert EntityWeights.crew_weight(
        "Writing",
        "Story",
    ) == 4.0


def test_generic_crew_is_ignored():
    assert EntityWeights.crew_weight(
        "Crew",
        "Stunts",
    ) == 0.0

    assert EntityWeights.crew_weight(
        "Production",
        "Producer",
    ) == 0.0

    assert EntityWeights.crew_weight(
        "Camera",
        "Grip",
    ) == 0.0


def test_lead_actor_weight():
    assert EntityWeights.actor_weight(0) == 5.0
    assert EntityWeights.actor_weight(1) == 5.0
    assert EntityWeights.actor_weight(4) == 5.0


def test_supporting_actor_weight():
    assert EntityWeights.actor_weight(5) == 2.0
    assert EntityWeights.actor_weight(10) == 2.0
    assert EntityWeights.actor_weight(None) == 2.0


def test_idf_rare_entity_is_more_important():
    rare = EntityWeights.idf(
        total_movies=7000,
        movies_with_entity=2,
    )

    common = EntityWeights.idf(
        total_movies=7000,
        movies_with_entity=1000,
    )

    assert rare > common


def test_idf_basic_value():
    value = EntityWeights.idf(
        total_movies=100,
        movies_with_entity=9,
    )

    assert value == pytest.approx(
        3.3125,
        rel=1e-3,
    )


def test_invalid_idf_arguments():
    with pytest.raises(ValueError):
        EntityWeights.idf(0, 1)

    with pytest.raises(ValueError):
        EntityWeights.idf(100, -1)

    with pytest.raises(ValueError):
        EntityWeights.idf(100, 101)


def test_weighted_connection():
    result = EntityWeights.weighted_connection(
        base_weight=8.0,
        total_movies=7000,
        movies_with_entity=2,
    )

    assert result > 8.0


def test_negative_base_weight():
    with pytest.raises(ValueError):
        EntityWeights.weighted_connection(
            base_weight=-1.0,
            total_movies=7000,
            movies_with_entity=2,
        )