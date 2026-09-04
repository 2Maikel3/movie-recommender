from __future__ import annotations

from math import sqrt


class ContributionAggregator:
    """
    Aggregates entity contributions while applying diminishing returns.

    The first shared entity of a type is more informative than the
    following ones. This prevents movies sharing many minor actors
    or keywords from dominating the graph score.
    """

    @staticmethod
    def diminishing_factor(position: int) -> float:
        """
        Return the multiplier for an entity based on its position.

        Position starts at 1.

        Formula:

            1 / sqrt(position)

        Therefore:

            1 -> 1.00
            2 -> 0.71
            3 -> 0.58
            4 -> 0.50
            5 -> 0.45
        """

        if not isinstance(position, int):
            raise TypeError("position must be an integer")

        if position <= 0:
            raise ValueError(
                "position must be positive"
            )

        return 1.0 / sqrt(position)

    @classmethod
    def aggregate(
        cls,
        contributions: list[float],
    ) -> float:
        """
        Aggregate multiple contributions with diminishing returns.

        Contributions are sorted from strongest to weakest before
        applying the diminishing factors.
        """

        if not contributions:
            return 0.0

        if any(
            not isinstance(value, (int, float))
            for value in contributions
        ):
            raise TypeError(
                "all contributions must be numeric"
            )

        if any(value < 0 for value in contributions):
            raise ValueError(
                "contributions cannot be negative"
            )

        ordered = sorted(
            contributions,
            reverse=True,
        )

        return sum(
            value * cls.diminishing_factor(position)
            for position, value in enumerate(
                ordered,
                start=1,
            )
        )

    @classmethod
    def aggregate_by_type(
        cls,
        contributions: dict[str, list[float]],
    ) -> dict[str, float]:
        """
        Aggregate contributions independently for each entity type.
        """

        return {
            entity_type: cls.aggregate(values)
            for entity_type, values in contributions.items()
        }