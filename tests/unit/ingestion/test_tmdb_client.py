"""TMDB client behaviour without network access."""

import pytest

from src.ingestion.tmdb_client import TMDBClient


class FakeResponse:
    status_code = 200

    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def test_missing_token_fails_clearly(monkeypatch):
    monkeypatch.delenv("TMDB_API_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="TMDB_API_TOKEN"):
        TMDBClient()


def test_details_request_appends_related_data(monkeypatch):
    monkeypatch.setenv("TMDB_API_TOKEN", "test-token")
    client = TMDBClient()
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append((url, params))
        return FakeResponse({"id": 27205, "title": "Inception"})

    monkeypatch.setattr(client.session, "get", fake_get)

    movie = client.get_movie_details(27205)

    assert movie["title"] == "Inception"
    url, params = calls[0]
    assert url.endswith("/movie/27205")
    assert "credits" in params["append_to_response"]
    assert "keywords" in params["append_to_response"]
    assert client.session.headers["Authorization"] == "Bearer test-token"
