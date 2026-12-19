"""Lookups by director, actor and genre on the fixture."""

from src.search.structured_search import (
    search_by_actor,
    search_by_director,
    search_by_genre,
)


def ids(rows):
    return {row["tmdb_id"] for row in rows}


def test_by_director_is_case_insensitive(catalog_db):
    assert ids(search_by_director(catalog_db, "marcus hale")) == {103, 104}


def test_by_actor(catalog_db):
    assert ids(search_by_actor(catalog_db, "Tom Reyes")) == {101, 102, 103}


def test_by_genre(catalog_db):
    assert ids(search_by_genre(catalog_db, "Western")) == {109}
