from src.ranking.reranker import Reranker
import pytest

def test_weights_are_normalized():

    reranker = Reranker(
        similarity_weight=3.0,
        quality_weight=1.0,
    )

    assert reranker.similarity_weight == 0.75
    assert reranker.quality_weight == 0.25


def test_invalid_weights():

    try:
        Reranker(
            similarity_weight=0.0,
            quality_weight=0.0,
        )

        assert False

    except ValueError:
        pass


def test_normalize_scores():

    results = [
        {
            "tmdb_id": 1,
            "score": 0.2,
        },
        {
            "tmdb_id": 2,
            "score": 0.6,
        },
        {
            "tmdb_id": 3,
            "score": 1.0,
        },
    ]

    normalized = Reranker._normalize_scores(
        results,
        "score",
    )

    assert normalized[1] == pytest.approx(0.0)
    assert normalized[2] == pytest.approx(0.5)
    assert normalized[3] == pytest.approx(1.0)


def test_reranking():

    results = [
        {
            "tmdb_id": 1,
            "score": 1.0,
        },
        {
            "tmdb_id": 2,
            "score": 0.8,
        },
        {
            "tmdb_id": 3,
            "score": 0.7,
        },
    ]

    quality_scores = {
        1: 5.0,
        2: 10.0,
        3: 9.0,
    }

    reranker = Reranker(
        similarity_weight=0.75,
        quality_weight=0.25,
    )

    ranked = reranker.rank(
        results,
        quality_scores,
        score_key="score",
        top_k=3,
    )

    assert len(ranked) == 3

    assert all(
        "rerank_score" in result
        for result in ranked
    )

    assert all(
        "similarity_score" in result
        for result in ranked
    )

    assert all(
        "quality_score" in result
        for result in ranked
    )


def test_top_k():

    results = [
        {
            "tmdb_id": 1,
            "score": 1.0,
        },
        {
            "tmdb_id": 2,
            "score": 0.8,
        },
        {
            "tmdb_id": 3,
            "score": 0.7,
        },
    ]

    reranker = Reranker()

    ranked = reranker.rank(
        results,
        {},
        top_k=2,
    )

    assert len(ranked) == 2