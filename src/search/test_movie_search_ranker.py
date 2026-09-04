import pytest

from src.search.movie_search_ranker import MovieSearchRanker


@pytest.fixture
def ranker():
    return MovieSearchRanker()


def movie(title, tmdb_id=1):
    return {
        "tmdb_id": tmdb_id,
        "title": title,
    }


# ============================================================
# BASIC SCORING TESTS
# ============================================================

def test_exact_match(ranker):
    score = ranker.score(
        "Interstellar",
        movie("Interstellar"),
    )

    assert score > 1.0


def test_prefix_match(ranker):
    exact_score = ranker.score(
        "Inter",
        movie("Interstellar"),
    )

    unrelated_score = ranker.score(
        "Inter",
        movie("Batman"),
    )

    assert exact_score > unrelated_score


def test_word_match(ranker):
    score = ranker.score(
        "Dark Knight",
        movie("The Dark Knight"),
    )

    assert score > 0


# ============================================================
# RANKING TESTS
# ============================================================

def test_exact_match_ranks_first(ranker):
    candidates = [
        movie(
            "Interstellar: Nolan's Odyssey",
            1,
        ),
        movie(
            "Interstellar",
            2,
        ),
        movie(
            "Stargate",
            3,
        ),
    ]

    results = ranker.rank(
        "Interstellar",
        candidates,
        limit=3,
    )

    assert results[0]["title"] == "Interstellar"


def test_dark_knight_ranking(ranker):
    candidates = [
        movie(
            "The Dark Knight Rises",
            1,
        ),
        movie(
            "Batman: The Dark Knight Returns, Part 2",
            2,
        ),
        movie(
            "The Dark Knight",
            3,
        ),
        movie(
            "The Substance",
            4,
        ),
    ]

    results = ranker.rank(
        "Dark Knight",
        candidates,
        limit=4,
    )

    assert results[0]["title"] == "The Dark Knight"


# ============================================================
# EDGE CASES
# ============================================================

def test_empty_candidates(ranker):
    results = ranker.rank(
        "Interstellar",
        [],
    )

    assert results == []


def test_invalid_limit(ranker):
    with pytest.raises(ValueError):
        ranker.rank(
            "Interstellar",
            [movie("Interstellar")],
            limit=0,
        )


def test_negative_weight():
    with pytest.raises(ValueError):
        MovieSearchRanker(
            exact_weight=-1,
        )


def test_all_zero_weights():
    with pytest.raises(ValueError):
        MovieSearchRanker(
            exact_weight=0,
            prefix_weight=0,
            word_weight=0,
            fuzzy_weight=0,
        )


# ============================================================
# FUZZY MATCHING TESTS
# ============================================================

def test_typo_interstellar(ranker):
    candidates = [
        movie(
            "Interstellar",
            157336,
        ),
        movie(
            "Interstellar: Nolan's Odyssey",
            301959,
        ),
        movie(
            "The Internship",
            257211,
        ),
        movie(
            "The Interview",
            850804,
        ),
    ]

    results = ranker.rank(
        "Interstelar",
        candidates,
        limit=4,
    )

    assert results[0]["title"] == "Interstellar"


def test_typo_dark_knight(ranker):
    candidates = [
        movie(
            "The Dark Knight",
            155,
        ),
        movie(
            "The Dark Knight Rises",
            49026,
        ),
        movie(
            "Batman: The Dark Knight Returns, Part 2",
            142061,
        ),
        movie(
            "The Substance",
            933260,
        ),
    ]

    results = ranker.rank(
        "Dark Knigt",
        candidates,
        limit=4,
    )

    assert results[0]["title"] == "The Dark Knight"


def test_exact_title_beats_longer_related_title(ranker):
    candidates = [
        movie(
            "Batman: The Dark Knight Returns, Part 2",
            142061,
        ),
        movie(
            "The Dark Knight Rises",
            49026,
        ),
        movie(
            "The Dark Knight",
            155,
        ),
    ]

    results = ranker.rank(
        "Dark Knight",
        candidates,
        limit=3,
    )

    assert results[0]["title"] == "The Dark Knight"


def test_title_starting_with_query_is_preferred(ranker):
    candidates = [
        movie(
            "The Internship",
            257211,
        ),
        movie(
            "Interstellar",
            157336,
        ),
        movie(
            "The Interview",
            850804,
        ),
    ]

    results = ranker.rank(
        "Inter",
        candidates,
        limit=3,
    )

    assert results[0]["title"] == "Interstellar"