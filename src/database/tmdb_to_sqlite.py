import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
DATABASE_PATH = DATA_DIR / "movie_catalog.db"


def get_latest_details_file() -> Path:
    """Return the latest enriched TMDB JSON file."""

    files = sorted(
        RAW_DATA_DIR.glob("tmdb_movie_details_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not files:
        raise FileNotFoundError(
            "No enriched TMDB files were found."
        )

    return files[0]


def load_movies(path: Path) -> list[dict]:
    """Load enriched movies from JSON."""

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    return data["movies"]


def get_release_year(release_date: str | None) -> int | None:
    """Extract the release year from a date."""

    if not release_date:
        return None

    try:
        return int(release_date[:4])
    except (ValueError, TypeError):
        return None


def insert_film(
    connection: sqlite3.Connection,
    movie: dict,
    refreshed_at: str,
    catalog_version: str,
) -> None:
    """Insert or update a film."""

    collection = movie.get(
        "belongs_to_collection"
    ) or {}

    connection.execute(
        """
        INSERT INTO films (
            tmdb_id,
            imdb_id,
            title_original,
            title_en,
            overview_en,
            release_date,
            release_year,
            runtime_minutes,
            original_language,
            vote_average,
            vote_count,
            popularity,
            adult,
            video,
            status,
            tagline,
            poster_path,
            backdrop_path,
            collection_id,
            collection_name,
            refreshed_at,
            catalog_version
        )
        VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        ON CONFLICT(tmdb_id) DO UPDATE SET
            imdb_id = excluded.imdb_id,
            title_original = excluded.title_original,
            title_en = excluded.title_en,
            overview_en = excluded.overview_en,
            release_date = excluded.release_date,
            release_year = excluded.release_year,
            runtime_minutes = excluded.runtime_minutes,
            original_language = excluded.original_language,
            vote_average = excluded.vote_average,
            vote_count = excluded.vote_count,
            popularity = excluded.popularity,
            adult = excluded.adult,
            video = excluded.video,
            status = excluded.status,
            tagline = excluded.tagline,
            poster_path = excluded.poster_path,
            backdrop_path = excluded.backdrop_path,
            collection_id = excluded.collection_id,
            collection_name = excluded.collection_name,
            refreshed_at = excluded.refreshed_at,
            catalog_version = excluded.catalog_version
        """,
        (
            movie["id"],
            movie.get("imdb_id"),
            movie.get("original_title"),
            movie.get("title"),
            movie.get("overview"),
            movie.get("release_date"),
            get_release_year(
                movie.get("release_date")
            ),
            movie.get("runtime"),
            movie.get("original_language"),
            movie.get("vote_average"),
            movie.get("vote_count"),
            movie.get("popularity"),
            int(movie.get("adult", False)),
            int(movie.get("video", False)),
            movie.get("status"),
            movie.get("tagline"),
            movie.get("poster_path"),
            movie.get("backdrop_path"),
            collection.get("id"),
            collection.get("name"),
            refreshed_at,
            catalog_version,
        ),
    )


def insert_genres(
    connection: sqlite3.Connection,
    movie: dict,
) -> None:
    """Insert genres and movie-genre relationships."""

    for genre in movie.get("genres", []):
        connection.execute(
            """
            INSERT INTO genres (
                genre_id,
                name
            )
            VALUES (?, ?)
            ON CONFLICT(genre_id) DO UPDATE SET
                name = excluded.name
            """,
            (
                genre["id"],
                genre["name"],
            ),
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO film_genres (
                tmdb_id,
                genre_id
            )
            VALUES (?, ?)
            """,
            (
                movie["id"],
                genre["id"],
            ),
        )


def insert_countries(
    connection: sqlite3.Connection,
    movie: dict,
) -> None:
    """Insert production countries and relationships."""

    for country in movie.get(
        "production_countries",
        [],
    ):
        code = country["iso_3166_1"]

        connection.execute(
            """
            INSERT INTO countries (
                country_code,
                name
            )
            VALUES (?, ?)
            ON CONFLICT(country_code) DO UPDATE SET
                name = excluded.name
            """,
            (
                code,
                country["name"],
            ),
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO film_countries (
                tmdb_id,
                country_code
            )
            VALUES (?, ?)
            """,
            (
                movie["id"],
                code,
            ),
        )


def insert_people_and_credits(
    connection: sqlite3.Connection,
    movie: dict,
) -> None:
    """Insert selected cast and crew."""

    credits = movie.get("credits") or {}

    cast = credits.get("cast", [])

    for person in cast:
        person_id = person["id"]

        connection.execute(
            """
            INSERT INTO people (
                person_id,
                name
            )
            VALUES (?, ?)
            ON CONFLICT(person_id) DO UPDATE SET
                name = excluded.name
            """,
            (
                person_id,
                person["name"],
            ),
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO film_credits (
                tmdb_id,
                person_id,
                role,
                character_name,
                department,
                job,
                cast_order
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                movie["id"],
                person_id,
                "cast",
                person.get("character"),
                person.get(
                    "known_for_department"
                ),
                None,
                person.get("order"),
            ),
        )

    crew = credits.get("crew", [])

    for person in crew:
        job = person.get("job")

        if job not in {
            "Director",
            "Writer",
            "Screenplay",
            "Story",
        }:
            continue

        person_id = person["id"]

        connection.execute(
            """
            INSERT INTO people (
                person_id,
                name
            )
            VALUES (?, ?)
            ON CONFLICT(person_id) DO UPDATE SET
                name = excluded.name
            """,
            (
                person_id,
                person["name"],
            ),
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO film_credits (
                tmdb_id,
                person_id,
                role,
                character_name,
                department,
                job,
                cast_order
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                movie["id"],
                person_id,
                "crew",
                None,
                person.get("department"),
                job,
                None,
            ),
        )


def insert_keywords(
    connection: sqlite3.Connection,
    movie: dict,
) -> None:
    """Insert keywords and relationships."""

    keywords_data = movie.get("keywords") or {}

    for keyword in keywords_data.get(
        "keywords",
        [],
    ):
        keyword_id = keyword["id"]

        connection.execute(
            """
            INSERT INTO keywords (
                keyword_id,
                name
            )
            VALUES (?, ?)
            ON CONFLICT(keyword_id) DO UPDATE SET
                name = excluded.name
            """,
            (
                keyword_id,
                keyword["name"],
            ),
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO film_keywords (
                tmdb_id,
                keyword_id
            )
            VALUES (?, ?)
            """,
            (
                movie["id"],
                keyword_id,
            ),
        )


def insert_providers(
    connection: sqlite3.Connection,
    movie: dict,
    fetched_at: str,
) -> None:
    """Insert Spain streaming provider information."""

    watch_data = movie.get(
        "watch/providers"
    ) or {}

    results = watch_data.get(
        "results",
        {},
    )

    spain = results.get("ES")

    if not spain:
        return

    provider_categories = {
        "flatrate": spain.get("flatrate", []),
        "free": spain.get("free", []),
        "ads": spain.get("ads", []),
        "rent": spain.get("rent", []),
        "buy": spain.get("buy", []),
    }

    for offer_type, providers in provider_categories.items():
        for provider in providers:
            provider_id = provider["provider_id"]

            connection.execute(
                """
                INSERT INTO providers (
                    provider_id,
                    name,
                    logo_path
                )
                VALUES (?, ?, ?)
                ON CONFLICT(provider_id) DO UPDATE SET
                    name = excluded.name,
                    logo_path = excluded.logo_path
                """,
                (
                    provider_id,
                    provider["provider_name"],
                    provider.get("logo_path"),
                ),
            )

            connection.execute(
                """
                INSERT OR IGNORE INTO film_provider_offers (
                    tmdb_id,
                    provider_id,
                    region,
                    offer_type,
                    provider_link,
                    fetched_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    movie["id"],
                    provider_id,
                    "ES",
                    offer_type,
                    spain.get("link"),
                    fetched_at,
                ),
            )


def load_catalogue() -> None:
    """Load enriched TMDB data into SQLite."""

    source_file = get_latest_details_file()

    movies = load_movies(source_file)

    refreshed_at = datetime.now(
        timezone.utc
    ).isoformat()

    catalog_version = (
        f"tmdb_{datetime.now(timezone.utc):%Y%m%d}"
    )

    print(f"Source: {source_file}")
    print(f"Movies: {len(movies)}")
    print(f"Catalogue version: {catalog_version}")
    print()

    with sqlite3.connect(
        DATABASE_PATH
    ) as connection:

        connection.execute(
            "PRAGMA foreign_keys = ON;"
        )

        for index, movie in enumerate(
            movies,
            start=1,
        ):
            print(
                f"[{index}/{len(movies)}] "
                f"{movie.get('title', 'Unknown')}"
            )

            insert_film(
                connection,
                movie,
                refreshed_at,
                catalog_version,
            )

            insert_genres(
                connection,
                movie,
            )

            insert_countries(
                connection,
                movie,
            )

            insert_people_and_credits(
                connection,
                movie,
            )

            insert_keywords(
                connection,
                movie,
            )

            insert_providers(
                connection,
                movie,
                refreshed_at,
            )

        connection.commit()

    print()
    print("=" * 60)
    print("CATALOGUE LOAD COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    load_catalogue()