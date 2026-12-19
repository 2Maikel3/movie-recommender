"""Live TMDB smoke test. Needs TMDB_API_TOKEN and network access."""

from src.ingestion.tmdb_client import TMDBClient


def test_fetch_known_movie():
    movie = TMDBClient().get_movie(27205)

    assert movie["title"] == "Inception"
    assert movie["release_date"].startswith("2010")
