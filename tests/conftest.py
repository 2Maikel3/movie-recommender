"""Shared fixtures: a small synthetic catalogue that needs no network or real data."""

import sqlite3
from pathlib import Path

import pytest

from src.database.build_search_index import populate_search_index
from src.database.catalog_loader import insert_movie, load_movies

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
FIXTURE_MOVIES_PATH = FIXTURES_DIR / "movies.jsonl"
SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "src" / "database" / "schema.sql"
)


def pytest_addoption(parser):
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help=(
            "Run tests in tests/integration. They need the real local "
            "catalogue in data/, the ML extras and, for TMDB, an API token."
        ),
    )


def pytest_ignore_collect(collection_path, config):
    """Integration tests are opt-in: they depend on local data and models."""

    if config.getoption("--run-integration"):
        return None

    if "integration" in Path(collection_path).parts:
        return True

    return None


@pytest.fixture(scope="session")
def fixture_movies_path() -> Path:
    return FIXTURE_MOVIES_PATH


@pytest.fixture(scope="session")
def fixture_movies() -> list[dict]:
    return load_movies(FIXTURE_MOVIES_PATH)


@pytest.fixture
def catalog_db(tmp_path, fixture_movies) -> sqlite3.Connection:
    """A real SQLite catalogue built from the fixture with the production schema."""

    connection = sqlite3.connect(tmp_path / "catalog.db")
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    for movie in fixture_movies:
        insert_movie(connection, movie)

    populate_search_index(connection)
    connection.commit()

    yield connection

    connection.close()
