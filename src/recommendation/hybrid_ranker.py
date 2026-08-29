from collections import defaultdict


class HybridRanker:
    """
    Combines TF-IDF and embedding relevance scores.

    Pipeline:

        TF-IDF score
              +
        Embedding score
              +
        RRF consensus
              ↓
        Hybrid relevance

    Quality and popularity are intentionally kept
    outside this class for now.
    """

    def __init__(
        self,
        tfidf_weight: float = 0.45,
        embedding_weight: float = 0.40,
        rrf_weight: float = 0.15,
        rrf_k: int = 60,
    ):

        if tfidf_weight < 0:
            raise ValueError(
                "tfidf_weight must be >= 0."
            )

        if embedding_weight < 0:
            raise ValueError(
                "embedding_weight must be >= 0."
            )

        if rrf_weight < 0:
            raise ValueError(
                "rrf_weight must be >= 0."
            )

        total = (
            tfidf_weight
            + embedding_weight
            + rrf_weight
        )

        if total <= 0:
            raise ValueError(
                "At least one weight must be > 0."
            )

        self.tfidf_weight = (
            tfidf_weight / total
        )

        self.embedding_weight = (
            embedding_weight / total
        )

        self.rrf_weight = (
            rrf_weight / total
        )

        if rrf_k <= 0:
            raise ValueError(
                "rrf_k must be > 0."
            )

        self.rrf_k = rrf_k

    # ========================================================
    # NORMALIZATION
    # ========================================================

    @staticmethod
    def min_max_normalize(
        values: dict[int, float],
    ) -> dict[int, float]:

        if not values:
            return {}

        minimum = min(
            values.values()
        )

        maximum = max(
            values.values()
        )

        if maximum == minimum:

            return {
                movie_id: 1.0
                for movie_id in values
            }

        return {
            movie_id: (
                (score - minimum)
                / (maximum - minimum)
            )
            for movie_id, score
            in values.items()
        }

    # ========================================================
    # RRF
    # ========================================================

    def _rrf_scores(
        self,
        candidate_lists: list[list[dict]],
    ) -> dict[int, float]:

        scores = defaultdict(float)

        for candidates in candidate_lists:

            for rank, result in enumerate(
                candidates,
                start=1,
            ):

                movie_id = int(
                    result["tmdb_id"]
                )

                scores[movie_id] += (
                    1.0
                    / (
                        self.rrf_k
                        + rank
                    )
                )

        return dict(scores)

    # ========================================================
    # HYBRID RANKING
    # ========================================================

    def rank(
        self,
        tfidf_candidates: list[dict],
        embedding_candidates: list[dict],
        top_k: int = 10,
    ) -> list[dict]:

        if top_k <= 0:
            return []

        if (
            not tfidf_candidates
            and not embedding_candidates
        ):
            return []

        tfidf_scores = {
            int(result["tmdb_id"]):
                float(
                    result.get(
                        "similarity",
                        0.0,
                    )
                )
            for result in tfidf_candidates
        }

        embedding_scores = {
            int(result["tmdb_id"]):
                float(
                    result.get(
                        "similarity",
                        0.0,
                    )
                )
            for result in embedding_candidates
        }

        tfidf_normalized = (
            self.min_max_normalize(
                tfidf_scores
            )
        )

        embedding_normalized = (
            self.min_max_normalize(
                embedding_scores
            )
        )

        rrf_scores = self._rrf_scores(
            [
                tfidf_candidates,
                embedding_candidates,
            ]
        )

        rrf_normalized = (
            self.min_max_normalize(
                rrf_scores
            )
        )

        movie_ids = set(
            tfidf_scores
        ) | set(
            embedding_scores
        )

        metadata = {}

        for result in (
            tfidf_candidates
            + embedding_candidates
        ):

            movie_id = int(
                result["tmdb_id"]
            )

            if movie_id not in metadata:
                metadata[movie_id] = dict(
                    result
                )

        results = []

        for movie_id in movie_ids:

            tfidf_score = (
                tfidf_normalized.get(
                    movie_id,
                    0.0,
                )
            )

            embedding_score = (
                embedding_normalized.get(
                    movie_id,
                    0.0,
                )
            )

            rrf_score = (
                rrf_normalized.get(
                    movie_id,
                    0.0,
                )
            )

            hybrid_score = (
                self.tfidf_weight
                * tfidf_score
                +
                self.embedding_weight
                * embedding_score
                +
                self.rrf_weight
                * rrf_score
            )

            result = dict(
                metadata[movie_id]
            )

            result[
                "tfidf_score"
            ] = tfidf_score

            result[
                "embedding_score"
            ] = embedding_score

            result[
                "rrf_score"
            ] = rrf_score

            result[
                "hybrid_score"
            ] = hybrid_score

            results.append(
                result
            )

        results.sort(
            key=lambda result:
                result["hybrid_score"],
            reverse=True,
        )

        return results[
            :top_k
        ]