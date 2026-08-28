from pathlib import Path
import sys
import time

import numpy as np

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


# ============================================================
# TEST CASES
# ============================================================

MOVIE_CASES = {
    "Interstellar": 157336,
    "The Dark Knight": 155,
    "The Godfather": 238,
    "Spider-Man: Into the Spider-Verse": 324857,
}


TEXT_CASES = [
    "science fiction space survival",
    "psychological thriller",
    "romantic comedy",
    "war movie",
    "animated fantasy adventure",
]


# Movies that we consider obviously relevant for
# the corresponding test cases.
#
# This is NOT a production evaluation dataset.
# It is a small sanity benchmark.

EXPECTED_MOVIE_RESULTS = {
    157336: {
        274870,   # Passengers
        49047,    # Gravity
        62,       # 2001
        286217,   # The Martian
        687163,   # Project Hail Mary
    },

    155: {
        49026,    # Dark Knight Rises
        272,      # Batman Begins
        77,       # Memento
        75780,    # Jack Reacher
    },

    238: {
        240,      # Godfather II
        242,      # Godfather III
        769,      # GoodFellas
        592,      # The Conversation
        28,       # Apocalypse Now
    },

    324857: {
        911916,   # Beyond Spider-Verse
        569094,   # Across Spider-Verse
        557,      # Spider-Man
        558,      # Spider-Man 2
        315635,   # Homecoming
    },
}


EXPECTED_TEXT_RESULTS = {
    "science fiction space survival": {
        49047,     # Gravity
        157336,    # Interstellar
        286217,    # The Martian
        62,        # 2001
        760873,    # The Colony
    },

    "psychological thriller": {
        10664,
        18912,
        1359,
        8329,
    },

    "romantic comedy": {
        1824,
        11686,
    },

    "war movie": {
        228150,
        11202,
    },

    "animated fantasy adventure": {
        38757,
        647,
        330457,
    },
}


# ============================================================
# HELPERS
# ============================================================

def precision_at_k(
    results: list[dict],
    expected: set[int],
    k: int,
) -> float:

    if k <= 0:
        return 0.0

    top_k = results[:k]

    if not top_k:
        return 0.0

    hits = sum(
        1
        for result in top_k
        if result["tmdb_id"] in expected
    )

    return hits / k


def print_results(
    results: list[dict],
    k: int = 5,
    movies: list[dict] | None = None,
) -> None:

    title_by_id = {}

    if movies is not None:
        title_by_id = {
            int(movie["id"]): movie.get(
                "title",
                "",
            )
            for movie in movies
        }

    for rank, result in enumerate(
        results[:k],
        start=1,
    ):

        tmdb_id = int(
            result["tmdb_id"]
        )

        title = result.get(
            "title"
        )

        if not title:
            title = title_by_id.get(
                tmdb_id,
                "Unknown",
            )

        similarity = result.get(
            "similarity",
            0.0,
        )

        print(
            f"{rank:2d}. "
            f"{tmdb_id:7d}  "
            f"{title[:42]:42s}  "
            f"similarity="
            f"{similarity:.4f}"
        )


# ============================================================
# MOVIE BENCHMARK
# ============================================================

def benchmark_movie_cases(
    tfidf: ContentBasedRecommender,
    embeddings: VectorSearch,
) -> None:

    print()
    print("=" * 80)
    print("MOVIE → MOVIE BENCHMARK")
    print("=" * 80)

    tfidf_scores = []
    embedding_scores = []

    for movie_name, tmdb_id in MOVIE_CASES.items():

        print()
        print("-" * 80)
        print(movie_name)
        print("-" * 80)

        expected = EXPECTED_MOVIE_RESULTS[
            tmdb_id
        ]

        # ----------------------------------------------------
        # TF-IDF
        # ----------------------------------------------------

        start = time.perf_counter()

        tfidf_results = tfidf.recommend(
            tmdb_id,
            top_k=10,
        )

        tfidf_time = (
            time.perf_counter()
            - start
        )

        tfidf_p5 = precision_at_k(
            tfidf_results,
            expected,
            5,
        )

        # ----------------------------------------------------
        # EMBEDDINGS
        # ----------------------------------------------------

        movie = next(
            movie
            for movie in tfidf.movies
            if movie["id"] == tmdb_id
        )

        query_text = (
            movie.get("title", "")
            + ". "
            + movie.get("overview", "")
        )

        start = time.perf_counter()

        embedding_results = (
            embeddings.search(
                query_text,
                top_k=10,
            )
        )

        embedding_time = (
            time.perf_counter()
            - start
        )

        embedding_p5 = precision_at_k(
            embedding_results,
            expected,
            5,
        )

        print(
            f"\nTF-IDF     P@5={tfidf_p5:.2f} "
            f"time={tfidf_time:.4f}s"
        )

        print_results(
            tfidf_results,
            5,
            tfidf.movies,
        )

        print(
            f"\nEmbedding  P@5={embedding_p5:.2f} "
            f"time={embedding_time:.4f}s"
        )

        print_results(
            embedding_results,
            5,
            tfidf.movies,
        )

        tfidf_scores.append(
            tfidf_p5
        )

        embedding_scores.append(
            embedding_p5
        )

    print()
    print("=" * 80)
    print("MOVIE BENCHMARK SUMMARY")
    print("=" * 80)

    print(
        f"TF-IDF average P@5:     "
        f"{np.mean(tfidf_scores):.3f}"
    )

    print(
        f"Embedding average P@5:  "
        f"{np.mean(embedding_scores):.3f}"
    )


# ============================================================
# TEXT BENCHMARK
# ============================================================

def benchmark_text_cases(
    tfidf: ContentBasedRecommender,
    embeddings: VectorSearch,
) -> None:

    print()
    print("=" * 80)
    print("TEXT → MOVIE BENCHMARK")
    print("=" * 80)

    tfidf_scores = []
    embedding_scores = []

    for query in TEXT_CASES:

        print()
        print("-" * 80)
        print(
            f'Query: "{query}"'
        )
        print("-" * 80)

        expected = EXPECTED_TEXT_RESULTS[
            query
        ]

        # ----------------------------------------------------
        # TF-IDF
        # ----------------------------------------------------

        start = time.perf_counter()

        tfidf_results = (
            tfidf.recommend_from_text(
                query,
                top_k=10,
            )
        )

        tfidf_time = (
            time.perf_counter()
            - start
        )

        tfidf_p5 = precision_at_k(
            tfidf_results,
            expected,
            5,
        )

        # ----------------------------------------------------
        # EMBEDDINGS
        # ----------------------------------------------------

        start = time.perf_counter()

        embedding_results = (
            embeddings.search(
                query,
                top_k=10,
            )
        )

        embedding_time = (
            time.perf_counter()
            - start
        )

        embedding_p5 = precision_at_k(
            embedding_results,
            expected,
            5,
        )

        print(
            f"\nTF-IDF     P@5={tfidf_p5:.2f} "
            f"time={tfidf_time:.4f}s"
        )

        print_results(
            tfidf_results,
            5,
            tfidf.movies,
        )

        print(
            f"\nEmbedding  P@5={embedding_p5:.2f} "
            f"time={embedding_time:.4f}s"
        )

        print_results(
            embedding_results,
            5,
            tfidf.movies,
        )

        tfidf_scores.append(
            tfidf_p5
        )

        embedding_scores.append(
            embedding_p5
        )

    print()
    print("=" * 80)
    print("TEXT BENCHMARK SUMMARY")
    print("=" * 80)

    print(
        f"TF-IDF average P@5:     "
        f"{np.mean(tfidf_scores):.3f}"
    )

    print(
        f"Embedding average P@5:  "
        f"{np.mean(embedding_scores):.3f}"
    )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    print("=" * 80)
    print("CONTENT-BASED BENCHMARK")
    print("=" * 80)

    print()
    print("Loading TF-IDF recommender...")

    tfidf = ContentBasedRecommender()

    print(
        f"TF-IDF movies: "
        f"{len(tfidf.movies)}"
    )

    print()
    print("Loading embedding search...")

    embeddings = VectorSearch()

    print(
        f"Embedding movies: "
        f"{len(embeddings.movie_ids)}"
    )

    benchmark_movie_cases(
        tfidf,
        embeddings,
    )

    benchmark_text_cases(
        tfidf,
        embeddings,
    )

    print()
    print("=" * 80)
    print("BENCHMARK COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()