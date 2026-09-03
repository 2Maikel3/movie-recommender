from src.recommendation.reranked_adaptive_recommender import (
    RerankedAdaptiveRecommender,
)
from src.evaluation.evaluation_dataset import (
    get_movie_cases,
    get_text_cases,
)
from src.evaluation.metrics import evaluate


WEIGHT_CONFIGURATIONS = [
    (1.00, 0.00),
    (0.90, 0.10),
    (0.75, 0.25),
    (0.50, 0.50),
    (0.25, 0.75),
    (0.00, 1.00),
]


def evaluate_movie_cases(
    recommender: RerankedAdaptiveRecommender,
):
    scores = []

    for case in get_movie_cases():

        results = recommender.recommend(
            int(case.query),
            top_k=5,
            candidate_k=30,
        )

        metrics = evaluate(
            results,
            case.expected,
            k=5,
        )

        scores.append(metrics)

    return scores


def evaluate_text_cases(
    recommender: RerankedAdaptiveRecommender,
):
    scores = []

    for case in get_text_cases():

        results = recommender.recommend_from_text(
            case.query,
            top_k=5,
            candidate_k=30,
        )

        metrics = evaluate(
            results,
            case.expected,
            k=5,
        )

        scores.append(metrics)

    return scores


def average_metrics(scores):
    if not scores:
        return {
            "precision": 0.0,
            "recall": 0.0,
            "mrr": 0.0,
            "ndcg": 0.0,
        }

    return {
        metric: sum(
            score[metric]
            for score in scores
        ) / len(scores)
        for metric in (
            "precision",
            "recall",
            "mrr",
            "ndcg",
        )
    }


def main():

    print("=" * 70)
    print("RERANKING WEIGHT TUNING")
    print("=" * 70)

    for similarity_weight, quality_weight in WEIGHT_CONFIGURATIONS:

        print()
        print(
            f"Similarity={similarity_weight:.2f} | "
            f"Quality={quality_weight:.2f}"
        )

        recommender = RerankedAdaptiveRecommender(
            similarity_weight=similarity_weight,
            quality_weight=quality_weight,
        )

        movie_scores = evaluate_movie_cases(
            recommender
        )

        text_scores = evaluate_text_cases(
            recommender
        )

        movie_metrics = average_metrics(
            movie_scores
        )

        text_metrics = average_metrics(
            text_scores
        )

        all_metrics = average_metrics(
            movie_scores + text_scores
        )

        print(
            f"Movie→Movie  | "
            f"P={movie_metrics['precision']:.3f} "
            f"R={movie_metrics['recall']:.3f} "
            f"MRR={movie_metrics['mrr']:.3f} "
            f"NDCG={movie_metrics['ndcg']:.3f}"
        )

        print(
            f"Text→Movie   | "
            f"P={text_metrics['precision']:.3f} "
            f"R={text_metrics['recall']:.3f} "
            f"MRR={text_metrics['mrr']:.3f} "
            f"NDCG={text_metrics['ndcg']:.3f}"
        )

        print(
            f"GLOBAL       | "
            f"P={all_metrics['precision']:.3f} "
            f"R={all_metrics['recall']:.3f} "
            f"MRR={all_metrics['mrr']:.3f} "
            f"NDCG={all_metrics['ndcg']:.3f}"
        )


if __name__ == "__main__":
    main()