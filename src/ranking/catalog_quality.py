from src.ranking.quality_score import get_weighted_rating


def get_movie_quality_scores(
    connection,
    movie_ids: list[int],
) -> dict[int, float]:
    """
    Calculate Bayesian weighted quality scores for a set
    of TMDB movie IDs.
    """

    if not movie_ids:
        return {}

    unique_ids = list(
        dict.fromkeys(
            int(movie_id)
            for movie_id in movie_ids
        )
    )

    placeholders = ", ".join(
        "?" for _ in unique_ids
    )

    rows = connection.execute(
        f"""
        SELECT
            tmdb_id,
            vote_average,
            vote_count
        FROM films
        WHERE tmdb_id IN ({placeholders})
        """,
        unique_ids,
    ).fetchall()

    quality_scores = {}

    for row in rows:
        tmdb_id = int(row["tmdb_id"])
        vote_average = row["vote_average"]
        vote_count = row["vote_count"]

        if vote_average is None or vote_count is None:
            continue

        quality_scores[tmdb_id] = get_weighted_rating(
            connection,
            vote_average,
            vote_count,
        )

    return quality_scores