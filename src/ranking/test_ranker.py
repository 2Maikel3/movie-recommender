from src.ranking.ranker import (
    RankingWeights,
    calculate_final_scores,
    min_max_normalize,
    normalize_lexical_scores,
)


def test_min_max_normalization():

    values = [
        10.0,
        20.0,
        30.0,
    ]

    normalized = min_max_normalize(
        values
    )

    assert normalized == [
        0.0,
        0.5,
        1.0,
    ]

    print(
        "MIN-MAX NORMALIZATION"
    )

    print(
        values,
        "→",
        normalized,
    )


def test_bm25_normalization():

    # BM25: lower = better

    scores = [
        -10.0,
        -7.0,
        -3.0,
    ]

    normalized = normalize_lexical_scores(
        scores
    )

    assert normalized[0] == 1.0
    assert normalized[-1] == 0.0

    print()
    print(
        "BM25 NORMALIZATION"
    )

    print(
        scores,
        "→",
        normalized,
    )


def test_weights():

    weights = RankingWeights()

    assert (
        weights.lexical
        + weights.quality
        + weights.popularity
        == 1.0
    )

    print()
    print(
        "DEFAULT WEIGHTS"
    )

    print(
        "Lexical:",
        weights.lexical,
    )

    print(
        "Quality:",
        weights.quality,
    )

    print(
        "Popularity:",
        weights.popularity,
    )


def test_final_score():

    weights = RankingWeights(
        lexical=0.5,
        quality=0.3,
        popularity=0.2,
    )

    scores = calculate_final_scores(
        lexical_scores=[
            -10.0,
            -5.0,
        ],
        quality_scores=[
            8.0,
            6.0,
        ],
        popularity_values=[
            100.0,
            50.0,
        ],
        weights=weights,
    )

    assert len(scores) == 2

    assert scores[0] > scores[1]

    print()
    print(
        "FINAL SCORE"
    )

    print(
        "Movie 1:",
        f"{scores[0]:.4f}",
    )

    print(
        "Movie 2:",
        f"{scores[1]:.4f}",
    )


def test_invalid_weights():

    try:

        RankingWeights(
            lexical=0.5,
            quality=0.5,
            popularity=0.5,
        )

        raise AssertionError(
            "Invalid weights were accepted."
        )

    except ValueError:

        print()
        print(
            "INVALID WEIGHTS → correctly rejected"
        )


def test_empty_scores():

    result = calculate_final_scores(
        lexical_scores=[],
        quality_scores=[],
        popularity_values=[],
        weights=RankingWeights(),
    )

    assert result == []

    print()
    print(
        "EMPTY INPUT → correctly handled"
    )


def main():

    print("=" * 60)
    print("RANKER TEST")
    print("=" * 60)

    test_min_max_normalization()

    test_bm25_normalization()

    test_weights()

    test_final_score()

    test_invalid_weights()

    test_empty_scores()

    print()
    print("=" * 60)
    print("ALL RANKER TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()