import sqlite3
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MovieFilters:
    """
    Hard filters used to determine movie eligibility.

    Every filter is restrictive:
    a movie either satisfies the constraint or is excluded.
    """

    genres_include: list[str] = field(default_factory=list)
    genres_exclude: list[str] = field(default_factory=list)

    year_min: Optional[int] = None
    year_max: Optional[int] = None

    runtime_min: Optional[int] = None
    runtime_max: Optional[int] = None

    min_rating: Optional[float] = None
    min_vote_count: Optional[int] = None

    original_language: Optional[str] = None

    production_countries: list[str] = field(
        default_factory=list
    )

    provider_ids: list[int] = field(
        default_factory=list
    )

    availability_types: list[str] = field(
        default_factory=list
    )

    exclude_adult: bool = True


VALID_AVAILABILITY_TYPES = {
    "flatrate",
    "free",
    "ads",
    "rent",
    "buy",
}


def validate_filters(
    filters: MovieFilters,
) -> None:
    """
    Validate filter values before constructing SQL.
    """

    if (
        filters.year_min is not None
        and filters.year_max is not None
        and filters.year_min > filters.year_max
    ):
        raise ValueError(
            "year_min cannot be greater than year_max"
        )

    if (
        filters.runtime_min is not None
        and filters.runtime_max is not None
        and filters.runtime_min > filters.runtime_max
    ):
        raise ValueError(
            "runtime_min cannot be greater than runtime_max"
        )

    if filters.min_rating is not None:
        if not 0 <= filters.min_rating <= 10:
            raise ValueError(
                "min_rating must be between 0 and 10"
            )

    if filters.min_vote_count is not None:
        if filters.min_vote_count < 0:
            raise ValueError(
                "min_vote_count cannot be negative"
            )

    invalid_types = (
        set(filters.availability_types)
        - VALID_AVAILABILITY_TYPES
    )

    if invalid_types:
        raise ValueError(
            "Invalid availability types: "
            + ", ".join(sorted(invalid_types))
        )


def build_filter_query(
    filters: MovieFilters,
) -> tuple[str, list]:
    """
    Build the SQL query used to retrieve eligible movies.

    Returns:
        (sql_query, parameters)
    """

    validate_filters(filters)

    conditions = []
    parameters = []

    # --------------------------------------------------------
    # Base movie conditions
    # --------------------------------------------------------

    if filters.exclude_adult:
        conditions.append(
            "f.adult = 0"
        )

    if filters.year_min is not None:
        conditions.append(
            "f.release_year >= ?"
        )
        parameters.append(
            filters.year_min
        )

    if filters.year_max is not None:
        conditions.append(
            "f.release_year <= ?"
        )
        parameters.append(
            filters.year_max
        )

    if filters.runtime_min is not None:
        conditions.append(
            "f.runtime_minutes >= ?"
        )
        parameters.append(
            filters.runtime_min
        )

    if filters.runtime_max is not None:
        conditions.append(
            "f.runtime_minutes <= ?"
        )
        parameters.append(
            filters.runtime_max
        )

    if filters.min_rating is not None:
        conditions.append(
            "f.vote_average >= ?"
        )
        parameters.append(
            filters.min_rating
        )

    if filters.min_vote_count is not None:
        conditions.append(
            "f.vote_count >= ?"
        )
        parameters.append(
            filters.min_vote_count
        )

    # --------------------------------------------------------
    # Original language
    # --------------------------------------------------------

    if filters.original_language:

        conditions.append(
            "f.original_language = ?"
        )

        parameters.append(
            filters.original_language
        )

    # --------------------------------------------------------
    # Included genres
    #
    # Multiple included genres use OR semantics.
    #
    # Example:
    # ["Action", "Science Fiction"]
    #
    # means:
    # Action OR Science Fiction
    # --------------------------------------------------------

    if filters.genres_include:

        placeholders = ", ".join(
            "?" for _ in filters.genres_include
        )

        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM film_genres fg
                JOIN genres g
                    ON g.genre_id = fg.genre_id
                WHERE fg.tmdb_id = f.tmdb_id
                  AND g.name IN ({placeholders})
            )
            """
        )

        parameters.extend(
            filters.genres_include
        )

    # --------------------------------------------------------
    # Excluded genres
    #
    # Exclusions are always strict.
    # --------------------------------------------------------

    if filters.genres_exclude:

        placeholders = ", ".join(
            "?" for _ in filters.genres_exclude
        )

        conditions.append(
            f"""
            NOT EXISTS (
                SELECT 1
                FROM film_genres fg
                JOIN genres g
                    ON g.genre_id = fg.genre_id
                WHERE fg.tmdb_id = f.tmdb_id
                  AND g.name IN ({placeholders})
            )
            """
        )

        parameters.extend(
            filters.genres_exclude
        )

    # --------------------------------------------------------
    # Production countries
    #
    # Multiple countries use OR semantics.
    # --------------------------------------------------------

    if filters.production_countries:

        placeholders = ", ".join(
            "?" for _ in filters.production_countries
        )

        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM film_countries fc
                WHERE fc.tmdb_id = f.tmdb_id
                  AND fc.country_code IN ({placeholders})
            )
            """
        )

        parameters.extend(
            filters.production_countries
        )

    # --------------------------------------------------------
    # Spain provider availability
    #
    # A provider filter means:
    # the movie MUST have a matching ES offer.
    # --------------------------------------------------------

    if filters.provider_ids:

        placeholders = ", ".join(
            "?" for _ in filters.provider_ids
        )

        provider_condition = f"""
            EXISTS (
                SELECT 1
                FROM film_provider_offers fpo
                WHERE fpo.tmdb_id = f.tmdb_id
                  AND fpo.region = 'ES'
                  AND fpo.provider_id IN ({placeholders})
        """

        parameters.extend(
            filters.provider_ids
        )

        if filters.availability_types:

            type_placeholders = ", ".join(
                "?" for _ in filters.availability_types
            )

            provider_condition += f"""
                  AND fpo.offer_type IN ({type_placeholders})
            """

            parameters.extend(
                filters.availability_types
            )

        provider_condition += ")"

        conditions.append(
            provider_condition
        )

    # --------------------------------------------------------
    # Availability type without a specific provider
    # --------------------------------------------------------

    elif filters.availability_types:

        placeholders = ", ".join(
            "?" for _ in filters.availability_types
        )

        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM film_provider_offers fpo
                WHERE fpo.tmdb_id = f.tmdb_id
                  AND fpo.region = 'ES'
                  AND fpo.offer_type IN ({placeholders})
            )
            """
        )

        parameters.extend(
            filters.availability_types
        )

    # --------------------------------------------------------
    # Final query
    # --------------------------------------------------------

    sql = """
        SELECT f.*
        FROM films f
    """

    if conditions:

        sql += "\nWHERE "
        sql += "\n  AND ".join(
            conditions
        )

    sql += """
        ORDER BY f.tmdb_id
    """

    return sql, parameters


def get_filtered_movies(
    connection: sqlite3.Connection,
    filters: MovieFilters,
) -> list[sqlite3.Row]:
    """
    Execute hard filters and return eligible movies.
    """

    sql, parameters = build_filter_query(
        filters
    )

    connection.row_factory = sqlite3.Row

    return connection.execute(
        sql,
        parameters,
    ).fetchall()