"""The production loader and schema load the fixture catalogue correctly."""


def count(connection, sql):
    return connection.execute(sql).fetchone()[0]


def test_all_fixture_movies_are_loaded(catalog_db, fixture_movies):
    assert count(catalog_db, "SELECT COUNT(*) FROM films") == len(fixture_movies)


def test_relations_are_loaded(catalog_db):
    assert count(catalog_db, "SELECT COUNT(*) FROM film_genres") > 0
    assert count(catalog_db, "SELECT COUNT(*) FROM film_keywords") > 0
    assert count(catalog_db, "SELECT COUNT(*) FROM film_credits") > 0


def test_release_year_is_derived_from_release_date(catalog_db):
    year = catalog_db.execute(
        "SELECT release_year FROM films WHERE tmdb_id = 103"
    ).fetchone()[0]

    assert year == 1982


def test_spanish_providers_are_loaded(catalog_db):
    rows = catalog_db.execute(
        """
        SELECT p.name, o.offer_type
        FROM film_provider_offers o
        JOIN providers p ON p.provider_id = o.provider_id
        WHERE o.tmdb_id = 101 AND o.region = 'ES'
        """
    ).fetchall()

    assert [(row[0], row[1]) for row in rows] == [("Netflix", "flatrate")]


def test_search_index_covers_every_movie(catalog_db):
    films = count(catalog_db, "SELECT COUNT(*) FROM films")
    documents = count(catalog_db, "SELECT COUNT(*) FROM film_search")

    assert documents == films
