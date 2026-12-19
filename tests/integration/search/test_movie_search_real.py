from src.database.database import get_connection
from src.search.movie_search import MovieSearch


def main():
    connection = get_connection()
    search = MovieSearch(connection)

    queries = [
        "Interstellar",
        "inter",
        "Dark Knight",
        "dark",
        "Godfather",
        "spider",
        "Batman",
        "Harry Potter",
    ]

    for query in queries:
        print("=" * 60)
        print(f"QUERY: {query}")

        results = search.search(query, limit=5)

        if not results:
            print("No results")
            continue

        for result in results:
            print(
                f"{result['tmdb_id']} | "
                f"{result['title']} | "
                f"{result['release_date']}"
            )

    connection.close()


if __name__ == "__main__":
    main()