from typing import Callable


class Reranker:
    """
    Second-stage ranking model.

    Combines the original retrieval score with
    the movie quality score.
    """

    def __init__(
        self,
        similarity_weight: float = 0.75,
        quality_weight: float = 0.25,
    ) -> None:

        if similarity_weight < 0:
            raise ValueError(
                "similarity_weight must be non-negative."
            )

        if quality_weight < 0:
            raise ValueError(
                "quality_weight must be non-negative."
            )

        total = (
            similarity_weight
            + quality_weight
        )

        if total <= 0:
            raise ValueError(
                "At least one weight must be positive."
            )

        self.similarity_weight = (
            similarity_weight / total
        )

        self.quality_weight = (
            quality_weight / total
        )

    # ========================================================
    # NORMALIZATION
    # ========================================================

    @staticmethod
    def _normalize_scores(
        results: list[dict],
        score_key: str,
    ) -> dict[int, float]:
        """
        Normalize scores to the [0, 1] range.

        Min-max normalization is applied independently
        to the candidate set.
        """

        if not results:
            return {}

        scores = [
            float(result.get(score_key, 0.0))
            for result in results
        ]

        minimum = min(scores)
        maximum = max(scores)

        if maximum == minimum:

            return {
                int(result["tmdb_id"]): 1.0
                for result in results
            }

        return {
            int(result["tmdb_id"]): (
                float(result.get(score_key, 0.0))
                - minimum
            ) / (
                maximum - minimum
            )
            for result in results
        }

    # ========================================================
    # RANK
    # ========================================================

    def rank(
        self,
        results: list[dict],
        quality_scores: dict[int, float],
        score_key: str = "score",
        top_k: int = 10,
    ) -> list[dict]:
        """
        Re-rank retrieved candidates.

        final_score =
            similarity_weight * normalized_similarity
            +
            quality_weight * normalized_quality
        """

        if top_k <= 0:
            raise ValueError(
                "top_k must be positive."
            )

        if not results:
            return []

        similarity_scores = (
            self._normalize_scores(
                results,
                score_key,
            )
        )

        if quality_scores:

            quality_values = {
                int(movie_id): float(score)
                for movie_id, score
                in quality_scores.items()
            }

            quality_min = min(
                quality_values.values()
            )

            quality_max = max(
                quality_values.values()
            )

            if quality_max == quality_min:

                normalized_quality = {
                    movie_id: 1.0
                    for movie_id in quality_values
                }

            else:

                normalized_quality = {
                    movie_id: (
                        score - quality_min
                    ) / (
                        quality_max - quality_min
                    )
                    for movie_id, score
                    in quality_values.items()
                }

        else:

            normalized_quality = {}

        reranked = []

        for result in results:

            movie_id = int(
                result["tmdb_id"]
            )

            similarity = similarity_scores.get(
                movie_id,
                0.0,
            )

            quality = normalized_quality.get(
                movie_id,
                0.0,
            )

            final_score = (
                self.similarity_weight
                * similarity
                +
                self.quality_weight
                * quality
            )

            enriched = dict(result)

            enriched["similarity_score"] = (
                similarity
            )

            enriched["quality_score"] = (
                quality
            )

            enriched["rerank_score"] = (
                final_score
            )

            reranked.append(enriched)

        reranked.sort(
            key=lambda result: result[
                "rerank_score"
            ],
            reverse=True,
        )

        return reranked[:top_k]