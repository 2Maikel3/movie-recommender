from src.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k,
    evaluate,
)


def movie(movie_id: int) -> dict:
    return {
        "tmdb_id": movie_id,
    }


def main() -> None:

    print("=" * 70)
    print("RANKING METRICS TEST")
    print("=" * 70)

    results = [
        movie(1),
        movie(2),
        movie(3),
        movie(4),
        movie(5),
    ]

    expected = {
        1,
        3,
        7,
    }

    # --------------------------------------------------------
    # PRECISION
    # --------------------------------------------------------

    precision = precision_at_k(
        results,
        expected,
        k=5,
    )

    print()
    print(
        f"Precision@5 = {precision:.4f}"
    )

    assert precision == 2 / 5

    # --------------------------------------------------------
    # RECALL
    # --------------------------------------------------------

    recall = recall_at_k(
        results,
        expected,
        k=5,
    )

    print(
        f"Recall@5    = {recall:.4f}"
    )

    assert recall == 2 / 3

    # --------------------------------------------------------
    # MRR
    # --------------------------------------------------------

    mrr = reciprocal_rank(
        results,
        expected,
    )

    print(
        f"MRR         = {mrr:.4f}"
    )

    assert mrr == 1.0

    # --------------------------------------------------------
    # NDCG
    # --------------------------------------------------------

    ndcg = ndcg_at_k(
        results,
        expected,
        k=5,
    )

    print(
        f"NDCG@5      = {ndcg:.4f}"
    )

    assert 0.0 < ndcg <= 1.0

    # --------------------------------------------------------
    # PERFECT RANKING
    # --------------------------------------------------------

    perfect_results = [
        movie(1),
        movie(3),
        movie(7),
        movie(8),
        movie(9),
    ]

    perfect_ndcg = ndcg_at_k(
        perfect_results,
        expected,
        k=5,
    )

    print(
        f"Perfect NDCG@5 = "
        f"{perfect_ndcg:.4f}"
    )

    assert perfect_ndcg == 1.0

    # --------------------------------------------------------
    # NO RELEVANT RESULTS
    # --------------------------------------------------------

    irrelevant = [
        movie(20),
        movie(21),
        movie(22),
    ]

    assert precision_at_k(
        irrelevant,
        expected,
        5,
    ) == 0.0

    assert recall_at_k(
        irrelevant,
        expected,
        5,
    ) == 0.0

    assert reciprocal_rank(
        irrelevant,
        expected,
    ) == 0.0

    assert ndcg_at_k(
        irrelevant,
        expected,
        5,
    ) == 0.0

    print()
    print(
        "EMPTY / IRRELEVANT CASES → "
        "correctly handled"
    )

    # --------------------------------------------------------
    # EVALUATE
    # --------------------------------------------------------

    metrics = evaluate(
        results,
        expected,
        k=5,
    )

    assert set(metrics) == {
        "precision",
        "recall",
        "mrr",
        "ndcg",
    }

    print()
    print("EVALUATE() → correctly handled")

    print()
    print("=" * 70)
    print("ALL METRIC TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()