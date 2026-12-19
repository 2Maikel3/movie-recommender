import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_PATH = (
    PROJECT_ROOT
    / "data"
    / "movie_catalog.db"
)


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.execute(
        "PRAGMA foreign_keys = ON;"
    )

    return connection


def get_genres(
    connection: sqlite3.Connection,
    tmdb_id: int,
) -> list[str]:

    rows = connection.execute(
        """
        SELECT g.name
        FROM genres g
        JOIN film_genres fg
            ON fg.genre_id = g.genre_id
        WHERE fg.tmdb_id = ?
        ORDER BY g.name
        """,
        (tmdb_id,),
    ).fetchall()

    return [
        row[0]
        for row in rows
    ]


def get_keywords(
    connection: sqlite3.Connection,
    tmdb_id: int,
) -> list[str]:

    rows = connection.execute(
        """
        SELECT k.name
        FROM keywords k
        JOIN film_keywords fk
            ON fk.keyword_id = k.keyword_id
        WHERE fk.tmdb_id = ?
        ORDER BY k.name
        """,
        (tmdb_id,),
    ).fetchall()

    return [
        row[0]
        for row in rows
    ]


def get_countries(
    connection: sqlite3.Connection,
    tmdb_id: int,
) -> list[str]:

    rows = connection.execute(
        """
        SELECT c.name
        FROM countries c
        JOIN film_countries fc
            ON fc.country_code = c.country_code
        WHERE fc.tmdb_id = ?
        ORDER BY c.name
        """,
        (tmdb_id,),
    ).fetchall()

    return [
        row[0]
        for row in rows
    ]


def get_directors(
    connection: sqlite3.Connection,
    tmdb_id: int,
) -> list[str]:

    rows = connection.execute(
        """
        SELECT DISTINCT p.name
        FROM people p
        JOIN film_credits fc
            ON fc.person_id = p.person_id
        WHERE fc.tmdb_id = ?
          AND (
              LOWER(fc.job) = 'director'
              OR LOWER(fc.role) = 'director'
          )
        ORDER BY p.name
        """,
        (tmdb_id,),
    ).fetchall()

    return [
        row[0]
        for row in rows
    ]


def get_cast(
    connection: sqlite3.Connection,
    tmdb_id: int,
) -> list[str]:

    rows = connection.execute(
        """
        SELECT p.name
        FROM people p
        JOIN film_credits fc
            ON fc.person_id = p.person_id
        WHERE fc.tmdb_id = ?
          AND fc.role = 'cast'
        ORDER BY fc.cast_order
        LIMIT 15
        """,
        (tmdb_id,),
    ).fetchall()

    return [
        row[0]
        for row in rows
    ]


def build_search_document(
    connection: sqlite3.Connection,
    movie: sqlite3.Row,
) -> str:

    tmdb_id = movie["tmdb_id"]

    genres = get_genres(
        connection,
        tmdb_id,
    )

    keywords = get_keywords(
        connection,
        tmdb_id,
    )

    countries = get_countries(
        connection,
        tmdb_id,
    )

    directors = get_directors(
        connection,
        tmdb_id,
    )

    cast = get_cast(
        connection,
        tmdb_id,
    )

    sections = []

    def add_section(
        name: str,
        values,
    ) -> None:

        if isinstance(values, str):

            if values.strip():
                sections.append(
                    f"{name}\n{values}"
                )

        elif values:

            sections.append(
                f"{name}\n"
                + "\n".join(values)
            )

    add_section(
        "TITLE",
        movie["title_en"],
    )

    add_section(
        "ORIGINAL TITLE",
        movie["title_original"],
    )

    add_section(
        "OVERVIEW",
        movie["overview_en"],
    )

    add_section(
        "TAGLINE",
        movie["tagline"],
    )

    add_section(
        "GENRES",
        genres,
    )

    add_section(
        "KEYWORDS",
        keywords,
    )

    add_section(
        "DIRECTOR",
        directors,
    )

    add_section(
        "CAST",
        cast,
    )

    add_section(
        "COUNTRIES",
        countries,
    )

    add_section(
        "LANGUAGE",
        movie["original_language"],
    )

    return "\n\n".join(
        sections
    )


def populate_search_index(
    connection: sqlite3.Connection,
    verbose: bool = False,
) -> int:
    """
    Rebuild film_search and its FTS5 index from the films table.

    Returns the number of indexed movies. The caller commits.
    """

    connection.row_factory = sqlite3.Row

    movies = connection.execute(
        """
        SELECT
            tmdb_id,
            title_en,
            title_original,
            overview_en,
            tagline,
            original_language
        FROM films
        ORDER BY tmdb_id
        """
    ).fetchall()

    if verbose:
        print(
            f"Movies: {len(movies)}"
        )
        print()
        print(
            "Clearing existing search documents..."
        )

    connection.execute(
        "DELETE FROM film_search"
    )

    if verbose:
        print(
            "Building documents..."
        )

    for index, movie in enumerate(
        movies,
        start=1,
    ):

        search_text = build_search_document(
            connection,
            movie,
        )

        connection.execute(
            """
            INSERT INTO film_search (
                tmdb_id,
                search_text
            )
            VALUES (?, ?)
            """,
            (
                movie["tmdb_id"],
                search_text,
            ),
        )

        if verbose and (
            index % 500 == 0
            or index == len(movies)
        ):

            print(
                f"[{index}/{len(movies)}] "
                f"{movie['title_en']}"
            )

    if verbose:
        print()
        print(
            "Rebuilding FTS5 index..."
        )

    connection.execute(
        """
        INSERT INTO film_search_fts(
            film_search_fts
        )
        VALUES ('rebuild')
        """
    )

    return len(movies)


def build_index() -> None:

    print("=" * 60)
    print("BUILD SEARCH INDEX")
    print("=" * 60)

    with get_connection() as connection:

        populate_search_index(
            connection,
            verbose=True,
        )

        connection.commit()

    print()
    print("=" * 60)
    print("SEARCH INDEX COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    build_index()