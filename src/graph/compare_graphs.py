from src.database.database import get_connection
from src.graph.movie_graph import MovieGraph
from src.graph.weighted_movie_graph import WeightedMovieGraph


MOVIES = {
    "Interstellar": 157336,
    "The Dark Knight": 155,
    "The Godfather": 238,
    "Spider-Man: Into the Spider-Verse": 324857,
}


def print_results(
    title: str,
    results: list[dict],
    score_key: str,
) -> None:
    print(f"\n{'=' * 70}")
    print(title)
    print("=" * 70)

    for index, result in enumerate(results, start=1):
        print(
            f"{index:2}. "
            f"{result['title']:<45} "
            f"{result[score_key]:.3f}"
        )


def main() -> None:
    connection = get_connection()

    old_graph = MovieGraph(connection)
    weighted_graph = WeightedMovieGraph(connection)

    for movie_name, movie_id in MOVIES.items():

        print("\n\n")
        print("#" * 70)
        print(f"# {movie_name} ({movie_id})")
        print("#" * 70)

        old_results = old_graph.get_neighbors(
            movie_id,
            limit=10,
        )

        weighted_results = weighted_graph.get_neighbors(
            movie_id,
            limit=10,
        )

        print_results(
            "OLD GRAPH",
            old_results,
            "connection_score",
        )

        print_results(
            "WEIGHTED GRAPH",
            weighted_results,
            "connection_score",
        )

        print("\nWEIGHTED GRAPH DETAILS")

        for index, result in enumerate(
            weighted_results,
            start=1,
        ):
            print(
                f"\n{index}. {result['title']}"
            )

            print(
                f"   Total score: "
                f"{result['connection_score']:.3f}"
            )

            for entity_type, score in sorted(
                result["contributions"].items(),
                key=lambda item: item[1],
                reverse=True,
            ):
                print(
                    f"   - {entity_type:<12}: "
                    f"{score:.3f}"
                )

    connection.close()


if __name__ == "__main__":
    main()