from dataclasses import dataclass


@dataclass(frozen=True)
class RankingWeights:
    """
    Weights used by the basic ranking model.

    The weights should sum to 1.0.
    """

    lexical: float = 0.50
    quality: float = 0.35
    popularity: float = 0.15

    def __post_init__(self):
        total = (
            self.lexical
            + self.quality
            + self.popularity
        )

        if abs(total - 1.0) > 1e-6:
            raise ValueError(
                "Ranking weights must sum to 1.0."
            )

        if any(
            weight < 0
            for weight in (
                self.lexical,
                self.quality,
                self.popularity,
            )
        ):
            raise ValueError(
                "Ranking weights cannot be negative."
            )


@dataclass
class RankedResult:
    """
    Movie result with ranking signals.
    """

    tmdb_id: int
    title: str

    release_year: int | None
    runtime_minutes: int | None

    vote_average: float
    vote_count: int
    popularity: float

    lexical_score: float
    quality_score: float
    popularity_score: float

    final_score: float


def min_max_normalize(
    values: list[float],
) -> list[float]:
    """
    Normalize values to [0, 1].
    """

    if not values:
        return []

    minimum = min(values)
    maximum = max(values)

    if maximum == minimum:
        return [1.0 for _ in values]

    return [
        (value - minimum)
        / (maximum - minimum)
        for value in values
    ]


def normalize_lexical_scores(
    scores: list[float],
) -> list[float]:
    """
    Normalize BM25 scores.

    SQLite FTS5 BM25 returns lower values for
    more relevant matches.

    Therefore we invert the normalized value so
    that higher = better.
    """

    if not scores:
        return []

    normalized = min_max_normalize(
        scores
    )

    return [
        1.0 - value
        for value in normalized
    ]


def calculate_popularity_scores(
    popularity_values: list[float],
) -> list[float]:
    """
    Normalize TMDB popularity values to [0, 1].
    """

    return min_max_normalize(
        popularity_values
    )


def calculate_final_scores(
    lexical_scores: list[float],
    quality_scores: list[float],
    popularity_values: list[float],
    weights: RankingWeights,
) -> list[float]:
    """
    Calculate the weighted final ranking score.
    """

    if not (
        len(lexical_scores)
        == len(quality_scores)
        == len(popularity_values)
    ):
        raise ValueError(
            "All score lists must have the same length."
        )

    if not lexical_scores:
        return []

    lexical = normalize_lexical_scores(
        lexical_scores
    )

    quality = min_max_normalize(
        quality_scores
    )

    popularity = calculate_popularity_scores(
        popularity_values
    )

    return [
        (
            weights.lexical * lexical_score
            +
            weights.quality * quality_score
            +
            weights.popularity * popularity_score
        )
        for lexical_score, quality_score, popularity_score
        in zip(
            lexical,
            quality,
            popularity,
        )
    ]


def rank_results(
    results,
    weights: RankingWeights | None = None,
) -> list[RankedResult]:
    """
    Rank search-engine results using:

        lexical relevance
        + quality
        + popularity

    The input results are expected to contain:

        tmdb_id
        title
        release_year
        runtime_minutes
        vote_average
        vote_count
        popularity
        lexical_score
        quality_score
    """

    if weights is None:
        weights = RankingWeights()

    if not results:
        return []

    lexical_scores = [
        result.lexical_score
        for result in results
    ]

    quality_scores = [
        result.quality_score
        for result in results
    ]

    popularity_values = [
        result.popularity
        for result in results
    ]

    final_scores = calculate_final_scores(
        lexical_scores=lexical_scores,
        quality_scores=quality_scores,
        popularity_values=popularity_values,
        weights=weights,
    )

    popularity_scores = (
        calculate_popularity_scores(
            popularity_values
        )
    )

    ranked = []

    for result, popularity_score, final_score in zip(
        results,
        popularity_scores,
        final_scores,
    ):

        ranked.append(
            RankedResult(
                tmdb_id=result.tmdb_id,
                title=result.title,
                release_year=result.release_year,
                runtime_minutes=result.runtime_minutes,
                vote_average=result.vote_average,
                vote_count=result.vote_count,
                popularity=result.popularity,
                lexical_score=result.lexical_score,
                quality_score=result.quality_score,
                popularity_score=popularity_score,
                final_score=final_score,
            )
        )

    ranked.sort(
        key=lambda result: (
            result.final_score,
            result.quality_score,
            result.vote_count,
        ),
        reverse=True,
    )

    return ranked