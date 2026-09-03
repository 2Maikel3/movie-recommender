from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(
    0,
    str(PROJECT_ROOT),
)


from src.recommendation.content_based import (
    ContentBasedRecommender,
)

from src.embeddings.vector_search import (
    VectorSearch,
)


class AdaptiveRecommender:
    """
    Adaptive recommendation system.

    Selects the best retrieval strategy depending
    on the type of recommendation request.

    Movie → Movie:
        Uses TF-IDF because it performs best for
        structured movie-to-movie similarity.

    Text → Movie:
        Uses embeddings because they perform best
        for natural-language semantic search.

    The strategies were selected through empirical
    evaluation on the development benchmark.
    """

    MOVIE_STRATEGY = "tfidf"
    TEXT_STRATEGY = "embeddings"

    def __init__(
        self,
        tfidf: ContentBasedRecommender | None = None,
        embeddings: VectorSearch | None = None,
    ) -> None:

        print("Initializing adaptive recommender...")

        self.tfidf = (
            tfidf
            if tfidf is not None
            else ContentBasedRecommender()
        )

        self.embeddings = (
            embeddings
            if embeddings is not None
            else VectorSearch()
        )

        print(
            "Adaptive recommender ready."
        )

    # ========================================================
    # HELPERS
    # ========================================================

    @staticmethod
    def _remove_movie(
        results: list[dict],
        tmdb_id: int,
    ) -> list[dict]:
        """
        Remove a movie from a recommendation list.
        """

        return [
            result
            for result in results
            if int(result["tmdb_id"]) != tmdb_id
        ]

    # ========================================================
    # MOVIE → MOVIE
    # ========================================================

    def recommend(
        self,
        tmdb_id: int,
        top_k: int = 10,
        candidate_k: int = 30,
    ) -> list[dict]:
        """
        Recommend movies similar to a movie.

        Strategy:
            TF-IDF only.
        """

        if tmdb_id <= 0:
            raise ValueError(
                "tmdb_id must be positive."
            )

        if top_k <= 0:
            raise ValueError(
                "top_k must be positive."
            )

        if candidate_k <= 0:
            raise ValueError(
                "candidate_k must be positive."
            )

        results = self.tfidf.recommend(
            tmdb_id,
            top_k=top_k,
        )

        return results

    # ========================================================
    # TEXT → MOVIE
    # ========================================================

    def recommend_from_text(
        self,
        query: str,
        top_k: int = 10,
        candidate_k: int = 30,
    ) -> list[dict]:
        """
        Recommend movies from a natural-language query.

        Strategy:
            Embeddings only.
        """

        if not isinstance(query, str):
            raise TypeError(
                "query must be a string."
            )

        query = query.strip()

        if not query:
            raise ValueError(
                "query cannot be empty."
            )

        if top_k <= 0:
            raise ValueError(
                "top_k must be positive."
            )

        if candidate_k <= 0:
            raise ValueError(
                "candidate_k must be positive."
            )

        results = self.embeddings.search(
            query,
            top_k=top_k,
        )

        return results