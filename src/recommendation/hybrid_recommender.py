from pathlib import Path
import sys

from src.recommendation.hybrid_ranker import (
    HybridRanker,
)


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


class HybridRecommender:
    """
    Hybrid recommendation engine.

    Combines:
        - TF-IDF content retrieval
        - semantic embedding retrieval

    Ranking fusion will be added in the next step.
    """

    def __init__(self):

        print(
            "Loading TF-IDF recommender..."
        )

        self.tfidf = (
            ContentBasedRecommender()
        )

        print(
            "Loading embedding search..."
        )

        self.embeddings = (
            VectorSearch()
        )

        self.ranker = HybridRanker()

        print(
            "Hybrid recommender ready."
        )

    # ========================================================
    # MOVIE → MOVIE
    # ========================================================

    def get_tfidf_candidates(
        self,
        tmdb_id: int,
        top_k: int = 20,
    ) -> list[dict]:

        return self.tfidf.recommend(
            tmdb_id,
            top_k=top_k,
        )

    def get_embedding_candidates(
        self,
        tmdb_id: int,
        top_k: int = 20,
    ) -> list[dict]:

        movie = next(
            (
                movie
                for movie in self.tfidf.movies
                if movie["id"] == tmdb_id
            ),
            None,
        )

        if movie is None:
            raise ValueError(
                f"Movie {tmdb_id} not found."
            )

        title = movie.get(
            "title",
            "",
        )

        overview = movie.get(
            "overview",
            "",
        )

        query = (
            f"{title}. {overview}"
        ).strip()

        results = self.embeddings.search(
            query,
            top_k=top_k + 1,
        )

        return [
            result
            for result in results
            if result["tmdb_id"] != tmdb_id
        ][:top_k]

    # ========================================================
    # TEXT → MOVIE
    # ========================================================

    def get_tfidf_text_candidates(
        self,
        query: str,
        top_k: int = 20,
    ) -> list[dict]:

        return self.tfidf.recommend_from_text(
            query,
            top_k=top_k,
        )

    def get_embedding_text_candidates(
        self,
        query: str,
        top_k: int = 20,
    ) -> list[dict]:

        if not query or not query.strip():
            raise ValueError(
                "Query cannot be empty."
            )

        return self.embeddings.search(
            query,
            top_k=top_k,
        )

    def recommend(
        self,
        tmdb_id: int,
        top_k: int = 10,
        candidate_k: int = 30,
    ) -> list[dict]:
        """
        Hybrid movie-to-movie recommendation.

        Retrieves candidates from TF-IDF and embeddings,
        then combines their rankings using RRF.
        """

        if top_k <= 0:
            return []

        if candidate_k <= 0:
            raise ValueError(
                "candidate_k must be greater than 0."
            )

        tfidf_candidates = (
            self.get_tfidf_candidates(
                tmdb_id,
                top_k=candidate_k,
            )
        )

        embedding_candidates = (
            self.get_embedding_candidates(
                tmdb_id,
                top_k=candidate_k,
            )
        )

        results = self.ranker.rank(
            tfidf_candidates,
            embedding_candidates,
            top_k=top_k,
        )

        return results


    def recommend_from_text(
        self,
        query: str,
        top_k: int = 10,
        candidate_k: int = 30,
    ) -> list[dict]:
        """
        Hybrid text-to-movie recommendation.

        Retrieves candidates from TF-IDF and embeddings,
        then combines their rankings using RRF.
        """

        if not query or not query.strip():
            raise ValueError(
                "Query cannot be empty."
            )

        if top_k <= 0:
            return []

        if candidate_k <= 0:
            raise ValueError(
                "candidate_k must be greater than 0."
            )

        tfidf_candidates = (
            self.get_tfidf_text_candidates(
                query,
                top_k=candidate_k,
            )
        )

        embedding_candidates = (
            self.get_embedding_text_candidates(
                query,
                top_k=candidate_k,
            )
        )

        results = self.ranker.rank(
            tfidf_candidates,
            embedding_candidates,
            top_k=top_k,
        )

        return results


if __name__ == "__main__":

    recommender = (
        HybridRecommender()
    )

    print()

    print(
        f"TF-IDF movies: "
        f"{len(recommender.tfidf.movies)}"
    )

    print(
        f"Embedding movies: "
        f"{len(recommender.embeddings.movie_ids)}"
    )