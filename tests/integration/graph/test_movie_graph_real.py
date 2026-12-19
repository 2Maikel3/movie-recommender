from src.database.database import get_connection
from src.graph.movie_graph import MovieGraph


def print_results(
    graph: MovieGraph,
    movie_id: int,
    movie_name: str,
    limit: int = 10,
):
    print("=" * 70)
    print(f"MOVIE: {movie_name}")
    print(f"TMDB ID: {movie_id}")
    print()

    results = graph.get_neighbors(
        movie_id=movie_id,
        limit=limit,
    )

    if not results:
        print("No related movies found.")
        return

    for index, result in enumerate(results, start=1):

        print(
            f"{index:2}. "
            f"{result['title']}"
        )

        print(
            f"    ID: {result['tmdb_id']} | "
            f"Score: {result['connection_score']}"
        )

        print(
            f"    Genres: {result['shared_genres']} | "
            f"People: {result['shared_people']} | "
            f"Keywords: {result['shared_keywords']} | "
            f"Countries: {result['shared_countries']}"
        )


def main():

    connection = get_connection()

    graph = MovieGraph(connection)

    movies = [
        (157336, "Interstellar"),
        (155, "The Dark Knight"),
        (238, "The Godfather"),
        (324857, "Spider-Man: Into the Spider-Verse"),
    ]

    for movie_id, movie_name in movies:

        print_results(
            graph,
            movie_id,
            movie_name,
            limit=10,
        )

    connection.close()


if __name__ == "__main__":
    main()