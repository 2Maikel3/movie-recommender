from src.recommendation.content_based import (
    ContentBasedRecommender,
)


def print_recommendations(
    title: str,
    results: list[dict],
) -> None:

    print()
    print("=" * 70)
    print(title)
    print("=" * 70)

    for rank, result in enumerate(
        results,
        start=1,
    ):

        print(
            f"{rank:>2}. "
            f"{result['tmdb_id']:<8} "
            f"{result['title'][:45]:<45} "
            f"similarity="
            f"{result['similarity']:.4f}"
        )


def test_interstellar(
    recommender,
) -> None:

    results = recommender.recommend(
        157336,
        top_k=10,
    )

    assert len(results) == 10

    assert all(
        result["tmdb_id"] != 157336
        for result in results
    )

    similarities = [
        result["similarity"]
        for result in results
    ]

    assert similarities == sorted(
        similarities,
        reverse=True,
    )

    print_recommendations(
        "RECOMMENDATIONS — INTERSTELLAR",
        results,
    )


def test_dark_knight(
    recommender,
) -> None:

    results = recommender.recommend(
        155,
        top_k=10,
    )

    assert len(results) == 10

    assert all(
        result["tmdb_id"] != 155
        for result in results
    )

    print_recommendations(
        "RECOMMENDATIONS — THE DARK KNIGHT",
        results,
    )


def test_godfather(
    recommender,
) -> None:

    results = recommender.recommend(
        238,
        top_k=10,
    )

    assert len(results) == 10

    assert all(
        result["tmdb_id"] != 238
        for result in results
    )

    print_recommendations(
        "RECOMMENDATIONS — THE GODFATHER",
        results,
    )


def test_spider_man(
    recommender,
) -> None:

    results = recommender.recommend(
        324857,
        top_k=10,
    )

    assert len(results) == 10

    assert all(
        result["tmdb_id"] != 324857
        for result in results
    )

    print_recommendations(
        "RECOMMENDATIONS — SPIDER-MAN: "
        "INTO THE SPIDER-VERSE",
        results,
    )


def test_text_query(
    recommender,
) -> None:

    query = (
        "science fiction "
        "space exploration "
        "astronaut survival"
    )

    results = recommender.recommend_from_text(
        query,
        top_k=10,
    )

    assert len(results) == 10

    print_recommendations(
        "TEXT QUERY — "
        "SCIENCE FICTION SPACE EXPLORATION",
        results,
    )


def test_invalid_movie(
    recommender,
) -> None:

    try:

        recommender.recommend(
            999999999,
            top_k=10,
        )

        raise AssertionError(
            "Unknown movie ID was accepted."
        )

    except ValueError:

        print()
        print(
            "INVALID MOVIE: correctly rejected"
        )


def test_empty_query(
    recommender,
) -> None:

    try:

        recommender.recommend_from_text(
            "",
            top_k=10,
        )

        raise AssertionError(
            "Empty query was accepted."
        )

    except ValueError:

        print(
            "EMPTY QUERY: correctly rejected"
        )


def main():

    print("=" * 70)
    print("CONTENT-BASED RECOMMENDER TEST")
    print("=" * 70)

    print()
    print("Building TF-IDF model...")

    recommender = (
        ContentBasedRecommender()
    )

    print(
        f"Movies: "
        f"{len(recommender.movies)}"
    )

    print(
        f"Features: "
        f"{recommender.matrix.shape[1]}"
    )

    test_interstellar(
        recommender
    )

    test_dark_knight(
        recommender
    )

    test_godfather(
        recommender
    )

    test_spider_man(
        recommender
    )

    test_text_query(
        recommender
    )

    test_invalid_movie(
        recommender
    )

    test_empty_query(
        recommender
    )

    print()
    print("=" * 70)
    print(
        "ALL CONTENT-BASED TESTS PASSED"
    )
    print("=" * 70)


if __name__ == "__main__":
    main()