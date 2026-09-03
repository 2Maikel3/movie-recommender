from pathlib import Path
import sys
import time

import numpy as np

from src.recommendation.adaptive_recommender import (
    AdaptiveRecommender,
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

from src.recommendation.hybrid_recommender import (
    HybridRecommender,
)

from src.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k,
)


# ============================================================
# DATASET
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
# METRIC CALCULATION
# ============================================================

def calculate_metrics(
    results: list[dict],
    expected: set[int],
    k: int = 5,
) -> dict:

    return {
        "precision": precision_at_k(
            results,
            expected,
            k,
        ),

        "recall": recall_at_k(
            results,
            expected,
            k,
        ),

        "mrr": reciprocal_rank(
            results,
            expected,
        ),

        "ndcg": ndcg_at_k(
            results,
            expected,
            k,
        ),
    }


# ============================================================
# RESULT STORAGE
# ============================================================

def add_result(
    storage: dict,
    model: str,
    metrics: dict,
    elapsed: float,
) -> None:

    storage[model].append(
        {
            **metrics,
            "time": elapsed,
        }
    )


# ============================================================
# MOVIE → MOVIE
# ============================================================

def evaluate_movie_cases(
    tfidf,
    embeddings,
    hybrid,
    adaptive,
    results_storage,
) -> None:

    print()
    print("=" * 80)
    print("MOVIE → MOVIE EVALUATION")
    print("=" * 80)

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

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            tfidf_results,
            expected,
        )

        add_result(
            results_storage,
            "TF-IDF",
            metrics,
            elapsed,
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

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            embedding_results,
            expected,
        )

        add_result(
            results_storage,
            "Embeddings",
            metrics,
            elapsed,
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

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            hybrid_results,
            expected,
        )

        add_result(
            results_storage,
            "Hybrid",
            metrics,
            elapsed,
        )

        # ----------------------------------------------------
        # ADAPTIVE
        # ----------------------------------------------------

        start = time.perf_counter()

        adaptive_results = adaptive.recommend(
            tmdb_id,
            top_k=10,
            candidate_k=30,
        )

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            adaptive_results,
            expected,
        )

        add_result(
            results_storage,
            "Adaptive",
            metrics,
            elapsed,
        )
        
        print(
            f"{'Model':<15}"
            f"{'P@5':>8}"
            f"{'R@5':>8}"
            f"{'MRR':>8}"
            f"{'NDCG@5':>10}"
        )

        print("-" * 55)

        for model, result_list in results_storage.items():

            metrics = result_list[-1]

            print(
                f"{model:<15}"
                f"{metrics['precision']:>8.3f}"
                f"{metrics['recall']:>8.3f}"
                f"{metrics['mrr']:>8.3f}"
                f"{metrics['ndcg']:>10.3f}"
            )


# ============================================================
# TEXT → MOVIE
# ============================================================

def evaluate_text_cases(
    tfidf,
    embeddings,
    hybrid,
    adaptive,
    results_storage,
) -> None:

    print()
    print("=" * 80)
    print("TEXT → MOVIE EVALUATION")
    print("=" * 80)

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

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            tfidf_results,
            expected,
        )

        add_result(
            results_storage,
            "TF-IDF",
            metrics,
            elapsed,
        )

        # ----------------------------------------------------
        # EMBEDDINGS
        # ----------------------------------------------------

        start = time.perf_counter()

        embedding_results = embeddings.search(
            query,
            top_k=10,
        )

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            embedding_results,
            expected,
        )

        add_result(
            results_storage,
            "Embeddings",
            metrics,
            elapsed,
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

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            hybrid_results,
            expected,
        )

        add_result(
            results_storage,
            "Hybrid",
            metrics,
            elapsed,
        )

        # ----------------------------------------------------
        # ADAPTIVE
        # ----------------------------------------------------

        start = time.perf_counter()

        adaptive_results = (
            adaptive.recommend_from_text(
                query,
                top_k=10,
                candidate_k=30,
            )
        )

        elapsed = (
            time.perf_counter()
            - start
        )

        metrics = calculate_metrics(
            adaptive_results,
            expected,
        )

        add_result(
            results_storage,
            "Adaptive",
            metrics,
            elapsed,
        )

        print(
            f"{'Model':<15}"
            f"{'P@5':>8}"
            f"{'R@5':>8}"
            f"{'MRR':>8}"
            f"{'NDCG@5':>10}"
        )

        print("-" * 55)

        for model, result_list in results_storage.items():

            # Find the latest result belonging
            # to this query.
            #
            # Since every model contributes exactly
            # one result per query, the latest entry
            # is the correct one.

            metrics = result_list[-1]

            print(
                f"{model:<15}"
                f"{metrics['precision']:>8.3f}"
                f"{metrics['recall']:>8.3f}"
                f"{metrics['mrr']:>8.3f}"
                f"{metrics['ndcg']:>10.3f}"
            )


# ============================================================
# SUMMARY
# ============================================================

def print_summary(
    storage: dict,
) -> None:

    print()
    print("=" * 80)
    print("FINAL EVALUATION")
    print("=" * 80)

    print()
    print(
        f"{'Model':<15}"
        f"{'P@5':>10}"
        f"{'R@5':>10}"
        f"{'MRR':>10}"
        f"{'NDCG@5':>10}"
        f"{'Time':>12}"
    )

    print("-" * 70)

    for model, results in storage.items():

        if not results:
            continue

        print(
            f"{model:<15}"
            f"{np.mean([r['precision'] for r in results]):>10.3f}"
            f"{np.mean([r['recall'] for r in results]):>10.3f}"
            f"{np.mean([r['mrr'] for r in results]):>10.3f}"
            f"{np.mean([r['ndcg'] for r in results]):>10.3f}"
            f"{np.mean([r['time'] for r in results]):>12.4f}s"
        )


# ============================================================
# MAIN
# ============================================================

def main() -> None:

    print("=" * 80)
    print("RECOMMENDER EVALUATION")
    print("=" * 80)

    print()
    print("Loading TF-IDF...")

    tfidf = ContentBasedRecommender()

    print()
    print("Loading embeddings...")

    embeddings = VectorSearch()

    print()
    print("Loading hybrid...")

    hybrid = HybridRecommender()

    print()
    print("Loading adaptive...")

    adaptive = AdaptiveRecommender()

    results_storage = {
        "TF-IDF": [],
        "Embeddings": [],
        "Hybrid": [],
        "Adaptive": [],
    }

    evaluate_movie_cases(
        tfidf,
        embeddings,
        hybrid,
        adaptive,
        results_storage,
    )

    evaluate_text_cases(
        tfidf,
        embeddings,
        hybrid,
        adaptive,
        results_storage,
    )

    print_summary(
        results_storage
    )

    print()
    print("=" * 80)
    print("EVALUATION COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()