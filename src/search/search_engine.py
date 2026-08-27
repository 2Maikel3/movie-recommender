import sqlite3
from dataclasses import dataclass
from typing import Optional

from src.search.filters import (
    MovieFilters,
    build_filter_query,
)

from src.ranking.quality_score import (
    get_rating_parameters,
    weighted_rating,
)
from src.ranking.ranker import rank_results

@dataclass
class SearchResult:

    tmdb_id: int
    title: str

    release_year: Optional[int]
    runtime_minutes: Optional[int]

    vote_average: float
    vote_count: int
    popularity: float

    lexical_score: float
    quality_score: float


def search_movies(
    connection: sqlite3.Connection,
    query: str,
    filters: Optional[MovieFilters] = None,
    limit: int = 20,
) -> list[SearchResult]:
    """
    Search movies using FTS5 and hard filters.

    Returns both lexical relevance and quality score.

    The two scores are intentionally kept separate.
    """

    if not query or not query.strip():

        raise ValueError(
            "Search query cannot be empty."
        )

    if limit <= 0:

        raise ValueError(
            "limit must be greater than zero."
        )

    if filters is None:

        filters = MovieFilters()

    filter_sql, filter_parameters = (
        build_filter_query(filters)
    )

    if "WHERE" in filter_sql:

        filter_where = (
            filter_sql.split(
                "WHERE",
                1,
            )[1]
        )

        filter_where = filter_where.rsplit(
            "ORDER BY",
            1,
        )[0].strip()

    else:

        filter_where = "1 = 1"

    sql = f"""
        SELECT
            f.tmdb_id,
            f.title_en,
            f.release_year,
            f.runtime_minutes,
            f.vote_average,
            f.vote_count,
            f.popularity,

            bm25(
                film_search_fts
            ) AS lexical_score

        FROM film_search_fts

        JOIN films f
            ON f.tmdb_id = film_search_fts.rowid

        WHERE film_search_fts MATCH ?
          AND (
              {filter_where}
          )

        ORDER BY lexical_score

        LIMIT ?
    """

    parameters = [
        query,
        *filter_parameters,
        limit,
    ]

    connection.row_factory = sqlite3.Row

    rows = connection.execute(
        sql,
        parameters,
    ).fetchall()

    rating_parameters = (
        get_rating_parameters(
            connection
        )
    )

    results = []

    for row in rows:

        quality = weighted_rating(
            vote_average=row[
                "vote_average"
            ],
            vote_count=row[
                "vote_count"
            ],
            parameters=rating_parameters,
        )

        results.append(
            SearchResult(
                tmdb_id=row["tmdb_id"],
                title=(
                    row["title_en"]
                    or "Unknown title"
                ),
                release_year=row[
                    "release_year"
                ],
                runtime_minutes=row[
                    "runtime_minutes"
                ],
                vote_average=row[
                    "vote_average"
                ],
                vote_count=row[
                    "vote_count"
                ],
                popularity=row[
                    "popularity"
                ],
                lexical_score=row[
                    "lexical_score"
                ],
                quality_score=quality,
            )
        )

    return rank_results(
        results
    )