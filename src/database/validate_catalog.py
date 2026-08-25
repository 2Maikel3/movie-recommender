import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / "data" / "movie_catalog.db"


def run_query(
    connection: sqlite3.Connection,
    query: str,
) -> int:
    """Execute a count query and return the result."""

    return connection.execute(query).fetchone()[0]


def main() -> None:
    connection = sqlite3.connect(
        DATABASE_PATH
    )

    print("=" * 60)
    print("MOVIE CATALOG VALIDATION")
    print("=" * 60)

    tables = [
        "films",
        "genres",
        "film_genres",
        "countries",
        "film_countries",
        "people",
        "film_credits",
        "keywords",
        "film_keywords",
        "providers",
        "film_provider_offers",
    ]

    print("\nROW COUNTS")
    print("-" * 60)

    for table in tables:
        count = run_query(
            connection,
            f"SELECT COUNT(*) FROM {table}",
        )

        print(
            f"{table:<25} {count:>6}"
        )

    print("\nDATA QUALITY")
    print("-" * 60)

    missing_titles = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM films
        WHERE title_original IS NULL
           OR title_original = ''
        """,
    )

    missing_ids = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM films
        WHERE tmdb_id IS NULL
        """,
    )

    duplicate_ids = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM (
            SELECT tmdb_id
            FROM films
            GROUP BY tmdb_id
            HAVING COUNT(*) > 1
        )
        """,
    )

    invalid_ratings = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM films
        WHERE vote_average < 0
           OR vote_average > 10
        """,
    )

    invalid_vote_counts = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM films
        WHERE vote_count < 0
        """,
    )

    invalid_runtime = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM films
        WHERE runtime_minutes IS NOT NULL
          AND runtime_minutes < 0
        """,
    )

    invalid_years = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM films
        WHERE release_year IS NOT NULL
          AND (
              release_year < 1800
              OR release_year > 2100
          )
        """,
    )

    print(
        f"Missing titles:       {missing_titles}"
    )

    print(
        f"Missing TMDB IDs:     {missing_ids}"
    )

    print(
        f"Duplicate TMDB IDs:   {duplicate_ids}"
    )

    print(
        f"Invalid ratings:      {invalid_ratings}"
    )

    print(
        f"Invalid vote counts:  {invalid_vote_counts}"
    )

    print(
        f"Invalid runtimes:     {invalid_runtime}"
    )

    print(
        f"Invalid release year: {invalid_years}"
    )

    print("\nRELATIONSHIP CHECKS")
    print("-" * 60)

    orphan_genres = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM film_genres fg
        LEFT JOIN films f
            ON fg.tmdb_id = f.tmdb_id
        LEFT JOIN genres g
            ON fg.genre_id = g.genre_id
        WHERE f.tmdb_id IS NULL
           OR g.genre_id IS NULL
        """,
    )

    orphan_countries = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM film_countries fc
        LEFT JOIN films f
            ON fc.tmdb_id = f.tmdb_id
        LEFT JOIN countries c
            ON fc.country_code = c.country_code
        WHERE f.tmdb_id IS NULL
           OR c.country_code IS NULL
        """,
    )

    orphan_credits = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM film_credits fc
        LEFT JOIN films f
            ON fc.tmdb_id = f.tmdb_id
        LEFT JOIN people p
            ON fc.person_id = p.person_id
        WHERE f.tmdb_id IS NULL
           OR p.person_id IS NULL
        """,
    )

    orphan_keywords = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM film_keywords fk
        LEFT JOIN films f
            ON fk.tmdb_id = f.tmdb_id
        LEFT JOIN keywords k
            ON fk.keyword_id = k.keyword_id
        WHERE f.tmdb_id IS NULL
           OR k.keyword_id IS NULL
        """,
    )

    orphan_providers = run_query(
        connection,
        """
        SELECT COUNT(*)
        FROM film_provider_offers fp
        LEFT JOIN films f
            ON fp.tmdb_id = f.tmdb_id
        LEFT JOIN providers p
            ON fp.provider_id = p.provider_id
        WHERE f.tmdb_id IS NULL
           OR p.provider_id IS NULL
        """,
    )

    print(
        f"Orphan genres:        {orphan_genres}"
    )

    print(
        f"Orphan countries:     {orphan_countries}"
    )

    print(
        f"Orphan credits:       {orphan_credits}"
    )

    print(
        f"Orphan keywords:      {orphan_keywords}"
    )

    print(
        f"Orphan providers:     {orphan_providers}"
    )

    print("\nSAMPLE FILMS")
    print("-" * 60)

    rows = connection.execute(
        """
        SELECT
            tmdb_id,
            title_en,
            release_year,
            runtime_minutes,
            original_language,
            vote_average,
            vote_count
        FROM films
        ORDER BY popularity DESC
        LIMIT 10
        """
    ).fetchall()

    for row in rows:
        print(
            f"{row[0]:<10} "
            f"{row[1][:35]:<35} "
            f"{row[2] or '-':<6} "
            f"{row[3] or '-':<5} "
            f"{row[4] or '-':<5} "
            f"{row[5] or '-':<5} "
            f"{row[6] or '-'}"
        )

    connection.close()


if __name__ == "__main__":
    main()