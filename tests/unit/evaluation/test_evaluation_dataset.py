from src.evaluation.evaluation_dataset import (
    get_movie_cases,
    get_text_cases,
    get_all_cases,
    validate_dataset,
)


def main() -> None:

    print("=" * 70)
    print("EVALUATION DATASET TEST")
    print("=" * 70)

    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    validate_dataset()

    print()
    print(
        "Dataset structure → correctly validated"
    )

    # --------------------------------------------------------
    # MOVIE CASES
    # --------------------------------------------------------

    movie_cases = get_movie_cases()

    print()
    print(
        f"Movie → Movie cases: {len(movie_cases)}"
    )

    assert len(movie_cases) == 4

    for case in movie_cases:

        assert case.query_type == "movie"
        assert case.query
        assert case.expected

    # --------------------------------------------------------
    # TEXT CASES
    # --------------------------------------------------------

    text_cases = get_text_cases()

    print(
        f"Text → Movie cases:  {len(text_cases)}"
    )

    assert len(text_cases) == 5

    for case in text_cases:

        assert case.query_type == "text"
        assert case.query
        assert case.expected

    # --------------------------------------------------------
    # COMPLETE DATASET
    # --------------------------------------------------------

    all_cases = get_all_cases()

    print(
        f"Total cases:         {len(all_cases)}"
    )

    assert len(all_cases) == 9

    # --------------------------------------------------------
    # QUERY TYPE DISTRIBUTION
    # --------------------------------------------------------

    movie_count = sum(
        case.query_type == "movie"
        for case in all_cases
    )

    text_count = sum(
        case.query_type == "text"
        for case in all_cases
    )

    assert movie_count == 4
    assert text_count == 5

    print()
    print(
        "Query type distribution → correct"
    )

    # --------------------------------------------------------
    # EXPECTED LABELS
    # --------------------------------------------------------

    total_expected = sum(
        len(case.expected)
        for case in all_cases
    )

    assert total_expected > 0

    print(
        f"Expected labels:      {total_expected}"
    )

    print()
    print("=" * 70)
    print("ALL EVALUATION DATASET TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()