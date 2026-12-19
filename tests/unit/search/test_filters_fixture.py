"""Hard filters against the fixture catalogue."""

import pytest

from src.search.filters import MovieFilters, get_filtered_movies


def ids(rows):
    return {row["tmdb_id"] for row in rows}


def test_adult_movies_are_excluded_by_default(catalog_db):
    assert 110 not in ids(get_filtered_movies(catalog_db, MovieFilters()))


def test_year_range(catalog_db):
    rows = get_filtered_movies(
        catalog_db, MovieFilters(year_min=2015, year_max=2022)
    )

    assert ids(rows) == {101, 104}


def test_runtime_maximum(catalog_db):
    rows = get_filtered_movies(catalog_db, MovieFilters(runtime_max=100))

    assert ids(rows) == {105, 108}


def test_original_language(catalog_db):
    rows = get_filtered_movies(
        catalog_db, MovieFilters(original_language="ko")
    )

    assert ids(rows) == {107}


def test_invalid_availability_type_is_rejected(catalog_db):
    with pytest.raises(ValueError):
        get_filtered_movies(
            catalog_db, MovieFilters(availability_types=["pirate"])
        )
