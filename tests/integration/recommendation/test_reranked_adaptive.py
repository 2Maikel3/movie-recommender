from src.recommendation.reranked_adaptive_recommender import (
    RerankedAdaptiveRecommender,
)


def test_initialization():

    recommender = RerankedAdaptiveRecommender()

    assert recommender is not None
    assert recommender.tfidf is not None
    assert recommender.embeddings is not None
    assert recommender.reranker is not None


def test_reranking_weights():

    recommender = RerankedAdaptiveRecommender()

    assert (
        recommender.SIMILARITY_WEIGHT
        == 0.75
    )

    assert (
        recommender.QUALITY_WEIGHT
        == 0.25
    )


def test_movie_to_movie():

    recommender = RerankedAdaptiveRecommender()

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

    assert all(
        "rerank_score" in result
        for result in results
    )

    assert all(
        "similarity_score" in result
        for result in results
    )

    assert all(
        "quality_score" in result
        for result in results
    )


def test_text_to_movie():

    recommender = RerankedAdaptiveRecommender()

    results = recommender.recommend_from_text(
        "science fiction space survival",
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

    assert all(
        "rerank_score" in result
        for result in results
    )


def test_invalid_movie_id():

    recommender = RerankedAdaptiveRecommender()

    try:

        recommender.recommend(
            0,
            top_k=10,
        )

        assert False

    except ValueError:
        pass


def test_empty_query():

    recommender = RerankedAdaptiveRecommender()

    try:

        recommender.recommend_from_text(
            "",
            top_k=10,
        )

        assert False

    except ValueError:
        pass


def test_invalid_query_type():

    recommender = RerankedAdaptiveRecommender()

    try:

        recommender.recommend_from_text(
            None,
            top_k=10,
        )

        assert False

    except TypeError:
        pass