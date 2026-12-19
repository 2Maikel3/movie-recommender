import pytest

from src.graph.connection_scorer import ConnectionScorer


@pytest.fixture
def scorer():
    return ConnectionScorer(total_movies=7000)


def test_director_is_stronger_than_genre(scorer):
    director = scorer.score_entity(
        "director",
        movies_with_entity=5,
    )

    genre = scorer.score_entity(
        "genre",
        movies_with_entity=5,
    )

    assert director > genre


def test_rare_entity_is_stronger_than_common_entity(scorer):
    rare_director = scorer.score_entity(
        "director",
        movies_with_entity=2,
    )

    common_director = scorer.score_entity(
        "director",
        movies_with_entity=500,
    )

    assert rare_director > common_director


def test_lead_actor_stronger_than_supporting_actor(scorer):
    lead = scorer.score_entity(
        "actor",
        movies_with_entity=20,
        cast_order=0,
    )

    supporting = scorer.score_entity(
        "actor",
        movies_with_entity=20,
        cast_order=10,
    )

    assert lead > supporting


def test_generic_unknown_entity_is_rejected(scorer):
    with pytest.raises(ValueError):
        scorer.score_entity(
            "producer",
            movies_with_entity=10,
        )


def test_movie_pair_score(scorer):
    result = scorer.score_movie_pair(
        [
            {
                "type": "director",
                "movies_with_entity": 5,
            },
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 0,
            },
            {
                "type": "genre",
                "movies_with_entity": 500,
            },
        ]
    )

    assert result["connection_score"] > 0

    assert "director" in result["contributions"]
    assert "actor" in result["contributions"]
    assert "genre" in result["contributions"]


def test_ignored_entities_do_not_contribute(scorer):
    # We deliberately test the underlying weight policy:
    # unsupported generic crew must contribute zero.
    from src.graph.entity_weights import EntityWeights

    assert EntityWeights.crew_weight(
        "Production",
        "Producer",
    ) == 0.0


def test_director_dominates_common_entities(scorer):
    director = scorer.score_entity(
        "director",
        movies_with_entity=10,
    )

    genre = scorer.score_entity(
        "genre",
        movies_with_entity=1000,
    )

    country = scorer.score_entity(
        "country",
        movies_with_entity=1000,
    )

    assert director > genre
    assert director > country


def test_score_increases_with_more_shared_entities(scorer):
    one_entity = scorer.score_movie_pair(
        [
            {
                "type": "genre",
                "movies_with_entity": 100,
            }
        ]
    )

    two_entities = scorer.score_movie_pair(
        [
            {
                "type": "genre",
                "movies_with_entity": 100,
            },
            {
                "type": "keyword",
                "movies_with_entity": 20,
            },
        ]
    )

    assert (
        two_entities["connection_score"]
        > one_entity["connection_score"]
    )


def test_exact_same_entity_rarity_is_used(scorer):
    rare = scorer.score_entity(
        "keyword",
        movies_with_entity=2,
    )

    common = scorer.score_entity(
        "keyword",
        movies_with_entity=1000,
    )

    assert rare > common

def test_multiple_actors_use_diminishing_returns(scorer):
    result = scorer.score_movie_pair(
        [
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 0,
            },
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 1,
            },
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 2,
            },
        ]
    )

    naive = sum(
        scorer.score_entity(
            "actor",
            movies_with_entity=20,
            cast_order=0,
        )
        for _ in range(3)
    )

    assert result["connection_score"] < naive


def test_single_actor_keeps_full_contribution(scorer):
    single = scorer.score_entity(
        "actor",
        movies_with_entity=20,
        cast_order=0,
    )

    result = scorer.score_movie_pair(
        [
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 0,
            }
        ]
    )

    assert result["connection_score"] == pytest.approx(
        single
    )


def test_contributions_are_aggregated_by_type(scorer):
    result = scorer.score_movie_pair(
        [
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 0,
            },
            {
                "type": "actor",
                "movies_with_entity": 20,
                "cast_order": 1,
            },
            {
                "type": "genre",
                "movies_with_entity": 100,
            },
            {
                "type": "genre",
                "movies_with_entity": 200,
            },
        ]
    )

    assert set(
        result["contributions"].keys()
    ) == {
        "actor",
        "genre",
    }