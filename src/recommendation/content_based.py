import json
import re
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"

DETAILS_PATH = (
    DATA_DIR
    / "raw"
    / "tmdb_movie_details.jsonl"
)


class ContentBasedRecommender:
    """
    Content-based movie recommender.

    V2 representation:
        - title
        - overview
        - genres
        - keywords
        - director

    Different fields use separate TF-IDF vectorizers,
    allowing us to control their relative importance.
    """

    def __init__(
        self,
        details_path: Path = DETAILS_PATH,
        movies: list[dict] | None = None,
    ):

        self.details_path = details_path

        self.movies: list[dict] = []
        self.movie_ids: list[int] = []
        self.id_to_index: dict[int, int] = {}

        self.title_vectorizer = None
        self.overview_vectorizer = None
        self.genre_vectorizer = None
        self.keyword_vectorizer = None
        self.director_vectorizer = None

        self.matrix = None

        if movies is None:
            self._load_movies()
        else:
            self.movies = list(movies)
        self._index_ids()
        self._build_model()

    # ========================================================
    # DATA LOADING
    # ========================================================

    def _load_movies(self) -> None:

        if not self.details_path.exists():
            raise FileNotFoundError(
                f"Movie details not found: "
                f"{self.details_path}"
            )

        with self.details_path.open(
            "r",
            encoding="utf-8",
        ) as file:

            for line_number, line in enumerate(
                file,
                start=1,
            ):

                line = line.strip()

                if not line:
                    continue

                try:
                    movie = json.loads(line)

                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"Invalid JSON at line "
                        f"{line_number}"
                    ) from error

                if "id" not in movie:
                    raise ValueError(
                        f"Movie at line "
                        f"{line_number} "
                        f"has no TMDB ID."
                    )

                self.movies.append(movie)

    def _index_ids(self) -> None:

        self.movie_ids = [
            movie["id"]
            for movie in self.movies
        ]

        if len(self.movie_ids) != len(
            set(self.movie_ids)
        ):
            raise ValueError(
                "Duplicate TMDB IDs found."
            )

        self.id_to_index = {
            tmdb_id: index
            for index, tmdb_id in enumerate(
                self.movie_ids
            )
        }

    # ========================================================
    # TEXT PROCESSING
    # ========================================================

    @staticmethod
    def _clean_text(
        text,
    ) -> str:

        if not text:
            return ""

        text = str(text)

        text = re.sub(
            r"\s+",
            " ",
            text,
        )

        return text.strip()

    @staticmethod
    def _get_genres(
        movie: dict,
    ) -> list[str]:

        return [
            genre["name"]
            for genre in movie.get(
                "genres",
                [],
            )
            if genre.get("name")
        ]

    @staticmethod
    def _get_keywords(
        movie: dict,
    ) -> list[str]:

        keywords = (
            movie
            .get("keywords", {})
            .get("keywords", [])
        )

        return [
            keyword["name"]
            for keyword in keywords
            if keyword.get("name")
        ]

    @staticmethod
    def _get_directors(
        movie: dict,
    ) -> list[str]:

        crew = (
            movie
            .get("credits", {})
            .get("crew", [])
        )

        return [
            person["name"]
            for person in crew
            if person.get("job") in ("Director", "Creator")
            and person.get("name")
        ]

    # ========================================================
    # DOCUMENT FIELDS
    # ========================================================

    def _build_fields(
        self,
        movie: dict,
    ) -> dict[str, str]:

        title = self._clean_text(
            movie.get("title")
        )

        overview = self._clean_text(
            movie.get("overview")
        )

        genres = self._get_genres(
            movie
        )

        keywords = self._get_keywords(
            movie
        )

        directors = self._get_directors(
            movie
        )

        return {
            "title": title,
            "overview": overview,
            "genres": " ".join(
                genres
            ),
            "keywords": " ".join(
                keywords
            ),
            "director": " ".join(
                directors
            ),
        }

    # ========================================================
    # MODEL
    # ========================================================

    def _build_model(self) -> None:

        fields = [
            self._build_fields(movie)
            for movie in self.movies
        ]

        titles = [
            field["title"]
            for field in fields
        ]

        overviews = [
            field["overview"]
            for field in fields
        ]

        genres = [
            field["genres"]
            for field in fields
        ]

        keywords = [
            field["keywords"]
            for field in fields
        ]

        directors = [
            field["director"]
            for field in fields
        ]

        # ----------------------------------------------------
        # TITLE
        # ----------------------------------------------------

        self.title_vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True,
        )

        title_matrix = (
            self.title_vectorizer.fit_transform(
                titles
            )
        )

        # ----------------------------------------------------
        # OVERVIEW
        # ----------------------------------------------------

        self.overview_vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95,
            sublinear_tf=True,
        )

        overview_matrix = (
            self.overview_vectorizer.fit_transform(
                overviews
            )
        )

        # ----------------------------------------------------
        # GENRES
        # ----------------------------------------------------

        self.genre_vectorizer = TfidfVectorizer(
            lowercase=True,
            token_pattern=r"(?u)\b\w[\w&-]*\b",
            min_df=1,
        )

        genre_matrix = (
            self.genre_vectorizer.fit_transform(
                genres
            )
        )

        # ----------------------------------------------------
        # KEYWORDS
        # ----------------------------------------------------

        self.keyword_vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            min_df=2,
            sublinear_tf=True,
        )

        keyword_matrix = (
            self.keyword_vectorizer.fit_transform(
                keywords
            )
        )

        # ----------------------------------------------------
        # DIRECTORS
        # ----------------------------------------------------

        self.director_vectorizer = TfidfVectorizer(
            lowercase=True,
            token_pattern=r"(?u)\b\w[\w&'-]*\b",
            min_df=1,
        )

        director_matrix = (
            self.director_vectorizer.fit_transform(
                directors
            )
        )

        # ----------------------------------------------------
        # FIELD WEIGHTS
        # ----------------------------------------------------

        title_weight = 1.5
        overview_weight = 1.0
        genre_weight = 2.0
        keyword_weight = 1.5
        director_weight = 2.0

        title_matrix = (
            title_matrix
            * title_weight
        )

        overview_matrix = (
            overview_matrix
            * overview_weight
        )

        genre_matrix = (
            genre_matrix
            * genre_weight
        )

        keyword_matrix = (
            keyword_matrix
            * keyword_weight
        )

        director_matrix = (
            director_matrix
            * director_weight
        )

        # ----------------------------------------------------
        # COMBINED MATRIX
        # ----------------------------------------------------

        self.matrix = hstack(
            [
                title_matrix,
                overview_matrix,
                genre_matrix,
                keyword_matrix,
                director_matrix,
            ],
            format="csr",
        )

    # ========================================================
    # MOVIE RECOMMENDATIONS
    # ========================================================

    def recommend(
        self,
        tmdb_id: int,
        top_k: int = 10,
    ) -> list[dict]:
        """
        Recommend movies similar to a given movie.
        """

        if top_k <= 0:
            raise ValueError(
                "top_k must be greater than zero."
            )

        if tmdb_id not in self.id_to_index:
            raise ValueError(
                f"Movie {tmdb_id} "
                f"not found."
            )

        movie_index = self.id_to_index[
            tmdb_id
        ]

        movie_vector = self.matrix[
            movie_index
        ]

        similarities = cosine_similarity(
            movie_vector,
            self.matrix,
        ).flatten()

        similarities[
            movie_index
        ] = -1.0

        top_indices = np.argsort(
            similarities
        )[::-1][:top_k]

        results = []

        for index in top_indices:

            movie = self.movies[index]

            results.append(
                {
                    "tmdb_id": int(
                        movie["id"]
                    ),
                    "title": movie.get(
                        "title",
                        "",
                    ),
                    "similarity": float(
                        similarities[index]
                    ),
                }
            )

        return results

    # ========================================================
    # TEXT RECOMMENDATIONS
    # ========================================================

    def recommend_from_text(
        self,
        query: str,
        top_k: int = 10,
    ) -> list[dict]:
        """
        Recommend movies based on free text.

        The query is represented across the same semantic
        fields used by the movie representation.
        """

        if not query or not query.strip():
            raise ValueError(
                "Query cannot be empty."
            )

        if top_k <= 0:
            raise ValueError(
                "top_k must be greater than zero."
            )

        query = self._clean_text(query)

        # --------------------------------------------------------
        # Build query representation
        # --------------------------------------------------------

        title_query = (
            self.title_vectorizer.transform(
                [query]
            )
        )

        overview_query = (
            self.overview_vectorizer.transform(
                [query]
            )
        )

        genre_query = (
            self.genre_vectorizer.transform(
                [query]
            )
        )

        keyword_query = (
            self.keyword_vectorizer.transform(
                [query]
            )
        )

        director_query = (
            self.director_vectorizer.transform(
                [query]
            )
        )

        # --------------------------------------------------------
        # Apply exactly the same field weights
        # used when building movie representations.
        # --------------------------------------------------------

        title_weight = 1.5
        overview_weight = 1.0
        genre_weight = 2.0
        keyword_weight = 1.5
        director_weight = 2.0

        title_query = (
            title_query
            * title_weight
        )

        overview_query = (
            overview_query
            * overview_weight
        )

        genre_query = (
            genre_query
            * genre_weight
        )

        keyword_query = (
            keyword_query
            * keyword_weight
        )

        director_query = (
            director_query
            * director_weight
        )

        # --------------------------------------------------------
        # Combine query fields
        # --------------------------------------------------------

        query_vector = hstack(
            [
                title_query,
                overview_query,
                genre_query,
                keyword_query,
                director_query,
            ],
            format="csr",
        )

        # --------------------------------------------------------
        # Similarity
        # --------------------------------------------------------

        similarities = cosine_similarity(
            query_vector,
            self.matrix,
        ).flatten()

        top_indices = np.argsort(
            similarities
        )[::-1][:top_k]

        results = []

        for index in top_indices:

            movie = self.movies[index]

            results.append(
                {
                    "tmdb_id": int(
                        movie["id"]
                    ),
                    "title": movie.get(
                        "title",
                        "",
                    ),
                    "similarity": float(
                        similarities[index]
                    ),
                }
            )

        return results


if __name__ == "__main__":

    recommender = (
        ContentBasedRecommender()
    )

    print(
        f"Movies loaded: "
        f"{len(recommender.movies)}"
    )

    print(
        f"Combined matrix shape: "
        f"{recommender.matrix.shape}"
    )