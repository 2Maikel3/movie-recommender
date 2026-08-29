from math import log2


def _relevant_ids(
    results: list[dict],
    expected: set[int],
    k: int,
) -> list[int]:
    """
    Return the TMDB IDs from the top-k results.
    """

    return [
        int(result["tmdb_id"])
        for result in results[:k]
    ]


def precision_at_k(
    results: list[dict],
    expected: set[int],
    k: int = 5,
) -> float:
    """
    Precision@K.

    Measures the proportion of the top-k recommendations
    that are relevant.
    """

    if k <= 0:
        return 0.0

    if not results:
        return 0.0

    top_k = _relevant_ids(
        results,
        expected,
        k,
    )

    if not top_k:
        return 0.0

    hits = sum(
        movie_id in expected
        for movie_id in top_k
    )

    return hits / k


def recall_at_k(
    results: list[dict],
    expected: set[int],
    k: int = 5,
) -> float:
    """
    Recall@K.

    Measures how much of the known relevant set
    was retrieved in the top-k recommendations.
    """

    if not expected:
        return 0.0

    if k <= 0:
        return 0.0

    top_k = _relevant_ids(
        results,
        expected,
        k,
    )

    hits = sum(
        movie_id in expected
        for movie_id in top_k
    )

    return hits / len(expected)


def reciprocal_rank(
    results: list[dict],
    expected: set[int],
) -> float:
    """
    Reciprocal Rank.

    Returns 1/rank for the first relevant result.
    Returns 0 if no relevant result exists.
    """

    for rank, result in enumerate(
        results,
        start=1,
    ):

        movie_id = int(
            result["tmdb_id"]
        )

        if movie_id in expected:
            return 1.0 / rank

    return 0.0


def mean_reciprocal_rank(
    result_sets: list[list[dict]],
    expected_sets: list[set[int]],
) -> float:
    """
    Mean Reciprocal Rank across multiple queries.
    """

    if not result_sets:
        return 0.0

    if len(result_sets) != len(
        expected_sets
    ):
        raise ValueError(
            "result_sets and expected_sets "
            "must have the same length."
        )

    scores = [
        reciprocal_rank(
            results,
            expected,
        )
        for results, expected
        in zip(
            result_sets,
            expected_sets,
        )
    ]

    return sum(scores) / len(scores)


def dcg_at_k(
    results: list[dict],
    expected: set[int],
    k: int = 5,
) -> float:
    """
    Discounted Cumulative Gain@K.

    Binary relevance:
        relevant = 1
        irrelevant = 0
    """

    if k <= 0:
        return 0.0

    score = 0.0

    for rank, result in enumerate(
        results[:k],
        start=1,
    ):

        movie_id = int(
            result["tmdb_id"]
        )

        if movie_id in expected:

            score += (
                1.0
                / log2(rank + 1)
            )

    return score


def ndcg_at_k(
    results: list[dict],
    expected: set[int],
    k: int = 5,
) -> float:
    """
    Normalized Discounted Cumulative Gain@K.

    Measures ranking quality while giving more weight
    to relevant movies appearing near the top.
    """

    if k <= 0:
        return 0.0

    if not expected:
        return 0.0

    actual_dcg = dcg_at_k(
        results,
        expected,
        k,
    )

    ideal_hits = min(
        len(expected),
        k,
    )

    ideal_dcg = sum(
        1.0 / log2(rank + 1)
        for rank in range(
            1,
            ideal_hits + 1,
        )
    )

    if ideal_dcg == 0:
        return 0.0

    return actual_dcg / ideal_dcg


def evaluate(
    results: list[dict],
    expected: set[int],
    k: int = 5,
) -> dict[str, float]:
    """
    Compute the main ranking metrics for one query.
    """

    return {
        "precision": precision_at_k(
            results,
            expected,
            k,
        ),
        "recall": recall_at_k(
            results,
            expected,
            k,
        ),
        "mrr": reciprocal_rank(
            results,
            expected,
        ),
        "ndcg": ndcg_at_k(
            results,
            expected,
            k,
        ),
    }