from src.recommendation.adaptive_recommender import (
    AdaptiveRecommender,
)


def test_adaptive_initialization():
    recommender = AdaptiveRecommender()

    assert recommender is not None
    assert recommender.tfidf is not None
    assert recommender.embeddings is not None


def test_movie_strategy():
    recommender = AdaptiveRecommender()

    assert recommender.MOVIE_STRATEGY == "tfidf"


def test_text_strategy():
    recommender = AdaptiveRecommender()

    assert recommender.TEXT_STRATEGY == "embeddings"


def test_movie_to_movie():
    recommender = AdaptiveRecommender()

    results = recommender.recommend(
        157336,
        top_k=10,
        candidate_k=30,
    )

    assert results
    assert len(results) <= 10

    movie_ids = [
        int(result["tmdb_id"])
        for result in results
    ]

    assert 157336 not in movie_ids

    assert len(movie_ids) == len(
        set(movie_ids)
    )


def test_text_to_movie():
    recommender = AdaptiveRecommender()

    query = "science fiction space survival"

    results = recommender.recommend_from_text(
        query,
        top_k=10,
        candidate_k=30,
    )

    assert results
    assert len(results) <= 10

    movie_ids = [
        int(result["tmdb_id"])
        for result in results
    ]

    assert len(movie_ids) == len(
        set(movie_ids)
    )


def test_invalid_movie_id():
    recommender = AdaptiveRecommender()

    try:
        recommender.recommend(
            0,
            top_k=10,
        )

        assert False, (
            "Invalid movie ID was accepted."
        )

    except ValueError:
        pass


def test_empty_text_query():
    recommender = AdaptiveRecommender()

    try:
        recommender.recommend_from_text(
            "",
            top_k=10,
        )

        assert False, (
            "Empty query was accepted."
        )

    except ValueError:
        pass


def test_invalid_text_query_type():
    recommender = AdaptiveRecommender()

    try:
        recommender.recommend_from_text(
            None,
            top_k=10,
        )

        assert False, (
            "Invalid query type was accepted."
        )

    except TypeError:
        pass