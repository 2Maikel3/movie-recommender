import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
DATABASE_PATH = DATA_DIR / "movie_catalog.db"

JSONL_PATH = (
    DATA_DIR
    / "raw"
    / "tmdb_movie_details.jsonl"
)

CATALOG_VERSION = datetime.now(
    timezone.utc
).strftime("%Y%m%d")


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.execute(
        "PRAGMA foreign_keys = ON;"
    )

    return connection


def load_movies(
    jsonl_path: Path = JSONL_PATH,
) -> list[dict]:
    if not jsonl_path.exists():
        raise FileNotFoundError(
            f"JSONL not found: {jsonl_path}"
        )

    movies = []

    with jsonl_path.open(
        "r",
        encoding="utf-8",
    ) as file:

        for line_number, line in enumerate(
            file,
            start=1,
        ):

            if not line.strip():
                continue

            try:
                movie = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON at line "
                    f"{line_number}: {error}"
                ) from error

            # Older records carry the offers of every country, most of their size.
            offers = movie.get("watch/providers", {}).get("results")
            if offers:
                movie["watch/providers"] = {
                    "results": {k: v for k, v in offers.items() if k == "ES"}
                }

            movies.append(movie)

    return movies


def extract_year(
    release_date: str | None,
) -> int | None:

    if not release_date:
        return None

    try:
        return int(release_date[:4])
    except (ValueError, TypeError):
        return None


def clear_catalog(
    connection: sqlite3.Connection,
) -> None:

    tables = [
        "film_provider_offers",
        "film_keywords",
        "film_credits",
        "film_countries",
        "film_genres",
        "films",
        "providers",
        "keywords",
        "people",
        "countries",
        "genres",
    ]

    for table in tables:
        connection.execute(
            f"DELETE FROM {table}"
        )


def insert_genres(
    connection: sqlite3.Connection,
    movie_id: int,
    genres: list[dict],
) -> None:

    for genre in genres:

        genre_id = genre.get("id")
        name = genre.get("name")

        if genre_id is None or not name:
            continue

        connection.execute(
            """
            INSERT OR IGNORE INTO genres (
                genre_id,
                name
            )
            VALUES (?, ?)
            """,
            (
                genre_id,
                name,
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
                movie_id,
                genre_id,
            ),
        )


def insert_countries(
    connection: sqlite3.Connection,
    movie_id: int,
    countries: list[dict],
) -> None:

    for country in countries:

        code = country.get(
            "iso_3166_1"
        )

        name = country.get("name")

        if not code or not name:
            continue

        connection.execute(
            """
            INSERT OR IGNORE INTO countries (
                country_code,
                name
            )
            VALUES (?, ?)
            """,
            (
                code,
                name,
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
                movie_id,
                code,
            ),
        )


def insert_person(
    connection: sqlite3.Connection,
    person: dict,
) -> None:

    person_id = person.get("id")
    name = person.get("name")

    if person_id is None or not name:
        return

    connection.execute(
        """
        INSERT OR IGNORE INTO people (
            person_id,
            name
        )
        VALUES (?, ?)
        """,
        (
            person_id,
            name,
        ),
    )


def insert_credits(
    connection: sqlite3.Connection,
    movie_id: int,
    credits: dict,
) -> None:

    cast = credits.get(
        "cast",
        [],
    )

    crew = credits.get(
        "crew",
        [],
    )

    for person in cast:

        person_id = person.get("id")

        if person_id is None:
            continue

        insert_person(
            connection,
            person,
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
                movie_id,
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

    for person in crew:

        person_id = person.get("id")

        if person_id is None:
            continue

        insert_person(
            connection,
            person,
        )

        job = person.get("job")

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
                movie_id,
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
    movie_id: int,
    keyword_data: dict,
) -> None:

    for keyword in keyword_data.get(
        "keywords",
        [],
    ):

        keyword_id = keyword.get("id")
        name = keyword.get("name")

        if keyword_id is None or not name:
            continue

        connection.execute(
            """
            INSERT OR IGNORE INTO keywords (
                keyword_id,
                name
            )
            VALUES (?, ?)
            """,
            (
                keyword_id,
                name,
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
                movie_id,
                keyword_id,
            ),
        )


def insert_providers(
    connection: sqlite3.Connection,
    movie_id: int,
    provider_data: dict,
) -> None:

    results = provider_data.get(
        "results",
        {}
    )

    spain = results.get(
        "ES",
        {}
    )

    fetched_at = datetime.now(
        timezone.utc
    ).isoformat()

    provider_link = spain.get(
        "link"
    )

    for offer_type in (
        "flatrate",
        "free",
        "ads",
        "rent",
        "buy",
    ):

        offers = spain.get(
            offer_type,
            [],
        )

        for offer in offers:

            provider_id = offer.get(
                "provider_id"
            )

            provider_name = offer.get(
                "provider_name"
            )

            logo_path = offer.get(
                "logo_path"
            )

            if (
                provider_id is None
                or not provider_name
            ):
                continue

            connection.execute(
                """
                INSERT OR IGNORE INTO providers (
                    provider_id,
                    name,
                    logo_path
                )
                VALUES (?, ?, ?)
                """,
                (
                    provider_id,
                    provider_name,
                    logo_path,
                ),
            )

            connection.execute(
                """
                INSERT OR IGNORE INTO
                film_provider_offers (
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
                    movie_id,
                    provider_id,
                    "ES",
                    offer_type,
                    provider_link,
                    fetched_at,
                ),
            )


def insert_movie(
    connection: sqlite3.Connection,
    movie: dict,
) -> None:

    movie_id = movie.get("id")

    if movie_id is None:
        return

    collection = movie.get(
        "belongs_to_collection"
    ) or {}

    release_date = movie.get(
        "release_date"
    )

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
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        (
            movie_id,
            movie.get("imdb_id"),
            movie.get("original_title"),
            movie.get("title"),
            movie.get("overview"),
            release_date,
            extract_year(release_date),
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
            datetime.now(
                timezone.utc
            ).isoformat(),
            CATALOG_VERSION,
        ),
    )

    insert_genres(
        connection,
        movie_id,
        movie.get("genres", []),
    )

    insert_countries(
        connection,
        movie_id,
        movie.get(
            "production_countries",
            [],
        ),
    )

    insert_credits(
        connection,
        movie_id,
        movie.get(
            "credits",
            {},
        ),
    )

    insert_keywords(
        connection,
        movie_id,
        movie.get(
            "keywords",
            {},
        ),
    )

    insert_providers(
        connection,
        movie_id,
        movie.get(
            "watch/providers",
            {},
        ),
    )


def load_catalog() -> None:

    print("=" * 60)
    print("CATALOGUE LOAD")
    print("=" * 60)

    print(
        f"Source: {JSONL_PATH}"
    )

    movies = load_movies()

    print(
        f"Movies found: {len(movies)}"
    )

    if len(movies) != 7193:
        print(
            "WARNING: expected approximately "
            "7193 movies."
        )

    print()

    with get_connection() as connection:

        print(
            "Clearing existing catalogue..."
        )

        clear_catalog(
            connection
        )

        print(
            "Loading catalogue..."
        )

        for index, movie in enumerate(
            movies,
            start=1,
        ):

            insert_movie(
                connection,
                movie,
            )

            if (
                index % 250 == 0
                or index == len(movies)
            ):

                connection.commit()

                print(
                    f"[{index}/{len(movies)}] "
                    f"{movie.get('title')}"
                )

        connection.commit()

    print()
    print("=" * 60)
    print("CATALOGUE LOAD COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    load_catalog()