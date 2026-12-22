"""Catalogue discovery and download, without network access."""

import json
from datetime import date

import pytest

from src.ingestion import tmdb_details_ingest
from src.ingestion.build_candidate_pool import fetch_sweep, sweeps
from src.ingestion.catalog_selector import select_candidates
from src.ingestion.normalize_movie_details import normalize_movie_details
from src.ingestion.tmdb_client import TMDBClient


def test_sweeps_cover_every_year_without_gaps():
    queries = sweeps(date(2026, 6, 1), min_votes=30)
    years = {
        q["release_date_gte"][:4] for q in queries if q.get("vote_count_gte") == 30 and "release_date_gte" in q
    }

    assert years == {str(y) for y in range(1920, 2027)}
    assert queries[0]["release_date_lte"] == "1919-12-31"
    assert any(q.get("original_language") == "es" for q in queries)


def test_a_sweep_reads_all_its_pages_up_to_its_limit():
    class Client:
        def __init__(self):
            self.pages = []

        def discover_movies(self, page, **params):
            self.pages.append(page)
            return {"results": [{"id": page}], "total_pages": 4}

    client = Client()
    assert [m["id"] for m in fetch_sweep(client, {})] == [1, 2, 3, 4]
    assert [m["id"] for m in fetch_sweep(client, {"max_pages": 2})] == [1, 2]


def test_new_films_survive_the_selection():
    old = [
        {"id": i, "vote_average": 8, "vote_count": 9000, "release_date": "1999-01-01"}
        for i in range(200)
    ]
    new = {
        "id": 999,
        "vote_count": 0,
        "popularity": 50,
        "release_date": date.today().isoformat(),
    }

    assert 999 in {m["id"] for m in select_candidates([*old, new], target_size=100)}


def test_only_spanish_offers_are_stored():
    movie = {"id": 1, "watch/providers": {"results": {"ES": {"flatrate": []}, "US": {}}}}

    assert normalize_movie_details(movie)["watch/providers"] == {
        "results": {"ES": {"flatrate": []}}
    }


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("TMDB_API_TOKEN", "test-token")
    monkeypatch.setattr("src.ingestion.tmdb_client.time.sleep", lambda seconds: None)
    return TMDBClient()


class Response:
    def __init__(self, status, payload=None):
        self.status_code = status
        self.headers = {}
        self.payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self.payload


def test_client_waits_out_rate_limits(client, monkeypatch):
    replies = [Response(429), Response(503), Response(200, {"id": 7})]
    monkeypatch.setattr(client.session, "get", lambda *a, **k: replies.pop(0))

    assert client.get_movie(7) == {"id": 7}


def test_client_does_not_insist_on_a_missing_film(client, monkeypatch):
    calls = []
    monkeypatch.setattr(
        client.session, "get", lambda *a, **k: calls.append(1) or Response(404)
    )

    with pytest.raises(RuntimeError):
        client.get_movie(7)
    assert len(calls) == 1


def test_download_resumes_and_records_failures(tmp_path, monkeypatch):
    catalog = tmp_path / "selected.json"
    catalog.write_text(json.dumps({"movies": [{"id": i} for i in (1, 2, 3)]}))
    details = tmp_path / "details.jsonl"
    details.write_text('{"id": 1}\n')
    checkpoint = tmp_path / "checkpoint.json"

    class Client:
        def get_movie_details(self, movie_id):
            if movie_id == 3:
                raise RuntimeError("boom")
            return {"id": movie_id}

    monkeypatch.setattr(tmdb_details_ingest, "TMDBClient", Client)
    monkeypatch.setattr(tmdb_details_ingest, "CATALOG_FILE", catalog)
    monkeypatch.setattr(tmdb_details_ingest, "RAW_DATA_DIR", tmp_path)
    monkeypatch.setattr(tmdb_details_ingest, "PROCESSED_DATA_DIR", tmp_path)
    monkeypatch.setattr(tmdb_details_ingest, "JSONL_FILE", details)
    monkeypatch.setattr(tmdb_details_ingest, "CHECKPOINT_FILE", checkpoint)

    tmdb_details_ingest.ingest_details()

    assert [json.loads(x)["id"] for x in details.read_text().splitlines()] == [1, 2]
    assert json.loads(checkpoint.read_text())["failed_ids"] == [3]
