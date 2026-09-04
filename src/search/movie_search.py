from __future__ import annotations

import sqlite3
from typing import Any

from src.search.movie_search_ranker import MovieSearchRanker


class MovieSearch:
    """
    Search movies in the local catalog by title.
    """

    def __init__(
        self,
        connection: sqlite3.Connection,
        ranker: MovieSearchRanker | None = None,
    ):
        self.connection = connection
        self.ranker = ranker or MovieSearchRanker()

    def search(
        self,
        query: str,
        limit: int = 10,
        candidate_limit: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Search movies by title and rank the candidates.
        """

        if not isinstance(query, str):
            raise TypeError("query must be a string")

        query = query.strip()

        if not query:
            return []

        if limit <= 0:
            raise ValueError("limit must be greater than 0")

        if candidate_limit <= 0:
            raise ValueError(
                "candidate_limit must be greater than 0"
            )

        search_query = f"{query}*"

        cursor = self.connection.execute(
            """
            SELECT
                f.tmdb_id,
                f.title_en,
                f.title_original,
                f.release_date
            FROM film_search_fts
            JOIN films f
                ON f.tmdb_id = film_search_fts.rowid
            WHERE film_search_fts MATCH ?
            ORDER BY bm25(film_search_fts)
            LIMIT ?
            """,
            (search_query, candidate_limit),
        )

        candidates = []

        for row in cursor.fetchall():
            candidates.append(
                {
                    "tmdb_id": row["tmdb_id"],
                    "title": (
                        row["title_en"]
                        or row["title_original"]
                        or ""
                    ),
                    "title_original": (
                        row["title_original"]
                        or ""
                    ),
                    "release_date": row["release_date"],
                }
            )

        return self.ranker.rank(
            query,
            candidates,
            limit=limit,
        )