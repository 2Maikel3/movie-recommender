"""TV series next to films in the same package."""

from pathlib import Path

import pytest

from src.pipeline.build import main
from src.pipeline.export import add_search_index, is_publishable, read_package
from src.pipeline.films import localised
from src.pipeline.series import as_film_record, film_genres, load_series

SERIES = Path("tests/fixtures/series.jsonl")


@pytest.fixture(scope="module")
def package_dir(tmp_path_factory, fixture_movies_path):
    output = tmp_path_factory.mktemp("package")
    main(
        [
            "--input", str(fixture_movies_path),
            "--series", str(SERIES),
            "--output", str(output),
            "--embedder", "hashing:32",
        ]
    )
    return output


def test_films_and_series_share_the_package(package_dir):
    package = read_package(package_dir)

    assert package["manifest"]["media"] == {"movie": 9, "tv": 5}
    # TMDB numbers films and series apart, so the same id can be both.
    assert [f["media"] for f in package["films"] if f["id"] == 101] == ["movie", "tv"]


def test_series_keep_their_own_facts(package_dir):
    films = read_package(package_dir)["films"]
    throne = next(f for f in films if f["id"] == 503)

    assert throne["title"]["es"] == "El trono del dragón"
    assert (throne["year"], throne["last_year"]) == (2011, 2019)
    assert (throne["seasons"], throne["episodes"], throne["ended"]) == (8, 73, True)
    assert throne["directors"] == ["Pia Holm"]
    assert "seasons" not in films[0]


def test_neighbors_stay_within_films_or_series(package_dir):
    package = read_package(package_dir)
    media = [f["media"] for f in package["films"]]

    for row, near in enumerate(package["neighbor_indices"]):
        assert {media[i] for i in near} == {media[row]}
        assert row not in near


def test_index_can_be_rebuilt_with_series(package_dir, fixture_movies):
    updated = add_search_index([*fixture_movies, *load_series(SERIES)], package_dir)

    assert updated["film_count"] == 14


@pytest.mark.parametrize(
    ("genres", "keywords", "expected"),
    [
        (["Sci-Fi & Fantasy"], ["Dragon", "magic"], ["Fantasy"]),
        (["Sci-Fi & Fantasy"], ["robots"], ["Science Fiction"]),
        (["Sci-Fi & Fantasy"], ["friendship"], ["Science Fiction", "Fantasy"]),
        (["War & Politics"], ["presidential election"], ["Politics"]),
        (["War & Politics"], ["world war ii"], ["War"]),
        (["Action & Adventure", "Kids"], [], ["Action", "Adventure", "Family"]),
        (["War & Politics"], ["warden"], ["War", "Politics"]),
    ],
)
def test_genres_use_the_names_of_films(genres, keywords, expected):
    assert film_genres(genres, keywords) == expected


def test_series_without_a_plot_are_left_out():
    series = {"media": "tv", "poster_path": "/x.jpg", "vote_count": 50, "vote_average": 7, "translations": []}

    assert not is_publishable({**series, "overview": ""})
    assert is_publishable({**series, "overview": "A plot."})


@pytest.mark.parametrize(
    ("keywords", "expected"),
    [
        (["gothic horror", "psychological thriller"], ["Drama", "Horror", "Thriller"]),
        (["horror spoof", "terrorism", "bromance"], ["Drama"]),
        (["office romance", "period drama"], ["Drama", "Romance", "History"]),
    ],
)
def test_keywords_reveal_genres_series_do_not_have(keywords, expected):
    assert film_genres(["Drama"], keywords) == expected


def test_original_title_is_kept_when_the_translation_is_empty():
    series = {
        "id": 1, "name": "Money Heist", "original_name": "La casa de papel",
        "original_language": "es",
        "translations": [
            {"iso_639_1": "es", "iso_3166_1": "ES", "data": {"name": "", "overview": "o"}},
            {"iso_639_1": "es", "iso_3166_1": "MX", "data": {"name": "Otro"}},
        ],
    }

    titles = localised(as_film_record(series))["title"]

    assert titles == {"es": "La casa de papel", "en": "Money Heist"}
