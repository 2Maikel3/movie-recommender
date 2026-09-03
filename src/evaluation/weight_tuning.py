from src.evaluation.evaluation_dataset import (
    get_movie_cases,
    get_text_cases,
    validate_dataset,
)

from src.evaluation.metrics import evaluate

from src.recommendation.content_based import (
    ContentBasedRecommender,
)

from src.embeddings.vector_search import (
    VectorSearch,
)

from src.recommendation.hybrid_ranker import (
    HybridRanker,
)


class WeightTuner:
    """
    Find the optimal TF-IDF / embedding weights
    independently for each query type.
    """

    def __init__(
        self,
        content_model,
        vector_search,
    ):
        self.content_model = content_model
        self.vector_search = vector_search

        validate_dataset()

        self.movie_cases = get_movie_cases()
        self.text_cases = get_text_cases()

    @staticmethod
    def _average(metrics, key):
        """
        Calculate the average value of a metric.
        """

        if not metrics:
            return 0.0

        return sum(
            metric[key]
            for metric in metrics
        ) / len(metrics)

    def _evaluate_movie_case(
        self,
        case,
        tfidf_weight,
    ):
        """
        Evaluate one Movie → Movie case.
        """

        movie_id = int(case.query)

        tfidf_results = self.content_model.recommend(
            movie_id,
            top_k=30,
        )

        embedding_results = self.vector_search.search(
            case.query,
            top_k=30,
        )

        ranker = HybridRanker(
            tfidf_weight=tfidf_weight,
            embedding_weight=1.0 - tfidf_weight,
        )

        results = ranker.rank(
            tfidf_results,
            embedding_results,
            top_k=5,
        )

        return evaluate(
            results,
            case.expected,
            k=5,
        )

    def _evaluate_text_case(
        self,
        case,
        tfidf_weight,
    ):
        """
        Evaluate one Text → Movie case.
        """

        tfidf_results = (
            self.content_model.recommend_from_text(
                case.query,
                top_k=30,
            )
        )

        embedding_results = self.vector_search.search(
            case.query,
            top_k=30,
        )

        ranker = HybridRanker(
            tfidf_weight=tfidf_weight,
            embedding_weight=1.0 - tfidf_weight,
        )

        results = ranker.rank(
            tfidf_results,
            embedding_results,
            top_k=5,
        )

        return evaluate(
            results,
            case.expected,
            k=5,
        )

    def tune_movie_weights(self, step=0.1):
        """
        Find the best weights for Movie → Movie.
        """

        results = []

        weights = [
            round(i * step, 2)
            for i in range(
                int(1 / step) + 1
            )
        ]

        for tfidf_weight in weights:

            metrics = []

            for case in self.movie_cases:

                evaluation = (
                    self._evaluate_movie_case(
                        case,
                        tfidf_weight,
                    )
                )

                metrics.append(evaluation)

            results.append(
                {
                    "tfidf_weight": tfidf_weight,
                    "embedding_weight": round(
                        1.0 - tfidf_weight,
                        2,
                    ),
                    "precision@5": self._average(
                        metrics,
                        "precision",
                    ),
                    "recall@5": self._average(
                        metrics,
                        "recall",
                    ),
                    "mrr": self._average(
                        metrics,
                        "mrr",
                    ),
                    "ndcg@5": self._average(
                        metrics,
                        "ndcg",
                    ),
                }
            )

        return sorted(
            results,
            key=lambda x: x["ndcg@5"],
            reverse=True,
        )

    def tune_text_weights(self, step=0.1):
        """
        Find the best weights for Text → Movie.
        """

        results = []

        weights = [
            round(i * step, 2)
            for i in range(
                int(1 / step) + 1
            )
        ]

        for tfidf_weight in weights:

            metrics = []

            for case in self.text_cases:

                evaluation = (
                    self._evaluate_text_case(
                        case,
                        tfidf_weight,
                    )
                )

                metrics.append(evaluation)

            results.append(
                {
                    "tfidf_weight": tfidf_weight,
                    "embedding_weight": round(
                        1.0 - tfidf_weight,
                        2,
                    ),
                    "precision@5": self._average(
                        metrics,
                        "precision",
                    ),
                    "recall@5": self._average(
                        metrics,
                        "recall",
                    ),
                    "mrr": self._average(
                        metrics,
                        "mrr",
                    ),
                    "ndcg@5": self._average(
                        metrics,
                        "ndcg",
                    ),
                }
            )

        return sorted(
            results,
            key=lambda x: x["ndcg@5"],
            reverse=True,
        )


def print_results(
    results,
    title,
):
    """
    Print tuning results.
    """

    print()
    print("=" * 90)
    print(title)
    print("=" * 90)

    print()

    print(
        f"{'TF-IDF':>8} "
        f"{'Embed':>8} "
        f"{'P@5':>8} "
        f"{'R@5':>8} "
        f"{'MRR':>8} "
        f"{'NDCG@5':>8}"
    )

    print("-" * 90)

    for result in results:

        print(
            f"{result['tfidf_weight']:>8.2f} "
            f"{result['embedding_weight']:>8.2f} "
            f"{result['precision@5']:>8.3f} "
            f"{result['recall@5']:>8.3f} "
            f"{result['mrr']:>8.3f} "
            f"{result['ndcg@5']:>8.3f}"
        )

    print("-" * 90)

    best = results[0]

    print()
    print("BEST CONFIGURATION")
    print("-" * 40)

    print(
        f"TF-IDF:     "
        f"{best['tfidf_weight']:.2f}"
    )

    print(
        f"Embeddings: "
        f"{best['embedding_weight']:.2f}"
    )

    print(
        f"P@5:        "
        f"{best['precision@5']:.3f}"
    )

    print(
        f"Recall@5:   "
        f"{best['recall@5']:.3f}"
    )

    print(
        f"MRR:        "
        f"{best['mrr']:.3f}"
    )

    print(
        f"NDCG@5:     "
        f"{best['ndcg@5']:.3f}"
    )


if __name__ == "__main__":

    print("Loading models...")

    content_model = ContentBasedRecommender()

    vector_search = VectorSearch()

    tuner = WeightTuner(
        content_model,
        vector_search,
    )

    movie_results = tuner.tune_movie_weights(
        step=0.1,
    )

    text_results = tuner.tune_text_weights(
        step=0.1,
    )

    print_results(
        movie_results,
        "MOVIE → MOVIE WEIGHT TUNING",
    )

    print_results(
        text_results,
        "TEXT → MOVIE WEIGHT TUNING",
    )