from src.recommendation.hybrid_ranker import (
    HybridRanker,
)


def main() -> None:

    print("=" * 70)
    print("HYBRID RANKER TEST")
    print("=" * 70)

    ranker = HybridRanker(
        rrf_k=60
    )

    tfidf = [
        {"tmdb_id": 1, "similarity": 0.90},
        {"tmdb_id": 2, "similarity": 0.80},
        {"tmdb_id": 3, "similarity": 0.70},
    ]

    embeddings = [
        {"tmdb_id": 3, "similarity": 0.90},
        {"tmdb_id": 1, "similarity": 0.80},
        {"tmdb_id": 4, "similarity": 0.70},
    ]

    results = ranker.rank(
        tfidf,
        embeddings,
        top_k=4,
    )

    print()
    print("FUSED RESULTS")
    print("-" * 70)

    for rank, result in enumerate(
        results,
        start=1,
    ):

        print(
            f"{rank}. "
            f"Movie {result['tmdb_id']} "
            f"hybrid={result['hybrid_score']:.6f}"
        )

    # Movie 1 and Movie 3 both appear
    # near the top of both systems.
    assert results[0]["tmdb_id"] in {
        1,
        3,
    }

    # Movie 4 appears only once and should
    # receive a lower fusion score.
    movie4 = next(
        result
        for result in results
        if result["tmdb_id"] == 4
    )

    assert (
        movie4["hybrid_score"]
        <
        results[0]["hybrid_score"]
    )

    # Empty input
    assert ranker.rank(
        [],
        [],
        top_k=10,
    ) == []

    # Invalid top_k
    assert ranker.rank(
        [tfidf], [],
        top_k=0,
    ) == []

    print()
    print("=" * 70)
    print("ALL HYBRID RANKER TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()