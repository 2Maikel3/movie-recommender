import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / "data" / "movie_catalog.db"


def search(
    connection: sqlite3.Connection,
    query: str,
    limit: int = 10,
):
    rows = connection.execute(
        """
        SELECT
            f.tmdb_id,
            f.title_en,
            f.release_year,
            f.vote_average,
            bm25(film_search_fts) AS score
        FROM film_search_fts
        JOIN films f
            ON f.tmdb_id = film_search_fts.rowid
        WHERE film_search_fts MATCH ?
        ORDER BY score
        LIMIT ?
        """,
        (query, limit),
    ).fetchall()

    return rows

def print_results(
    connection: sqlite3.Connection,
    title: str,
    query: str,
):
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)
    print(f"Query: {query}")
    print("-" * 60)

    rows = search(
        connection,
        query,
    )

    if not rows:
        print("No results.")
        return

    for row in rows:
        print(
            f"{row[0]:<8} "
            f"{(row[1] or '')[:42]:<42} "
            f"{str(row[2] or ''):<6} "
            f"{row[3]:<6.2f} "
            f"score={row[4]:.3f}"
        )


def main():

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    try:

        print("=" * 60)
        print("MOVIE SEARCH TEST")
        print("=" * 60)

        print_results(
            connection,
            "TITLE SEARCH",
            '"Spider-Man"',
        )

        print_results(
            connection,
            "DIRECTOR SEARCH",
            '"Christopher Nolan"',
        )

        print_results(
            connection,
            "SCIENCE FICTION",
            '"science fiction"',
        )

        print_results(
            connection,
            "SPACE",
            "space",
        )

        print_results(
            connection,
            "SURVIVAL",
            "survival",
        )

        print_results(
            connection,
            "KOREAN",
            "Korean",
        )

    finally:
        connection.close()


if __name__ == "__main__":
    main()