from __future__ import annotations

import sqlite3
from typing import Any


class EntityRepository:
    """
    Provides movie entities and entity frequencies from SQLite.

    This class is responsible only for data access.
    Scoring and ranking are handled elsewhere.
    """

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def get_movie_entities(self, movie_id: int) -> dict[str, list[dict[str, Any]]]:
        """
        Return all graph entities associated with a movie.
        """

        return {
            "directors": self.get_directors(movie_id),
            "writers": self.get_writers(movie_id),
            "actors": self.get_actors(movie_id),
            "genres": self.get_genres(movie_id),
            "keywords": self.get_keywords(movie_id),
            "countries": self.get_countries(movie_id),
        }

    def get_directors(self, movie_id: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT person_id
            FROM film_credits
            WHERE tmdb_id = ?
              AND role = 'crew'
              AND department = 'Directing'
              AND job = 'Director'
            """,
            (movie_id,),
        ).fetchall()

        return [
            {"person_id": row["person_id"]}
            for row in rows
        ]

    def get_writers(self, movie_id: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT person_id
            FROM film_credits
            WHERE tmdb_id = ?
              AND role = 'crew'
              AND department = 'Writing'
              AND job IN ('Writer', 'Screenplay', 'Story')
            """,
            (movie_id,),
        ).fetchall()

        return [
            {"person_id": row["person_id"]}
            for row in rows
        ]

    def get_actors(self, movie_id: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT person_id, cast_order
            FROM film_credits
            WHERE tmdb_id = ?
              AND role = 'cast'
            ORDER BY
                CASE
                    WHEN cast_order IS NULL THEN 999999
                    ELSE cast_order
                END
            """,
            (movie_id,),
        ).fetchall()

        return [
            {
                "person_id": row["person_id"],
                "cast_order": row["cast_order"],
            }
            for row in rows
        ]

    def get_genres(self, movie_id: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT genre_id
            FROM film_genres
            WHERE tmdb_id = ?
            """,
            (movie_id,),
        ).fetchall()

        return [
            {"genre_id": row["genre_id"]}
            for row in rows
        ]

    def get_keywords(self, movie_id: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT keyword_id
            FROM film_keywords
            WHERE tmdb_id = ?
            """,
            (movie_id,),
        ).fetchall()

        return [
            {"keyword_id": row["keyword_id"]}
            for row in rows
        ]

    def get_countries(self, movie_id: int) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT country_code
            FROM film_countries
            WHERE tmdb_id = ?
            """,
            (movie_id,),
        ).fetchall()

        return [
            {"country_code": row["country_code"]}
            for row in rows
        ]

    def count_movies_with_person(self, person_id: int) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(DISTINCT tmdb_id)
            FROM film_credits
            WHERE person_id = ?
            """,
            (person_id,),
        ).fetchone()

        return int(row[0])

    def count_movies_with_director(
        self,
        person_id: int,
    ) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(DISTINCT tmdb_id)
            FROM film_credits
            WHERE person_id = ?
            AND role = 'crew'
            AND department = 'Directing'
            AND job = 'Director'
            """,
            (person_id,),
        ).fetchone()

        return int(row[0])


    def count_movies_with_writer(
        self,
        person_id: int,
    ) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(DISTINCT tmdb_id)
            FROM film_credits
            WHERE person_id = ?
            AND role = 'crew'
            AND department = 'Writing'
            AND job IN (
                'Writer',
                'Screenplay',
                'Story'
            )
            """,
            (person_id,),
        ).fetchone()

        return int(row[0])

    def count_movies_with_genre(self, genre_id: int) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(DISTINCT tmdb_id)
            FROM film_genres
            WHERE genre_id = ?
            """,
            (genre_id,),
        ).fetchone()

        return int(row[0])

    def count_movies_with_keyword(self, keyword_id: int) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(DISTINCT tmdb_id)
            FROM film_keywords
            WHERE keyword_id = ?
            """,
            (keyword_id,),
        ).fetchone()

        return int(row[0])

    def count_movies_with_country(self, country_code: str) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(DISTINCT tmdb_id)
            FROM film_countries
            WHERE country_code = ?
            """,
            (country_code,),
        ).fetchone()

        return int(row[0])

    def get_total_movies(self) -> int:
        row = self.connection.execute(
            """
            SELECT COUNT(*)
            FROM films
            """
        ).fetchone()

        return int(row[0])