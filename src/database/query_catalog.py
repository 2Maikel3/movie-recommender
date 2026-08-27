import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / "data" / "movie_catalog.db"


class MovieCatalog:
    """Read-only query interface for the movie catalogue."""

    def __init__(
        self,
        database_path: Path = DATABASE_PATH,
    ) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path
        )
        connection.row_factory = sqlite3.Row
        connection.execute(
            "PRAGMA foreign_keys = ON;"
        )
        return connection

    def count_movies(self) -> int:
        """Return the number of movies in the catalogue."""

        with self._connect() as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM films"
            ).fetchone()[0]

    def get_movie(
        self,
        tmdb_id: int,
    ) -> sqlite3.Row | None:
        """Return one movie by TMDB ID."""

        with self._connect() as connection:
            return connection.execute(
                """
                SELECT *
                FROM films
                WHERE tmdb_id = ?
                """,
                (tmdb_id,),
            ).fetchone()

    def get_movies_by_genre(
        self,
        genre_name: str,
        limit: int = 20,
    ) -> list[sqlite3.Row]:
        """Return movies belonging to a genre."""

        with self._connect() as connection:
            return connection.execute(
                """
                SELECT
                    f.tmdb_id,
                    f.title_en,
                    f.release_year,
                    f.vote_average,
                    f.vote_count,
                    f.popularity
                FROM films f
                JOIN film_genres fg
                    ON f.tmdb_id = fg.tmdb_id
                JOIN genres g
                    ON fg.genre_id = g.genre_id
                WHERE LOWER(g.name) = LOWER(?)
                ORDER BY f.popularity DESC
                LIMIT ?
                """,
                (genre_name, limit),
            ).fetchall()

    def get_movies_by_director(
        self,
        director_name: str,
        limit: int = 20,
    ) -> list[sqlite3.Row]:
        """Return movies directed by a person."""

        with self._connect() as connection:
            return connection.execute(
                """
                SELECT
                    f.tmdb_id,
                    f.title_en,
                    f.release_year,
                    f.vote_average,
                    f.vote_count
                FROM films f
                JOIN film_credits fc
                    ON f.tmdb_id = fc.tmdb_id
                JOIN people p
                    ON fc.person_id = p.person_id
                WHERE fc.job = 'Director'
                  AND LOWER(p.name) = LOWER(?)
                ORDER BY f.release_year DESC
                LIMIT ?
                """,
                (director_name, limit),
            ).fetchall()

    def get_movies_by_provider(
        self,
        provider_name: str,
        offer_type: str | None = None,
        region: str = "ES",
        limit: int = 20,
    ) -> list[sqlite3.Row]:
        """Return movies available through a provider."""

        query = """
            SELECT
                f.tmdb_id,
                f.title_en,
                f.release_year,
                f.vote_average,
                f.vote_count,
                p.name AS provider,
                fpo.offer_type
            FROM films f
            JOIN film_provider_offers fpo
                ON f.tmdb_id = fpo.tmdb_id
            JOIN providers p
                ON fpo.provider_id = p.provider_id
            WHERE LOWER(p.name) = LOWER(?)
              AND fpo.region = ?
        """

        params: list = [
            provider_name,
            region,
        ]

        if offer_type is not None:
            query += """
                AND fpo.offer_type = ?
            """
            params.append(offer_type)

        query += """
            ORDER BY f.popularity DESC
            LIMIT ?
        """

        params.append(limit)

        with self._connect() as connection:
            return connection.execute(
                query,
                params,
            ).fetchall()

    def search_title(
        self,
        query: str,
        limit: int = 20,
    ) -> list[sqlite3.Row]:
        """Search movie titles using SQL LIKE."""

        pattern = f"%{query}%"

        with self._connect() as connection:
            return connection.execute(
                """
                SELECT
                    tmdb_id,
                    title_en,
                    release_year,
                    vote_average,
                    vote_count
                FROM films
                WHERE title_en LIKE ?
                   OR title_original LIKE ?
                ORDER BY popularity DESC
                LIMIT ?
                """,
                (
                    pattern,
                    pattern,
                    limit,
                ),
            ).fetchall()

    def get_top_rated(
        self,
        minimum_votes: int = 100,
        limit: int = 20,
    ) -> list[sqlite3.Row]:
        """Return highest-rated movies with a minimum vote count."""

        with self._connect() as connection:
            return connection.execute(
                """
                SELECT
                    tmdb_id,
                    title_en,
                    release_year,
                    vote_average,
                    vote_count,
                    popularity
                FROM films
                WHERE vote_count >= ?
                ORDER BY vote_average DESC,
                         vote_count DESC
                LIMIT ?
                """,
                (
                    minimum_votes,
                    limit,
                ),
            ).fetchall()


def print_movies(
    movies: list[sqlite3.Row],
) -> None:
    """Print movie rows in a readable format."""

    for movie in movies:
        print(
            f"{movie['tmdb_id']:<10} "
            f"{(movie['title_en'] or '')[:35]:<35} "
            f"{movie['release_year'] or '-':<6} "
            f"{movie['vote_average'] or '-':<6}"
        )


def main() -> None:
    catalog = MovieCatalog()

    print("=" * 60)
    print("MOVIE CATALOG QUERY TEST")
    print("=" * 60)

    print(
        f"\nTotal movies: "
        f"{catalog.count_movies()}"
    )

    print("\nSCIENCE FICTION")
    print("-" * 60)

    sci_fi = catalog.get_movies_by_genre(
        "Science Fiction",
        limit=10,
    )

    print_movies(sci_fi)

    print("\nDIRECTOR: CHRISTOPHER NOLAN")
    print("-" * 60)

    nolan = catalog.get_movies_by_director(
        "Christopher Nolan",
        limit=10,
    )

    print_movies(nolan)

    print("\nNETFLIX SPAIN")
    print("-" * 60)

    netflix = catalog.get_movies_by_provider(
        "Netflix",
        region="ES",
        limit=10,
    )

    print_movies(netflix)

    print("\nTITLE SEARCH: SPIDER-MAN")
    print("-" * 60)

    spider_man = catalog.search_title(
        "Spider-Man",
        limit=10,
    )

    print_movies(spider_man)

    print("\nTOP RATED")
    print("-" * 60)

    top_rated = catalog.get_top_rated(
        minimum_votes=100,
        limit=10,
    )

    print_movies(top_rated)


if __name__ == "__main__":
    main()