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

from src.recommendation.hybrid_recommender import (
    HybridRecommender,
)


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


EXPECTED_MOVIE_RESULTS = {
    157336: {
        274870,
        49047,
        62,
        286217,
        687163,
    },

    155: {
        49026,
        272,
        77,
        75780,
    },

    238: {
        240,
        242,
        769,
        592,
        28,
    },

    324857: {
        911916,
        569094,
        557,
        558,
        315635,
    },
}


EXPECTED_TEXT_RESULTS = {
    "science fiction space survival": {
        49047,
        157336,
        286217,
        62,
        760873,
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
    k: int = 5,
) -> float:

    if not results:
        return 0.0

    top_k = results[:k]

    hits = sum(
        1
        for result in top_k
        if int(result["tmdb_id"]) in expected
    )

    return hits / k


def build_title_lookup(
    movies: list[dict],
) -> dict[int, str]:

    return {
        int(movie["id"]): movie.get(
            "title",
            "Unknown",
        )
        for movie in movies
    }


def print_results(
    results: list[dict],
    title_lookup: dict[int, str],
    k: int = 5,
) -> None:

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
            title = title_lookup.get(
                tmdb_id,
                "Unknown",
            )

        score = result.get(
            "similarity",
            result.get(
                "hybrid_score",
                0.0,
            ),
        )

        print(
            f"{rank:2d}. "
            f"{tmdb_id:7d}  "
            f"{title[:42]:42s} "
            f"score={score:.4f}"
        )


# ============================================================
# MOVIE BENCHMARK
# ============================================================

def benchmark_movie_cases(
    tfidf: ContentBasedRecommender,
    embeddings: VectorSearch,
    hybrid: HybridRecommender,
) -> list[dict]:

    print()
    print("=" * 80)
    print("MOVIE → MOVIE BENCHMARK")
    print("=" * 80)

    results_summary = []

    title_lookup = build_title_lookup(
        tfidf.movies
    )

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
        )

        # ----------------------------------------------------
        # EMBEDDINGS
        # ----------------------------------------------------

        movie = next(
            movie
            for movie in tfidf.movies
            if int(movie["id"]) == tmdb_id
        )

        query = (
            f"{movie.get('title', '')}. "
            f"{movie.get('overview', '')}"
        ).strip()

        start = time.perf_counter()

        embedding_results = embeddings.search(
            query,
            top_k=11,
        )

        embedding_results = [
            result
            for result in embedding_results
            if int(result["tmdb_id"]) != tmdb_id
        ][:10]

        embedding_time = (
            time.perf_counter()
            - start
        )

        embedding_p5 = precision_at_k(
            embedding_results,
            expected,
        )

        # ----------------------------------------------------
        # HYBRID
        # ----------------------------------------------------

        start = time.perf_counter()

        hybrid_results = hybrid.recommend(
            tmdb_id,
            top_k=10,
            candidate_k=30,
        )

        hybrid_time = (
            time.perf_counter()
            - start
        )

        hybrid_p5 = precision_at_k(
            hybrid_results,
            expected,
        )

        # ----------------------------------------------------
        # OUTPUT
        # ----------------------------------------------------

        print(
            f"\nTF-IDF       P@5={tfidf_p5:.2f} "
            f"time={tfidf_time:.4f}s"
        )

        print_results(
            tfidf_results,
            title_lookup,
        )

        print(
            f"\nEmbeddings   P@5={embedding_p5:.2f} "
            f"time={embedding_time:.4f}s"
        )

        print_results(
            embedding_results,
            title_lookup,
        )

        print(
            f"\nHybrid       P@5={hybrid_p5:.2f} "
            f"time={hybrid_time:.4f}s"
        )

        print_results(
            hybrid_results,
            title_lookup,
        )

        results_summary.append(
            {
                "case": movie_name,
                "tfidf": tfidf_p5,
                "embedding": embedding_p5,
                "hybrid": hybrid_p5,
            }
        )

    return results_summary


# ============================================================
# TEXT BENCHMARK
# ============================================================

def benchmark_text_cases(
    tfidf: ContentBasedRecommender,
    embeddings: VectorSearch,
    hybrid: HybridRecommender,
) -> list[dict]:

    print()
    print("=" * 80)
    print("TEXT → MOVIE BENCHMARK")
    print("=" * 80)

    results_summary = []

    title_lookup = build_title_lookup(
        tfidf.movies
    )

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
        )

        # ----------------------------------------------------
        # HYBRID
        # ----------------------------------------------------

        start = time.perf_counter()

        hybrid_results = (
            hybrid.recommend_from_text(
                query,
                top_k=10,
                candidate_k=30,
            )
        )

        hybrid_time = (
            time.perf_counter()
            - start
        )

        hybrid_p5 = precision_at_k(
            hybrid_results,
            expected,
        )

        # ----------------------------------------------------
        # OUTPUT
        # ----------------------------------------------------

        print(
            f"\nTF-IDF       P@5={tfidf_p5:.2f} "
            f"time={tfidf_time:.4f}s"
        )

        print_results(
            tfidf_results,
            title_lookup,
        )

        print(
            f"\nEmbeddings   P@5={embedding_p5:.2f} "
            f"time={embedding_time:.4f}s"
        )

        print_results(
            embedding_results,
            title_lookup,
        )

        print(
            f"\nHybrid       P@5={hybrid_p5:.2f} "
            f"time={hybrid_time:.4f}s"
        )

        print_results(
            hybrid_results,
            title_lookup,
        )

        results_summary.append(
            {
                "case": query,
                "tfidf": tfidf_p5,
                "embedding": embedding_p5,
                "hybrid": hybrid_p5,
            }
        )

    return results_summary


# ============================================================
# SUMMARY
# ============================================================

def print_summary(
    movie_results: list[dict],
    text_results: list[dict],
) -> None:

    print()
    print("=" * 80)
    print("BENCHMARK SUMMARY")
    print("=" * 80)

    print()
    print("MOVIE → MOVIE")
    print("-" * 80)

    print(
        f"TF-IDF average P@5:      "
        f"{np.mean([r['tfidf'] for r in movie_results]):.3f}"
    )

    print(
        f"Embeddings average P@5:  "
        f"{np.mean([r['embedding'] for r in movie_results]):.3f}"
    )

    print(
        f"Hybrid average P@5:      "
        f"{np.mean([r['hybrid'] for r in movie_results]):.3f}"
    )

    print()
    print("TEXT → MOVIE")
    print("-" * 80)

    print(
        f"TF-IDF average P@5:      "
        f"{np.mean([r['tfidf'] for r in text_results]):.3f}"
    )

    print(
        f"Embeddings average P@5:  "
        f"{np.mean([r['embedding'] for r in text_results]):.3f}"
    )

    print(
        f"Hybrid average P@5:      "
        f"{np.mean([r['hybrid'] for r in text_results]):.3f}"
    )

    print()
    print("OVERALL")
    print("-" * 80)

    tfidf_all = [
        r["tfidf"]
        for r in movie_results
        + text_results
    ]

    embedding_all = [
        r["embedding"]
        for r in movie_results
        + text_results
    ]

    hybrid_all = [
        r["hybrid"]
        for r in movie_results
        + text_results
    ]

    print(
        f"TF-IDF average P@5:      "
        f"{np.mean(tfidf_all):.3f}"
    )

    print(
        f"Embeddings average P@5:  "
        f"{np.mean(embedding_all):.3f}"
    )

    print(
        f"Hybrid average P@5:      "
        f"{np.mean(hybrid_all):.3f}"
    )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    print("=" * 80)
    print("HYBRID RECOMMENDATION BENCHMARK")
    print("=" * 80)

    print()
    print("Loading TF-IDF...")

    tfidf = ContentBasedRecommender()

    print()
    print("Loading embeddings...")

    embeddings = VectorSearch()

    print()
    print("Loading hybrid recommender...")

    hybrid = HybridRecommender()

    movie_results = benchmark_movie_cases(
        tfidf,
        embeddings,
        hybrid,
    )

    text_results = benchmark_text_cases(
        tfidf,
        embeddings,
        hybrid,
    )

    print_summary(
        movie_results,
        text_results,
    )

    print()
    print("=" * 80)
    print("BENCHMARK COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()