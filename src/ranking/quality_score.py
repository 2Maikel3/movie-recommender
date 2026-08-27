from dataclasses import dataclass


@dataclass(frozen=True)
class RatingParameters:
    """
    Parameters used by the Bayesian weighted rating.

    C = mean rating of the complete catalogue
    m = minimum number of votes required for a movie
        to receive substantial weight from its own rating
    """

    global_mean: float
    min_votes: int


def calculate_global_mean(
    ratings: list[tuple[float, int]],
) -> float:
    """
    Calculate the vote-average mean across the catalogue.

    Each movie contributes equally to the mean.
    """

    if not ratings:
        raise ValueError(
            "ratings cannot be empty."
        )

    values = [
        rating
        for rating, _ in ratings
        if rating is not None
    ]

    if not values:
        raise ValueError(
            "No valid ratings found."
        )

    return sum(values) / len(values)


def calculate_vote_threshold(
    ratings: list[tuple[float, int]],
    percentile: float = 0.90,
) -> int:
    """
    Calculate the minimum vote threshold.

    By default, m is the 90th percentile of vote counts.

    This means that only movies with a relatively large
    number of votes can strongly influence their weighted
    rating.
    """

    if not ratings:
        raise ValueError(
            "ratings cannot be empty."
        )

    if not 0 < percentile < 1:
        raise ValueError(
            "percentile must be between 0 and 1."
        )

    vote_counts = sorted(
        vote_count
        for _, vote_count in ratings
        if vote_count is not None
        and vote_count >= 0
    )

    if not vote_counts:
        raise ValueError(
            "No valid vote counts found."
        )

    index = int(
        percentile
        * (len(vote_counts) - 1)
    )

    return vote_counts[index]


def weighted_rating(
    vote_average: float,
    vote_count: int,
    parameters: RatingParameters,
) -> float:
    """
    Calculate Bayesian weighted rating.

    Formula:

        WR = (v / (v + m)) * R
           + (m / (v + m)) * C

    Where:

        R = movie rating
        v = movie vote count
        m = vote threshold
        C = catalogue mean
    """

    if vote_average is None:
        raise ValueError(
            "vote_average cannot be None."
        )

    if vote_count is None:
        raise ValueError(
            "vote_count cannot be None."
        )

    if vote_count < 0:
        raise ValueError(
            "vote_count cannot be negative."
        )

    if parameters.min_votes < 0:
        raise ValueError(
            "min_votes cannot be negative."
        )

    v = vote_count
    R = vote_average
    m = parameters.min_votes
    C = parameters.global_mean

    if v + m == 0:
        return C

    return (
        (v / (v + m)) * R
        +
        (m / (v + m)) * C
    )

def get_rating_parameters(
    connection,
) -> RatingParameters:
    """
    Calculate the rating parameters directly from SQLite.
    """

    rows = connection.execute(
        """
        SELECT
            vote_average,
            vote_count
        FROM films
        WHERE vote_average IS NOT NULL
          AND vote_count IS NOT NULL
        """
    ).fetchall()

    ratings = [
        (
            float(row[0]),
            int(row[1]),
        )
        for row in rows
    ]

    global_mean = calculate_global_mean(
        ratings
    )

    min_votes = calculate_vote_threshold(
        ratings,
        percentile=0.90,
    )

    return RatingParameters(
        global_mean=global_mean,
        min_votes=min_votes,
    )


def get_weighted_rating(
    connection,
    vote_average: float,
    vote_count: int,
) -> float:
    """
    Calculate the weighted rating using
    the current catalogue statistics.
    """

    parameters = get_rating_parameters(
        connection
    )

    return weighted_rating(
        vote_average=vote_average,
        vote_count=vote_count,
        parameters=parameters,
    )