from src.embeddings.vector_search import (
    VectorSearch,
)


def print_results(
    query: str,
    results: list[dict],
):

    print()
    print("=" * 70)
    print(
        f"QUERY: {query}"
    )
    print("=" * 70)

    for rank, result in enumerate(
        results,
        start=1,
    ):

        print(
            f"{rank:>2}. "
            f"{result['tmdb_id']:<8} "
            f"similarity="
            f"{result['similarity']:.4f}"
        )


def test_initialization():

    search = VectorSearch()

    assert len(
        search.movie_ids
    ) == 7193

    assert search.embeddings.shape == (
        7193,
        384,
    )

    print(
        "Initialization: PASSED"
    )


def test_search():

    search = VectorSearch()

    results = search.search(
        "science fiction space survival",
        top_k=10,
    )

    assert len(results) == 10

    similarities = [
        result["similarity"]
        for result in results
    ]

    assert similarities == sorted(
        similarities,
        reverse=True,
    )

    assert all(
        -1.0 <= similarity <= 1.0
        for similarity in similarities
    )

    print_results(
        "science fiction space survival",
        results,
    )


def test_different_queries():

    search = VectorSearch()

    queries = [
        "psychological thriller",
        "romantic comedy",
        "war movie",
        "animated fantasy adventure",
    ]

    for query in queries:

        results = search.search(
            query,
            top_k=5,
        )

        assert len(results) == 5

        print_results(
            query,
            results,
        )


def test_empty_query():

    search = VectorSearch()

    try:

        search.search(
            "",
            top_k=10,
        )

        raise AssertionError(
            "Empty query was accepted."
        )

    except ValueError:

        print()
        print(
            "Empty query: correctly rejected"
        )


def main():

    print("=" * 70)
    print("VECTOR SEARCH TEST")
    print("=" * 70)

    test_initialization()

    test_search()

    test_different_queries()

    test_empty_query()

    print()
    print("=" * 70)
    print("ALL VECTOR SEARCH TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()