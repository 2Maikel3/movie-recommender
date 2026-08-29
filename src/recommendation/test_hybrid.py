from src.recommendation.hybrid_recommender import (
    HybridRecommender,
)


def print_results(
    name: str,
    results: list[dict],
) -> None:

    print()
    print(
        f"{name}"
    )
    print(
        "-" * 70
    )

    for rank, result in enumerate(
        results[:10],
        start=1,
    ):

        print(
            f"{rank:2d}. "
            f"{result['tmdb_id']:7d}  "
            f"{result.get('title', 'Unknown')[:45]:45s} "
            f"{result.get('similarity', 0.0):.4f}"
        )

def test_hybrid_recommendations(
    recommender: HybridRecommender,
) -> None:

    print()
    print("=" * 70)
    print("HYBRID MOVIE → MOVIE")
    print("=" * 70)

    results = recommender.recommend(
        157336,
        top_k=10,
        candidate_k=30,
    )

    for rank, result in enumerate(
        results,
        start=1,
    ):
        print(
            f"{rank:2d}. "
            f"{result['tmdb_id']:7d} "
            f"hybrid="
            f"{result['hybrid_score']:.6f}"
        )

    assert len(results) == 10

    assert all(
        result["tmdb_id"] != 157336
        for result in results
    )


def test_hybrid_text(
    recommender: HybridRecommender,
) -> None:

    print()
    print("=" * 70)
    print("HYBRID TEXT → MOVIE")
    print("=" * 70)

    results = (
        recommender.recommend_from_text(
            "science fiction space survival",
            top_k=10,
            candidate_k=30,
        )
    )

    for rank, result in enumerate(
        results,
        start=1,
    ):
        print(
            f"{rank:2d}. "
            f"{result['tmdb_id']:7d} "
            f"hybrid="
            f"{result['hybrid_score']:.6f}"
        )

    assert len(results) == 10

def main() -> None:

    print("=" * 70)
    print("HYBRID RETRIEVAL TEST")
    print("=" * 70)

    recommender = (
        HybridRecommender()
    )

    # --------------------------------------------------------
    # MOVIE → MOVIE
    # --------------------------------------------------------

    tmdb_id = 157336

    tfidf_results = (
        recommender.get_tfidf_candidates(
            tmdb_id,
            top_k=10,
        )
    )

    embedding_results = (
        recommender.get_embedding_candidates(
            tmdb_id,
            top_k=10,
        )
    )

    print_results(
        "TF-IDF — INTERSTELLAR",
        tfidf_results,
    )

    print_results(
        "EMBEDDINGS — INTERSTELLAR",
        embedding_results,
    )

    # --------------------------------------------------------
    # TEXT → MOVIE
    # --------------------------------------------------------

    query = (
        "science fiction space survival"
    )

    tfidf_text_results = (
        recommender.get_tfidf_text_candidates(
            query,
            top_k=10,
        )
    )

    embedding_text_results = (
        recommender.get_embedding_text_candidates(
            query,
            top_k=10,
        )
    )

    print_results(
        "TF-IDF — TEXT",
        tfidf_text_results,
    )

    print_results(
        "EMBEDDINGS — TEXT",
        embedding_text_results,
    )

    test_hybrid_recommendations(
    recommender
    )

    test_hybrid_text(
        recommender
    )
    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    assert len(tfidf_results) > 0
    assert len(embedding_results) > 0

    assert len(tfidf_text_results) > 0
    assert len(embedding_text_results) > 0

    assert all(
        result["tmdb_id"] != tmdb_id
        for result in embedding_results
    )

    print()
    print("=" * 70)
    print("ALL HYBRID RETRIEVAL TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()