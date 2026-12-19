import sqlite3

import pytest

from src.graph.entity_repository import EntityRepository


@pytest.fixture
def repository():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    connection.executescript(
        """
        CREATE TABLE films (
            tmdb_id INTEGER PRIMARY KEY,
            title_en TEXT
        );

        CREATE TABLE film_credits (
            tmdb_id INTEGER,
            person_id INTEGER,
            role TEXT,
            character_name TEXT,
            department TEXT,
            job TEXT,
            cast_order INTEGER
        );

        CREATE TABLE film_genres (
            tmdb_id INTEGER,
            genre_id INTEGER
        );

        CREATE TABLE film_keywords (
            tmdb_id INTEGER,
            keyword_id INTEGER
        );

        CREATE TABLE film_countries (
            tmdb_id INTEGER,
            country_code TEXT
        );

        INSERT INTO films VALUES
            (1, 'Movie One'),
            (2, 'Movie Two'),
            (3, 'Movie Three');

        INSERT INTO film_credits VALUES
            (1, 100, 'crew', NULL, 'Directing', 'Director', NULL),
            (1, 200, 'crew', NULL, 'Writing', 'Screenplay', NULL),
            (1, 300, 'cast', 'Actor One', NULL, NULL, 0),
            (1, 301, 'cast', 'Actor Two', NULL, NULL, 5),
            (1, 400, 'crew', NULL, 'Crew', 'Stunts', NULL),

            (2, 100, 'crew', NULL, 'Directing', 'Director', NULL),
            (2, 300, 'cast', 'Actor One', NULL, NULL, 2),

            (3, 999, 'crew', NULL, 'Directing', 'Director', NULL);

        INSERT INTO film_genres VALUES
            (1, 10),
            (1, 20),
            (2, 10);

        INSERT INTO film_keywords VALUES
            (1, 1000),
            (2, 1000),
            (3, 2000);

        INSERT INTO film_countries VALUES
            (1, 'US'),
            (2, 'US'),
            (3, 'GB');
        """
    )

    return EntityRepository(connection)


def test_get_directors(repository):
    directors = repository.get_directors(1)

    assert directors == [
        {"person_id": 100}
    ]


def test_get_writers(repository):
    writers = repository.get_writers(1)

    assert writers == [
        {"person_id": 200}
    ]


def test_get_actors(repository):
    actors = repository.get_actors(1)

    assert actors == [
        {"person_id": 300, "cast_order": 0},
        {"person_id": 301, "cast_order": 5},
    ]


def test_get_genres(repository):
    genres = repository.get_genres(1)

    assert genres == [
        {"genre_id": 10},
        {"genre_id": 20},
    ]


def test_get_keywords(repository):
    keywords = repository.get_keywords(1)

    assert keywords == [
        {"keyword_id": 1000}
    ]


def test_get_countries(repository):
    countries = repository.get_countries(1)

    assert countries == [
        {"country_code": "US"}
    ]


def test_get_movie_entities(repository):
    entities = repository.get_movie_entities(1)

    assert set(entities.keys()) == {
        "directors",
        "writers",
        "actors",
        "genres",
        "keywords",
        "countries",
    }

    assert entities["directors"] == [
        {"person_id": 100}
    ]

    assert len(entities["actors"]) == 2


def test_person_frequency(repository):
    assert repository.count_movies_with_person(100) == 2
    assert repository.count_movies_with_person(300) == 2
    assert repository.count_movies_with_person(301) == 1


def test_genre_frequency(repository):
    assert repository.count_movies_with_genre(10) == 2
    assert repository.count_movies_with_genre(20) == 1


def test_keyword_frequency(repository):
    assert repository.count_movies_with_keyword(1000) == 2
    assert repository.count_movies_with_keyword(2000) == 1


def test_country_frequency(repository):
    assert repository.count_movies_with_country("US") == 2
    assert repository.count_movies_with_country("GB") == 1


def test_total_movies(repository):
    assert repository.get_total_movies() == 3

def test_director_frequency(repository):
    assert repository.count_movies_with_director(100) == 2
    assert repository.count_movies_with_director(999) == 1


def test_writer_frequency(repository):
    assert repository.count_movies_with_writer(200) == 1