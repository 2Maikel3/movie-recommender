"""TF-IDF recommender trained on the fixture catalogue."""

import pytest

from src.recommendation.content_based import ContentBasedRecommender


@pytest.fixture(scope="module")
def recommender(fixture_movies_path):
    return ContentBasedRecommender(details_path=fixture_movies_path)


def test_sequel_is_the_closest_movie(recommender):
    results = recommender.recommend(101, top_k=3)

    assert results[0]["tmdb_id"] == 102


def test_source_movie_is_not_recommended(recommender):
    results = recommender.recommend(103, top_k=9)

    assert 103 not in {result["tmdb_id"] for result in results}


def test_cyberpunk_movies_are_neighbours(recommender):
    assert recommender.recommend(103, top_k=1)[0]["tmdb_id"] == 104


def test_text_query(recommender):
    results = recommender.recommend_from_text(
        "android detective in a dystopian city", top_k=2
    )

    assert {result["tmdb_id"] for result in results} == {103, 104}


def test_unknown_movie_is_rejected(recommender):
    with pytest.raises(ValueError):
        recommender.recommend(999_999)


def test_empty_query_is_rejected(recommender):
    with pytest.raises(ValueError):
        recommender.recommend_from_text("  ")
