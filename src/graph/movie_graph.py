from __future__ import annotations

import sqlite3
from typing import Any


class MovieGraph:
    """
    Graph representation of the movie catalog.

    Movies are connected when they share:
    - genres
    - people
    - keywords
    - countries
    """

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def get_neighbors(
        self,
        movie_id: int,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Get movies connected to a given movie.

        The first version calculates the number of shared
        entities for each candidate.
        """

        if movie_id <= 0:
            raise ValueError("movie_id must be greater than 0")

        if limit <= 0:
            raise ValueError("limit must be greater than 0")

        query = """
        WITH target_genres AS (
            SELECT genre_id
            FROM film_genres
            WHERE tmdb_id = ?
        ),

        target_people AS (
            SELECT person_id
            FROM film_credits
            WHERE tmdb_id = ?
        ),

        target_keywords AS (
            SELECT keyword_id
            FROM film_keywords
            WHERE tmdb_id = ?
        ),

        target_countries AS (
            SELECT country_code
            FROM film_countries
            WHERE tmdb_id = ?
        ),

        candidate_scores AS (

            SELECT
                fg.tmdb_id,

                COUNT(
                    DISTINCT CASE
                        WHEN fg.genre_id IN (
                            SELECT genre_id
                            FROM target_genres
                        )
                        THEN fg.genre_id
                    END
                ) AS shared_genres,

                COUNT(
                    DISTINCT CASE
                        WHEN fc.person_id IN (
                            SELECT person_id
                            FROM target_people
                        )
                        THEN fc.person_id
                    END
                ) AS shared_people,

                COUNT(
                    DISTINCT CASE
                        WHEN fk.keyword_id IN (
                            SELECT keyword_id
                            FROM target_keywords
                        )
                        THEN fk.keyword_id
                    END
                ) AS shared_keywords,

                COUNT(
                    DISTINCT CASE
                        WHEN fco.country_code IN (
                            SELECT country_code
                            FROM target_countries
                        )
                        THEN fco.country_code
                    END
                ) AS shared_countries

            FROM films f

            LEFT JOIN film_genres fg
                ON fg.tmdb_id = f.tmdb_id

            LEFT JOIN film_credits fc
                ON fc.tmdb_id = f.tmdb_id

            LEFT JOIN film_keywords fk
                ON fk.tmdb_id = f.tmdb_id

            LEFT JOIN film_countries fco
                ON fco.tmdb_id = f.tmdb_id

            WHERE f.tmdb_id != ?

            GROUP BY fg.tmdb_id

        )

        SELECT
            cs.tmdb_id,
            f.title_en,
            f.title_original,
            f.release_date,
            cs.shared_genres,
            cs.shared_people,
            cs.shared_keywords,
            cs.shared_countries,

            (
                cs.shared_genres
                + cs.shared_people
                + cs.shared_keywords
                + cs.shared_countries
            ) AS connection_score

        FROM candidate_scores cs

        JOIN films f
            ON f.tmdb_id = cs.tmdb_id

        WHERE (
            cs.shared_genres
            + cs.shared_people
            + cs.shared_keywords
            + cs.shared_countries
        ) > 0

        ORDER BY connection_score DESC

        LIMIT ?
        """

        cursor = self.connection.execute(
            query,
            (
                movie_id,
                movie_id,
                movie_id,
                movie_id,
                movie_id,
                limit,
            ),
        )

        results = []

        for row in cursor.fetchall():
            results.append(
                {
                    "tmdb_id": row["tmdb_id"],
                    "title": (
                        row["title_en"]
                        or row["title_original"]
                        or ""
                    ),
                    "release_date": row["release_date"],
                    "shared_genres": row["shared_genres"],
                    "shared_people": row["shared_people"],
                    "shared_keywords": row["shared_keywords"],
                    "shared_countries": row["shared_countries"],
                    "connection_score": row["connection_score"],
                }
            )

        return results