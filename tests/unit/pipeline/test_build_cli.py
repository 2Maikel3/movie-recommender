from src.ingestion.normalize_movie_details import normalize_movie_details
from src.pipeline.build import main
from src.pipeline.export import read_package


def test_cli_builds_a_package(tmp_path, fixture_movies_path):
    main(
        [
            "--input", str(fixture_movies_path),
            "--output", str(tmp_path),
            "--embedder", "hashing:32",
            "--neighbors", "4",
        ]
    )

    assert read_package(tmp_path)["manifest"]["film_count"] == 10


def test_normalizer_keeps_only_supported_translations():
    raw = {
        "id": 1,
        "translations": {
            "translations": [
                {"iso_639_1": "es", "data": {"title": "Hola", "overview": "o", "homepage": "x"}},
                {"iso_639_1": "fr", "data": {"title": "Salut"}},
            ]
        },
    }

    result = normalize_movie_details(raw)

    assert [t["iso_639_1"] for t in result["translations"]] == ["es"]
    assert result["translations"][0]["data"] == {
        "title": "Hola", "overview": "o", "tagline": None,
    }
