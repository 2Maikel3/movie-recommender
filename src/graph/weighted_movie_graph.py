from __future__ import annotations

import sqlite3
from typing import Any

from src.graph.connection_scorer import ConnectionScorer
from src.graph.entity_repository import EntityRepository


class WeightedMovieGraph:
    """
    Movie graph based on weighted shared entities.

    Unlike the original MovieGraph, this implementation does not
    simply count the number of shared people/entities.

    It considers:
    - directors
    - writers
    - lead actors
    - supporting actors
    - genres
    - keywords
    - countries

    Entity rarity is incorporated through IDF.
    """

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        self.repository = EntityRepository(connection)

        total_movies = self.repository.get_total_movies()

        self.scorer = ConnectionScorer(
            total_movies=total_movies
        )

    def get_neighbors(
        self,
        movie_id: int,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Return the strongest graph neighbors of a movie.
        """

        self._validate_inputs(movie_id, limit)

        source_entities = self.repository.get_movie_entities(
            movie_id
        )

        candidate_ids = self._get_candidate_ids(
            movie_id
        )

        results = []

        for candidate_id in candidate_ids:
            candidate_entities = (
                self.repository.get_movie_entities(candidate_id)
            )

            shared_entities = self._find_shared_entities(
                source_entities,
                candidate_entities,
            )

            if not shared_entities:
                continue

            score = self.scorer.score_movie_pair(
                shared_entities
            )

            movie = self._get_movie(candidate_id)

            if movie is None:
                continue

            results.append(
                {
                    "tmdb_id": candidate_id,
                    "title": movie["title_en"],
                    "release_date": movie["release_date"],
                    "connection_score": score[
                        "connection_score"
                    ],
                    "contributions": score[
                        "contributions"
                    ],
                }
            )

        results.sort(
            key=lambda x: x["connection_score"],
            reverse=True,
        )

        return results[:limit]

    def _get_candidate_ids(
        self,
        movie_id: int,
    ) -> list[int]:
        """
        Retrieve movies that share at least one relevant entity.

        We deliberately avoid generating a Cartesian product.
        """

        rows = self.connection.execute(
            """
            SELECT DISTINCT tmdb_id
            FROM (
                SELECT tmdb_id
                FROM film_credits
                WHERE person_id IN (
                    SELECT person_id
                    FROM film_credits
                    WHERE tmdb_id = ?
                )

                UNION

                SELECT tmdb_id
                FROM film_genres
                WHERE genre_id IN (
                    SELECT genre_id
                    FROM film_genres
                    WHERE tmdb_id = ?
                )

                UNION

                SELECT tmdb_id
                FROM film_keywords
                WHERE keyword_id IN (
                    SELECT keyword_id
                    FROM film_keywords
                    WHERE tmdb_id = ?
                )

                UNION

                SELECT tmdb_id
                FROM film_countries
                WHERE country_code IN (
                    SELECT country_code
                    FROM film_countries
                    WHERE tmdb_id = ?
                )
            )
            WHERE tmdb_id != ?
            """,
            (
                movie_id,
                movie_id,
                movie_id,
                movie_id,
                movie_id,
            ),
        ).fetchall()

        return [
            int(row["tmdb_id"])
            for row in rows
        ]

    def _find_shared_entities(
        self,
        source: dict[str, list[dict[str, Any]]],
        candidate: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        """
        Build the list of shared entities between two movies.
        """

        shared = []

        shared.extend(
            self._shared_people(
                source["directors"],
                candidate["directors"],
                entity_type="director",
            )
        )

        shared.extend(
            self._shared_people(
                source["writers"],
                candidate["writers"],
                entity_type="writer",
            )
        )

        shared.extend(
            self._shared_actors(
                source["actors"],
                candidate["actors"],
            )
        )

        shared.extend(
            self._shared_simple_entities(
                source["genres"],
                candidate["genres"],
                key="genre_id",
                entity_type="genre",
                frequency=self.repository.count_movies_with_genre,
            )
        )

        shared.extend(
            self._shared_simple_entities(
                source["keywords"],
                candidate["keywords"],
                key="keyword_id",
                entity_type="keyword",
                frequency=self.repository.count_movies_with_keyword,
            )
        )

        shared.extend(
            self._shared_simple_entities(
                source["countries"],
                candidate["countries"],
                key="country_code",
                entity_type="country",
                frequency=self.repository.count_movies_with_country,
            )
        )

        return shared

    def _shared_people(
        self,
        source_people: list[dict[str, Any]],
        candidate_people: list[dict[str, Any]],
        *,
        entity_type: str,
    ) -> list[dict[str, Any]]:
        source_ids = {
            person["person_id"]
            for person in source_people
        }

        candidate_ids = {
            person["person_id"]
            for person in candidate_people
        }

        shared_ids = source_ids & candidate_ids

        shared = []

        for person_id in shared_ids:
            if entity_type == "director":
                frequency = (
                    self.repository.count_movies_with_director(
                        person_id
                    )
                )

            elif entity_type == "writer":
                frequency = (
                    self.repository.count_movies_with_writer(
                        person_id
                    )
                )

            else:
                raise ValueError(
                    f"Unsupported people entity type: {entity_type}"
                )

            shared.append(
                {
                    "type": entity_type,
                    "movies_with_entity": frequency,
                }
            )

        return shared

    def _shared_actors(
        self,
        source_actors: list[dict[str, Any]],
        candidate_actors: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        source_by_id = {
            actor["person_id"]: actor
            for actor in source_actors
        }

        candidate_by_id = {
            actor["person_id"]: actor
            for actor in candidate_actors
        }

        shared_ids = (
            source_by_id.keys()
            & candidate_by_id.keys()
        )

        shared = []

        for person_id in shared_ids:
            source_order = source_by_id[person_id].get(
                "cast_order"
            )

            candidate_order = candidate_by_id[person_id].get(
                "cast_order"
            )

            orders = [
                order
                for order in (
                    source_order,
                    candidate_order,
                )
                if order is not None
            ]

            cast_order = min(orders) if orders else None

            shared.append(
                {
                    "type": "actor",
                    "movies_with_entity": (
                        self.repository.count_movies_with_person(
                            person_id
                        )
                    ),
                    "cast_order": cast_order,
                }
            )

        return shared

    def _shared_simple_entities(
        self,
        source_entities: list[dict[str, Any]],
        candidate_entities: list[dict[str, Any]],
        *,
        key: str,
        entity_type: str,
        frequency,
    ) -> list[dict[str, Any]]:
        source_ids = {
            entity[key]
            for entity in source_entities
        }

        candidate_ids = {
            entity[key]
            for entity in candidate_entities
        }

        shared_ids = source_ids & candidate_ids

        return [
            {
                "type": entity_type,
                "movies_with_entity": frequency(
                    entity_id
                ),
            }
            for entity_id in shared_ids
        ]

    def _get_movie(
        self,
        movie_id: int,
    ):
        return self.connection.execute(
            """
            SELECT
                tmdb_id,
                title_en,
                title_original,
                release_date
            FROM films
            WHERE tmdb_id = ?
            """,
            (movie_id,),
        ).fetchone()

    @staticmethod
    def _validate_inputs(
        movie_id: int,
        limit: int,
    ) -> None:
        if not isinstance(movie_id, int):
            raise TypeError(
                "movie_id must be an integer"
            )

        if movie_id <= 0:
            raise ValueError(
                "movie_id must be positive"
            )

        if not isinstance(limit, int):
            raise TypeError(
                "limit must be an integer"
            )

        if limit <= 0:
            raise ValueError(
                "limit must be positive"
            )