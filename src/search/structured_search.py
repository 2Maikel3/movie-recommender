import sqlite3


def search_by_director(
    connection: sqlite3.Connection,
    director_name: str,
    limit: int = 20,
) -> list[sqlite3.Row]:
    """
    Return movies directed by a specific person.
    """

    if not director_name.strip():
        raise ValueError(
            "director_name cannot be empty."
        )

    if limit <= 0:
        raise ValueError(
            "limit must be greater than zero."
        )

    connection.row_factory = sqlite3.Row

    return connection.execute(
        """
        SELECT
            f.*
        FROM films f
        JOIN film_credits fc
            ON fc.tmdb_id = f.tmdb_id
        JOIN people p
            ON p.person_id = fc.person_id
        WHERE LOWER(p.name) = LOWER(?)
          AND (
              LOWER(fc.job) = 'director'
              OR LOWER(fc.role) = 'director'
          )
        ORDER BY
            f.vote_average DESC,
            f.vote_count DESC
        LIMIT ?
        """,
        (
            director_name.strip(),
            limit,
        ),
    ).fetchall()


def search_by_actor(
    connection: sqlite3.Connection,
    actor_name: str,
    limit: int = 20,
) -> list[sqlite3.Row]:
    """
    Return movies featuring a specific actor.
    """

    if not actor_name.strip():
        raise ValueError(
            "actor_name cannot be empty."
        )

    if limit <= 0:
        raise ValueError(
            "limit must be greater than zero."
        )

    connection.row_factory = sqlite3.Row

    return connection.execute(
        """
        SELECT
            f.*
        FROM films f
        JOIN film_credits fc
            ON fc.tmdb_id = f.tmdb_id
        JOIN people p
            ON p.person_id = fc.person_id
        WHERE LOWER(p.name) = LOWER(?)
          AND fc.role = 'cast'
        ORDER BY
            f.vote_average DESC,
            f.vote_count DESC
        LIMIT ?
        """,
        (
            actor_name.strip(),
            limit,
        ),
    ).fetchall()


def search_by_genre(
    connection: sqlite3.Connection,
    genre_name: str,
    limit: int = 20,
) -> list[sqlite3.Row]:
    """
    Return movies belonging to a specific genre.
    """

    if not genre_name.strip():
        raise ValueError(
            "genre_name cannot be empty."
        )

    if limit <= 0:
        raise ValueError(
            "limit must be greater than zero."
        )

    connection.row_factory = sqlite3.Row

    return connection.execute(
        """
        SELECT
            f.*
        FROM films f
        JOIN film_genres fg
            ON fg.tmdb_id = f.tmdb_id
        JOIN genres g
            ON g.genre_id = fg.genre_id
        WHERE LOWER(g.name) = LOWER(?)
        ORDER BY
            f.vote_average DESC,
            f.vote_count DESC
        LIMIT ?
        """,
        (
            genre_name.strip(),
            limit,
        ),
    ).fetchall()