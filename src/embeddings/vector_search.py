import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer
from src.database.database import get_connection

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"

EMBEDDINGS_DIR = DATA_DIR / "embeddings"

EMBEDDINGS_PATH = (
    EMBEDDINGS_DIR / "movie_embeddings.npy"
)

IDS_PATH = (
    EMBEDDINGS_DIR / "movie_ids.npy"
)

METADATA_PATH = (
    EMBEDDINGS_DIR / "embedding_metadata.json"
)

MODEL_NAME = (
    "sentence-transformers/all-MiniLM-L6-v2"
)


class VectorSearch:
    """
    Semantic search over movie embeddings.

    Embeddings are normalized, therefore cosine
    similarity is equivalent to the dot product.
    """

    def __init__(
        self,
        embeddings_path: Path = EMBEDDINGS_PATH,
        ids_path: Path = IDS_PATH,
        metadata_path: Path = METADATA_PATH,
    ):

        self.embeddings = np.load(
            embeddings_path
        )

        self.movie_ids = np.load(
            ids_path
        )

        metadata = json.loads(
            metadata_path.read_text(
                encoding="utf-8"
            )
        )

        self.model_name = metadata[
            "model"
        ]

        self.embedding_dimension = metadata[
            "embedding_dimension"
        ]

        self.model = SentenceTransformer(
            self.model_name
        )
        self.movie_titles = self._load_movie_titles()

        self._validate()

    def _load_movie_titles(self) -> dict[int, str]:
        """
        Load movie titles from the catalog.
        """

        with get_connection() as connection:

            rows = connection.execute(
                """
                SELECT
                    tmdb_id,
                    title_en,
                    title_original
                FROM films
                """
            ).fetchall()

        return {
            int(row["tmdb_id"]): (
                row["title_en"]
                or row["title_original"]
                or ""
            )
            for row in rows
        }
    
    def _validate(self) -> None:

        if self.embeddings.ndim != 2:
            raise ValueError(
                "Embeddings must be 2-dimensional."
            )

        if len(self.embeddings) != len(
            self.movie_ids
        ):
            raise ValueError(
                "Embeddings and movie IDs "
                "must have the same length."
            )

        if self.embeddings.shape[1] != (
            self.embedding_dimension
        ):
            raise ValueError(
                "Embedding dimension does not "
                "match metadata."
            )

        if len(self.movie_ids) != len(
            np.unique(self.movie_ids)
        ):
            raise ValueError(
                "Duplicate movie IDs found."
            )

        if not np.isfinite(
            self.embeddings
        ).all():
            raise ValueError(
                "Embeddings contain NaN "
                "or infinite values."
            )

    def encode_query(
        self,
        query: str,
    ) -> np.ndarray:

        if not query or not query.strip():
            raise ValueError(
                "Query cannot be empty."
            )

        embedding = self.model.encode(
            query,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        return np.asarray(
            embedding,
            dtype=np.float32,
        )

    def search(
        self,
        query: str,
        top_k: int = 20,
    ) -> list[dict]:

        if top_k <= 0:
            raise ValueError(
                "top_k must be greater than zero."
            )

        query_embedding = self.encode_query(
            query
        )

        similarities = (
            self.embeddings
            @ query_embedding
        )

        top_k = min(
            top_k,
            len(similarities),
        )

        top_indices = np.argsort(
            similarities
        )[::-1][:top_k]

        results = []

        for index in top_indices:

            movie_id = int(
                self.movie_ids[index]
            )

            results.append(
                {
                    "tmdb_id": movie_id,
                    "title": self.movie_titles.get(
                        movie_id,
                        "",
                    ),
                    "similarity": float(
                        similarities[index]
                    ),
                }
            )

        return results