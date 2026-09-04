from __future__ import annotations

import sqlite3
from collections import defaultdict
from typing import Any

from src.graph.contribution_aggregator import (
    ContributionAggregator,
)
from src.graph.entity_weights import EntityWeights


class ConnectionScorer:
    """
    Calculates the strength of the connection between two movies.

    Connections are based on shared:
    - directors
    - lead actors
    - supporting actors
    - writers
    - genres
    - keywords
    - countries

    Entity rarity is incorporated through IDF.

    Multiple entities of the same type use diminishing returns
    so that a large number of shared actors or keywords cannot
    dominate the entire score.
    """

    def __init__(self, total_movies: int):
        if not isinstance(total_movies, int):
            raise TypeError("total_movies must be an integer")

        if total_movies <= 0:
            raise ValueError("total_movies must be positive")

        self.total_movies = total_movies

    def score_entity(
        self,
        entity_type: str,
        movies_with_entity: int,
        *,
        cast_order: int | None = None,
    ) -> float:
        """
        Calculate the contribution of one shared entity.
        """

        base_weight = self._base_weight(
            entity_type,
            cast_order=cast_order,
        )

        if base_weight == 0.0:
            return 0.0

        return EntityWeights.weighted_connection(
            base_weight=base_weight,
            total_movies=self.total_movies,
            movies_with_entity=movies_with_entity,
        )

    def score_movie_pair(
        self,
        shared_entities: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Calculate the total connection score between two movies.

        Contributions are grouped by entity type and aggregated
        with diminishing returns.
        """

        raw_contributions = defaultdict(list)

        for entity in shared_entities:
            entity_type = entity["type"]
            movies_with_entity = entity[
                "movies_with_entity"
            ]
            cast_order = entity.get("cast_order")

            contribution = self.score_entity(
                entity_type,
                movies_with_entity,
                cast_order=cast_order,
            )

            if contribution > 0:
                raw_contributions[
                    entity_type
                ].append(contribution)

        aggregated = (
            ContributionAggregator.aggregate_by_type(
                dict(raw_contributions)
            )
        )

        total_score = sum(
            aggregated.values()
        )

        return {
            "connection_score": total_score,
            "contributions": aggregated,
        }

    @staticmethod
    def _base_weight(
        entity_type: str,
        *,
        cast_order: int | None = None,
    ) -> float:
        """
        Return the base semantic weight for an entity type.
        """

        if entity_type == "director":
            return EntityWeights.DIRECTOR_WEIGHT

        if entity_type == "actor":
            return EntityWeights.actor_weight(
                cast_order
            )

        if entity_type == "writer":
            return EntityWeights.WRITER_WEIGHT

        if entity_type == "genre":
            return EntityWeights.GENRE_WEIGHT

        if entity_type == "keyword":
            return EntityWeights.KEYWORD_WEIGHT

        if entity_type == "country":
            return EntityWeights.COUNTRY_WEIGHT

        raise ValueError(
            f"Unknown entity type: {entity_type}"
        )