from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(
    0,
    str(PROJECT_ROOT),
)


from src.database.database import (
    get_connection,
)

from src.ranking.catalog_quality import (
    get_movie_quality_scores,
)

from src.ranking.reranker import (
    Reranker,
)

from src.recommendation.content_based import (
    ContentBasedRecommender,
)

from src.embeddings.vector_search import (
    VectorSearch,
)


class RerankedAdaptiveRecommender:
    """
    Adaptive recommender with second-stage reranking.

    Retrieval strategy:

    Movie → Movie:
        TF-IDF

    Text → Movie:
        Embeddings

    After retrieval, candidates are reranked using:

        similarity + quality
    """

    SIMILARITY_WEIGHT = 0.75
    QUALITY_WEIGHT = 0.25

    def __init__(
        self,
        tfidf: ContentBasedRecommender | None = None,
        embeddings: VectorSearch | None = None,
        similarity_weight: float = SIMILARITY_WEIGHT,
        quality_weight: float = QUALITY_WEIGHT,
    ) -> None:

        if similarity_weight < 0:
            raise ValueError(
                "similarity_weight must be >= 0"
            )

        if quality_weight < 0:
            raise ValueError(
                "quality_weight must be >= 0"
            )

        if similarity_weight + quality_weight == 0:
            raise ValueError(
                "At least one weight must be greater than 0"
            )

        total_weight = (
            similarity_weight + quality_weight
        )

        self.similarity_weight = (
            similarity_weight / total_weight
        )

        self.quality_weight = (
            quality_weight / total_weight
        )
    
        print(
            "Initializing reranked adaptive recommender..."
        )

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

        self.reranker = Reranker(
            similarity_weight=self.similarity_weight,
            quality_weight=self.quality_weight,
        )

        print(
            "Reranked adaptive recommender ready."
        )

    # ========================================================
    # QUALITY
    # ========================================================

    @staticmethod
    def _get_quality_scores(
        results: list[dict],
    ) -> dict[int, float]:
        """
        Calculate quality scores for candidate movies.
        """

        movie_ids = [
            int(result["tmdb_id"])
            for result in results
        ]

        with get_connection() as connection:

            return get_movie_quality_scores(
                connection,
                movie_ids,
            )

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

        Retrieval:
            TF-IDF

        Reranking:
            Similarity + quality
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

        # ----------------------------------------------------
        # Retrieval
        # ----------------------------------------------------

        results = self.tfidf.recommend(
            tmdb_id,
            top_k=candidate_k,
        )

        # ----------------------------------------------------
        # Quality scores
        # ----------------------------------------------------

        quality_scores = (
            self._get_quality_scores(
                results
            )
        )

        # ----------------------------------------------------
        # Reranking
        # ----------------------------------------------------

        return self.reranker.rank(
            results,
            quality_scores,
            score_key="score",
            top_k=top_k,
        )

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
        Recommend movies from natural language.

        Retrieval:
            Embeddings

        Reranking:
            Similarity + quality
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

        # ----------------------------------------------------
        # Retrieval
        # ----------------------------------------------------

        results = self.embeddings.search(
            query,
            top_k=candidate_k,
        )

        # ----------------------------------------------------
        # Quality scores
        # ----------------------------------------------------

        quality_scores = (
            self._get_quality_scores(
                results
            )
        )

        # ----------------------------------------------------
        # Reranking
        # ----------------------------------------------------

        return self.reranker.rank(
            results,
            quality_scores,
            score_key="similarity",
            top_k=top_k,
        )