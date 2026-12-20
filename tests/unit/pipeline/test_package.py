"""End-to-end build of the data package from the fixture catalogue."""

import json

import numpy as np
import pytest

from src.database.catalog_loader import load_movies
from src.pipeline.contract import (
    DATA_FILES,
    ContractError,
    validate_film,
    validate_manifest,
)
from src.pipeline.embedders import HashingEmbedder
from src.pipeline.export import build_package, read_package
from src.pipeline.films import (
    embedding_text,
    localised,
    normalise_title,
    providers_es,
)


@pytest.fixture(scope="module")
def built(tmp_path_factory, fixture_movies_path):
    output = tmp_path_factory.mktemp("package")
    movies = load_movies(fixture_movies_path)
    manifest = build_package(
        movies,
        fixture_movies_path,
        output,
        HashingEmbedder(64),
        neighbors=5,
        package_version="test",
    )
    return output, manifest, movies


def test_all_files_and_manifest_are_written(built):
    output, manifest, movies = built

    assert manifest["film_count"] == len([m for m in movies if not m["adult"]])
    for name in DATA_FILES:
        assert (output / name).exists()
        assert manifest["files"][name]["bytes"] == (output / name).stat().st_size


def test_reader_round_trips_the_package(built):
    output, manifest, movies = built
    package = read_package(output)

    n, d, k = manifest["film_count"], 64, manifest["neighbors"]["k"]
    assert package["vectors"].shape == (n, d)
    assert package["neighbor_indices"].shape == (n, k)
    assert [f["id"] for f in package["films"]] == [
        m["id"] for m in movies if not m["adult"]
    ]


def test_adult_titles_are_excluded(built):
    package = read_package(built[0])

    assert 110 not in {f["id"] for f in package["films"]}


def test_vectors_are_normalised_after_dequantising(built):
    package = read_package(built[0])
    scale = package["manifest"]["embedding"]["scale"]

    norms = np.linalg.norm(package["vectors"] / scale, axis=1)

    assert np.allclose(norms, 1.0, atol=0.08)


def test_neighbors_exclude_self_and_are_sorted(built):
    package = read_package(built[0])
    indices, scores = package["neighbor_indices"], package["neighbor_scores"]

    for row in range(len(indices)):
        assert row not in indices[row]
        assert list(scores[row]) == sorted(scores[row], reverse=True)


def test_sequel_is_nearest_neighbor_of_first_film(built):
    package = read_package(built[0])
    ids = [f["id"] for f in package["films"]]

    first = package["neighbor_indices"][ids.index(101)][0]

    assert ids[first] == 102


def test_title_index_finds_titles_in_both_languages(built):
    package = read_package(built[0])
    ids = [f["id"] for f in package["films"]]
    lookup = {entry["t"]: entry["i"] for entry in package["title_index"]}

    assert ids[lookup["arenas de arrakor"]] == 101
    assert ids[lookup["sands of arrakor"]] == 101
    assert ids[lookup["lluvia de neon"]] == 103


def test_spanish_text_with_english_fallback(built):
    films = {f["id"]: f for f in read_package(built[0])["films"]}

    assert films[101]["title"]["es"] == "Arenas de Arrakor"
    assert films[102]["title"]["es"] == films[102]["title"]["en"]
    assert films[102]["overview"]["es"]


def test_providers_for_spain(built):
    films = {f["id"]: f for f in read_package(built[0])["films"]}

    assert films[101]["providers_es"][0]["name"] == "Netflix"
    assert films[104]["providers_es"] == []


def test_tampered_file_is_rejected(tmp_path, fixture_movies_path):
    movies = load_movies(fixture_movies_path)
    build_package(
        movies, fixture_movies_path, tmp_path, HashingEmbedder(32), neighbors=3
    )
    (tmp_path / "films.json").write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="checksum"):
        read_package(tmp_path)


def test_build_is_reproducible(tmp_path, fixture_movies_path):
    movies = load_movies(fixture_movies_path)
    a, b = tmp_path / "a", tmp_path / "b"
    for out in (a, b):
        build_package(
            movies, fixture_movies_path, out, HashingEmbedder(32),
            neighbors=3, package_version="same",
        )

    for name in DATA_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes()


def test_contract_validation_rejects_bad_input():
    with pytest.raises(ContractError):
        validate_manifest({})

    with pytest.raises(ContractError):
        validate_film({"id": 1})


def test_helpers():
    assert normalise_title("Amor en París!") == "amor en paris"
    movie = {"id": 1, "title": "X", "overview": "Plot", "original_title": "X"}
    assert localised(movie)["overview"]["es"] == "Plot"
    assert providers_es(movie) == []
    assert "Plot: Plot" in embedding_text(movie)
    json.dumps(localised(movie))


def test_mood_profiles_are_exported(built):
    from src.pipeline.moods import MOODS

    package = read_package(built[0])
    vocabulary = package["moods"]

    assert package["manifest"]["moods"]["count"] == len(MOODS)
    assert [m["id"] for m in vocabulary["moods"]] == [m.id for m in MOODS]
    assert package["mood_scores"].shape == (
        package["manifest"]["film_count"],
        len(MOODS),
    )
    assert "sentir*" in vocabulary["feeling_terms"]
