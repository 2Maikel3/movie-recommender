from dataclasses import dataclass


@dataclass(frozen=True)
class EvaluationCase:
    """
    One recommendation evaluation case.
    """

    name: str
    query_type: str
    query: str
    expected: frozenset[int]


# ============================================================
# MOVIE → MOVIE CASES
# ============================================================

MOVIE_CASES = (
    EvaluationCase(
        name="Interstellar",
        query_type="movie",
        query="157336",
        expected=frozenset({
            274870,    # Passengers
            49047,     # Gravity
            62,        # 2001: A Space Odyssey
            286217,    # The Martian
            687163,    # Project Hail Mary
        }),
    ),

    EvaluationCase(
        name="The Dark Knight",
        query_type="movie",
        query="155",
        expected=frozenset({
            49026,     # The Dark Knight Rises
            272,       # Batman Begins
            77,        # Memento
            75780,     # Jack Reacher
        }),
    ),

    EvaluationCase(
        name="The Godfather",
        query_type="movie",
        query="238",
        expected=frozenset({
            240,       # The Godfather Part II
            242,       # The Godfather Part III
            769,       # GoodFellas
            592,       # The Conversation
            28,        # Apocalypse Now
        }),
    ),

    EvaluationCase(
        name="Spider-Man: Into the Spider-Verse",
        query_type="movie",
        query="324857",
        expected=frozenset({
            911916,    # Beyond the Spider-Verse
            569094,    # Across the Spider-Verse
            557,       # Spider-Man
            558,       # Spider-Man 2
            315635,    # Spider-Man: Homecoming
        }),
    ),
)


# ============================================================
# TEXT → MOVIE CASES
# ============================================================

TEXT_CASES = (
    EvaluationCase(
        name="Science fiction space survival",
        query_type="text",
        query="science fiction space survival",
        expected=frozenset({
            49047,     # Gravity
            157336,    # Interstellar
            286217,    # The Martian
            62,        # 2001: A Space Odyssey
            760873,    # The Colony
        }),
    ),

    EvaluationCase(
        name="Psychological thriller",
        query_type="text",
        query="psychological thriller",
        expected=frozenset({
            10664,
            18912,
            1359,
            8329,
        }),
    ),

    EvaluationCase(
        name="Romantic comedy",
        query_type="text",
        query="romantic comedy",
        expected=frozenset({
            1824,
            11686,
        }),
    ),

    EvaluationCase(
        name="War movie",
        query_type="text",
        query="war movie",
        expected=frozenset({
            228150,
            11202,
        }),
    ),

    EvaluationCase(
        name="Animated fantasy adventure",
        query_type="text",
        query="animated fantasy adventure",
        expected=frozenset({
            38757,
            647,
            330457,
        }),
    ),
)


# ============================================================
# COMPLETE DATASET
# ============================================================

EVALUATION_CASES = (
    MOVIE_CASES
    + TEXT_CASES
)


# ============================================================
# HELPERS
# ============================================================

def get_movie_cases() -> tuple[EvaluationCase, ...]:
    """
    Return all movie → movie evaluation cases.
    """

    return MOVIE_CASES


def get_text_cases() -> tuple[EvaluationCase, ...]:
    """
    Return all text → movie evaluation cases.
    """

    return TEXT_CASES


def get_all_cases() -> tuple[EvaluationCase, ...]:
    """
    Return the complete evaluation dataset.
    """

    return EVALUATION_CASES


def validate_dataset() -> None:
    """
    Validate the evaluation dataset.

    Raises ValueError if the dataset contains
    malformed or duplicated cases.
    """

    if not EVALUATION_CASES:
        raise ValueError(
            "Evaluation dataset is empty."
        )

    names = [
        case.name
        for case in EVALUATION_CASES
    ]

    if len(names) != len(set(names)):
        raise ValueError(
            "Duplicate evaluation case names."
        )

    for case in EVALUATION_CASES:

        if case.query_type not in {
            "movie",
            "text",
        }:
            raise ValueError(
                f"Invalid query type: "
                f"{case.query_type}"
            )

        if not case.query.strip():
            raise ValueError(
                f"Empty query: {case.name}"
            )

        if not case.expected:
            raise ValueError(
                f"No expected results: "
                f"{case.name}"
            )

        if any(
            movie_id <= 0
            for movie_id in case.expected
        ):
            raise ValueError(
                f"Invalid TMDB ID in: "
                f"{case.name}"
            )


def print_dataset_summary() -> None:
    """
    Print a compact summary of the dataset.
    """

    movie_cases = get_movie_cases()
    text_cases = get_text_cases()

    print("=" * 70)
    print("EVALUATION DATASET")
    print("=" * 70)

    print()
    print(
        f"Movie → Movie cases: {len(movie_cases)}"
    )

    print(
        f"Text → Movie cases:  {len(text_cases)}"
    )

    print(
        f"Total cases:         "
        f"{len(EVALUATION_CASES)}"
    )

    print()
    print(
        f"Expected movie labels: "
        f"{sum(len(case.expected) for case in movie_cases)}"
    )

    print(
        f"Expected text labels:  "
        f"{sum(len(case.expected) for case in text_cases)}"
    )


if __name__ == "__main__":

    validate_dataset()

    print_dataset_summary()

    print()
    print("Dataset validation: PASSED")