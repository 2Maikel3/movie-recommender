"""Full-text search (FTS5) with filters and quality scores on the fixture."""

import pytest

from src.search.filters import MovieFilters
from src.search.search_engine import search_movies


def test_keyword_query_finds_matching_movies(catalog_db):
    results = search_movies(catalog_db, "cyberpunk")

    assert {result.tmdb_id for result in results} == {103, 104}


def test_filters_restrict_results(catalog_db):
    results = search_movies(
        catalog_db, "desert", filters=MovieFilters(year_min=2023)
    )

    assert [result.tmdb_id for result in results] == [102]


def test_results_carry_quality_scores(catalog_db):
    results = search_movies(catalog_db, "detective")

    assert results
    assert all(result.quality_score > 0 for result in results)


def test_empty_query_is_rejected(catalog_db):
    with pytest.raises(ValueError):
        search_movies(catalog_db, "   ")
