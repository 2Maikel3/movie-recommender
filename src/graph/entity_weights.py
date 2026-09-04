from __future__ import annotations

from math import log
from typing import Optional


class EntityWeights:
    """
    Defines the importance of different movie-graph relationships.

    The goal is to distinguish meaningful connections such as:
    - same director
    - same lead actor
    - same writer

    from weaker/common connections such as:
    - same country
    - same genre
    - generic crew members
    """

    # Base weights for entity types.
    #
    # These are intentionally conservative. We will tune them later
    # using the evaluation dataset.
    DIRECTOR_WEIGHT = 8.0
    LEAD_ACTOR_WEIGHT = 5.0
    SUPPORTING_ACTOR_WEIGHT = 2.0
    WRITER_WEIGHT = 4.0
    GENRE_WEIGHT = 1.5
    KEYWORD_WEIGHT = 2.0
    COUNTRY_WEIGHT = 0.5

    @staticmethod
    def actor_weight(cast_order: Optional[int]) -> float:
        """
        Return the weight assigned to an actor based on cast order.

        Lower cast_order means a more important actor.

        Examples:
            0 -> 5.0
            1 -> 5.0
            4 -> 5.0
            5 -> 2.0
            10 -> 2.0
            None -> 2.0
        """

        if cast_order is not None and cast_order < 5:
            return EntityWeights.LEAD_ACTOR_WEIGHT

        return EntityWeights.SUPPORTING_ACTOR_WEIGHT

    @staticmethod
    def crew_weight(department: Optional[str], job: Optional[str]) -> float:
        """
        Return the weight for a crew relationship.

        Only selected creative roles are considered meaningful
        for movie similarity.
        """

        if department == "Directing" and job == "Director":
            return EntityWeights.DIRECTOR_WEIGHT

        if department == "Writing" and job in {
            "Writer",
            "Screenplay",
            "Story",
        }:
            return EntityWeights.WRITER_WEIGHT

        # Generic crew should not contribute to the graph.
        return 0.0

    @staticmethod
    def idf(
        total_movies: int,
        movies_with_entity: int,
    ) -> float:
        """
        Calculate an IDF-like weight for an entity.

        Rare entities receive a larger weight than common entities.

        Formula:

            log((N + 1) / (df + 1)) + 1

        where:
            N  = total number of movies
            df = number of movies containing the entity
        """

        if total_movies <= 0:
            raise ValueError("total_movies must be positive")

        if movies_with_entity < 0:
            raise ValueError("movies_with_entity cannot be negative")

        if movies_with_entity > total_movies:
            raise ValueError(
                "movies_with_entity cannot exceed total_movies"
            )

        return log(
            (total_movies + 1) / (movies_with_entity + 1)
        ) + 1.0

    @classmethod
    def weighted_connection(
        cls,
        base_weight: float,
        total_movies: int,
        movies_with_entity: int,
    ) -> float:
        """
        Combine the semantic importance of an entity with its rarity.
        """

        if base_weight < 0:
            raise ValueError("base_weight cannot be negative")

        return base_weight * cls.idf(
            total_movies,
            movies_with_entity,
        )