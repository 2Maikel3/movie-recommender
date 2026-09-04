import json
import time
from pathlib import Path


from src.evaluation.evaluation_dataset import (
    get_movie_cases,
    get_text_cases,
)

from src.evaluation.metrics import (
    evaluate,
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

from src.recommendation.adaptive_recommender import (
    AdaptiveRecommender,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RESULTS_DIR = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
)

RESULTS_PATH = (
    RESULTS_DIR
    / "final_results.json"
)

TOP_K = 5
CANDIDATE_K = 30


def average_metrics(
    metrics_list: list[dict],
) -> dict:

    if not metrics_list:
        return {
            "precision": None,
            "recall": None,
            "mrr": None,
            "ndcg": None,
        }

    return {
        metric: sum(
            result[metric]
            for result in metrics_list
        ) / len(metrics_list)
        for metric in (
            "precision",
            "recall",
            "mrr",
            "ndcg",
        )
    }


def evaluate_recommender(
    name: str,
    recommender,
) -> dict:

    print()
    print("=" * 70)
    print(name)
    print("=" * 70)

    movie_metrics = []
    text_metrics = []

    start_time = time.perf_counter()

    # ========================================================
    # MOVIE → MOVIE
    # ========================================================

    for case in get_movie_cases():

        if name == "TF-IDF":

            recommendations = (
                recommender.recommend(
                    int(case.query),
                    top_k=TOP_K,
                )
            )

        elif name == "Embeddings":

            continue

        elif name == "Hybrid":

            recommendations = (
                recommender.recommend(
                    int(case.query),
                    top_k=TOP_K,
                    candidate_k=CANDIDATE_K,
                )
            )

        elif name == "Adaptive":

            recommendations = (
                recommender.recommend(
                    int(case.query),
                    top_k=TOP_K,
                    candidate_k=CANDIDATE_K,
                )
            )

        else:
            raise ValueError(
                f"Unknown recommender: {name}"
            )

        metrics = evaluate(
            recommendations,
            case.expected,
            k=TOP_K,
        )

        movie_metrics.append(metrics)

    # ========================================================
    # TEXT → MOVIE
    # ========================================================

    for case in get_text_cases():

        if name == "TF-IDF":

            continue

        elif name == "Embeddings":

            recommendations = (
                recommender.search(
                    case.query,
                    top_k=TOP_K,
                )
            )

        elif name == "Hybrid":

            recommendations = (
                recommender.recommend_from_text(
                    case.query,
                    top_k=TOP_K,
                    candidate_k=CANDIDATE_K,
                )
            )

        elif name == "Adaptive":

            recommendations = (
                recommender.recommend_from_text(
                    case.query,
                    top_k=TOP_K,
                    candidate_k=CANDIDATE_K,
                )
            )

        else:
            raise ValueError(
                f"Unknown recommender: {name}"
            )

        metrics = evaluate(
            recommendations,
            case.expected,
            k=TOP_K,
        )

        text_metrics.append(metrics)

    # ========================================================
    # AGGREGATES
    # ========================================================

    movie_average = average_metrics(
        movie_metrics
    )

    text_average = average_metrics(
        text_metrics
    )

    global_metrics = average_metrics(
        movie_metrics + text_metrics
    )

    elapsed = (
        time.perf_counter()
        - start_time
    )

    # ========================================================
    # PRINT
    # ========================================================

    def format_metric(value):

        if value is None:
            return "N/A"

        return f"{value:.3f}"

    print(
        f"Movie → Movie | "
        f"P={format_metric(movie_average['precision'])} "
        f"R={format_metric(movie_average['recall'])} "
        f"MRR={format_metric(movie_average['mrr'])} "
        f"NDCG={format_metric(movie_average['ndcg'])}"
    )

    print(
        f"Text → Movie  | "
        f"P={format_metric(text_average['precision'])} "
        f"R={format_metric(text_average['recall'])} "
        f"MRR={format_metric(text_average['mrr'])} "
        f"NDCG={format_metric(text_average['ndcg'])}"
    )

    print(
        f"GLOBAL        | "
        f"P={format_metric(global_metrics['precision'])} "
        f"R={format_metric(global_metrics['recall'])} "
        f"MRR={format_metric(global_metrics['mrr'])} "
        f"NDCG={format_metric(global_metrics['ndcg'])}"
    )

    print(
        f"Time: {elapsed:.3f}s"
    )

    return {
        "name": name,
        "movie_to_movie": movie_average,
        "text_to_movie": text_average,
        "global": global_metrics,
        "time_seconds": elapsed,
    }


def save_results(
    results: list[dict],
) -> None:

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    payload = {
        "configuration": {
            "top_k": TOP_K,
            "candidate_k": CANDIDATE_K,
            "movie_cases": len(
                get_movie_cases()
            ),
            "text_cases": len(
                get_text_cases()
            ),
        },
        "models": results,
    }

    RESULTS_PATH.write_text(
        json.dumps(
            payload,
            indent=4,
        ),
        encoding="utf-8",
    )

    print()
    print(
        f"Results saved to: "
        f"{RESULTS_PATH}"
    )


def print_summary(
    results: list[dict],
) -> None:

    print()
    print()
    print("=" * 90)
    print("FINAL EVALUATION SUMMARY")
    print("=" * 90)

    print(
        f"{'Model':<15}"
        f"{'Precision':>12}"
        f"{'Recall':>12}"
        f"{'MRR':>12}"
        f"{'NDCG':>12}"
        f"{'Time':>12}"
    )

    print("-" * 90)

    for result in results:

        metrics = result["global"]

        def format_metric(value):

            if value is None:
                return "N/A"

            return f"{value:.3f}"

        print(
            f"{result['name']:<15}"
            f"{format_metric(metrics['precision']):>12}"
            f"{format_metric(metrics['recall']):>12}"
            f"{format_metric(metrics['mrr']):>12}"
            f"{format_metric(metrics['ndcg']):>12}"
            f"{result['time_seconds']:>11.3f}s"
        )

    print("=" * 90)


def main():

    print("=" * 90)
    print("MOVIE RECOMMENDER — FINAL EVALUATION")
    print("=" * 90)

    print()
    print(f"Top K: {TOP_K}")
    print(f"Candidate K: {CANDIDATE_K}")
    print(
        "Benchmark: "
        f"{len(get_movie_cases())} movie cases + "
        f"{len(get_text_cases())} text cases"
    )

    # --------------------------------------------------------
    # Initialize models
    # --------------------------------------------------------

    print()
    print("Loading TF-IDF...")
    tfidf = ContentBasedRecommender()

    print()
    print("Loading embeddings...")
    embeddings = VectorSearch()

    print()
    print("Loading Hybrid...")
    hybrid = HybridRecommender()

    print()
    print("Loading Adaptive...")
    adaptive = AdaptiveRecommender()

    # --------------------------------------------------------
    # Evaluate
    # --------------------------------------------------------

    results = []

    results.append(
        evaluate_recommender(
            "TF-IDF",
            tfidf,
        )
    )

    results.append(
        evaluate_recommender(
            "Embeddings",
            embeddings,
        )
    )

    results.append(
        evaluate_recommender(
            "Hybrid",
            hybrid,
        )
    )

    results.append(
        evaluate_recommender(
            "Adaptive",
            adaptive,
        )
    )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    print_summary(results)

    save_results(results)


if __name__ == "__main__":
    main()