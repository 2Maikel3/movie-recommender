"""Turn TV series records into the same shape as film records.

The rest of the pipeline (texts, moods, index, vectors) then treats both alike, and one
search finds either of them.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.database.catalog_loader import load_movies
from src.pipeline.contract import MOVIE, SERIES

# TMDB files series under broader genres than films. Joint ones are split so that
# "science fiction" means the same for both.
SPLIT_GENRES = {
    "Action & Adventure": ("Action", "Adventure"),
    "Sci-Fi & Fantasy": ("Science Fiction", "Fantasy"),
    "War & Politics": ("War", "Politics"),
}
RENAMED_GENRES = {"Kids": "Family"}

# Words in a series' keywords that tell which half of a joint genre it belongs to.
GENRE_EVIDENCE = {
    "Science Fiction": (
        "space", "alien", "robot", "android", "artificial intelligence", "future",
        "dystopia", "time travel", "cyberpunk", "spaceship", "post-apocalyptic",
        "clone", "parallel universe", "virtual reality", "science fiction", "mecha",
        "superhero", "genetic", "technology", "mutant",
    ),
    "Fantasy": (
        "magic", "dragon", "witch", "wizard", "vampire", "werewolf", "supernatural",
        "fairy", "sword and sorcery", "mythology", "demon", "ghost", "fantasy",
        "based on fairy tale", "curse", "isekai", "god", "elves",
    ),
    "War": (
        "war", "army", "soldier", "military", "battle", "nazi", "navy", "resistance",
    ),
    "Politics": (
        "politics", "political", "president", "government", "election", "prime minister",
        "white house", "diplomacy", "corruption", "conspiracy", "espionage",
        "royal", "monarchy",
    ),
}


# TMDB has no such genres for series: only their keywords tell.
KEYWORD_GENRES = {
    "Horror": r"horror|zombie|haunted house|haunting|slasher",
    "Thriller": r"thriller|suspense|suspenseful",
    "Romance": r"romance|romcom|romantic comedy|romantic drama|love triangle|first love",
    "History": r"historical|historical (?:drama|fiction)|period (?:drama|piece)",
    "Music": r"music|rock band|girl band|boy band|singer|idol group|musician",
}


def keyword_genres(keywords: list[str]) -> list[str]:
    """Genres of films that only the keywords of a series reveal."""

    return [
        genre
        for genre, pattern in KEYWORD_GENRES.items()
        # The whole keyword, or its last words: "gothic horror", not "horror spoof".
        if any(re.search(rf"(?:^|[ -])(?:{pattern})$", keyword) for keyword in keywords)
    ]


def _shows(genre: str, keywords: list[str]) -> bool:
    """True when a keyword contains one of the clues of the genre as a whole word."""

    clues = "|".join(re.escape(clue) for clue in GENRE_EVIDENCE[genre])
    pattern = re.compile(rf"\b(?:{clues})(?:s|es)?\b")
    return any(pattern.search(keyword) for keyword in keywords)


def film_genres(genres: list[str], keywords: list[str]) -> list[str]:
    """TMDB series genres in the terms used for films."""

    keywords = [keyword.lower() for keyword in keywords]
    result: list[str] = []
    for genre in genres:
        if genre in SPLIT_GENRES:
            halves = SPLIT_GENRES[genre]
            if halves[0] in GENRE_EVIDENCE:
                # With clues for just one half, keep that one; otherwise keep both.
                halves = [h for h in halves if _shows(h, keywords)] or halves
            result.extend(halves)
        else:
            result.append(RENAMED_GENRES.get(genre, genre))
    result.extend(keyword_genres(keywords))
    return list(dict.fromkeys(result))


def _translations(series: dict) -> list[dict]:
    """Spanish from Spain and English from the US go first: the first one is used."""

    preferred = {"ES", "US"}
    ordered = sorted(
        series.get("translations") or [],
        key=lambda item: item.get("iso_3166_1") not in preferred,
    )
    merged: dict[str, dict] = {}
    for item in ordered:
        language = item.get("iso_639_1")
        data = merged.setdefault(language, {"title": "", "overview": "", "tagline": ""})
        # Spain often leaves the name empty when it is the original one: do not
        # borrow another country's title for a Spanish series.
        own = language == series.get("original_language")
        for key, source in (("title", "name"), ("overview", "overview"), ("tagline", "tagline")):
            if not (own and key == "title"):
                data[key] = data[key] or (item.get("data") or {}).get(source)
    return [{"iso_639_1": language, "data": data} for language, data in merged.items()]


def as_film_record(series: dict) -> dict:
    keywords = series.get("keywords") or []
    genres = film_genres(
        [g["name"] for g in series.get("genres") or [] if g.get("name")],
        [k["name"] for k in keywords if k.get("name")],
    )
    minutes = [m for m in series.get("episode_run_time") or [] if m]
    return {
        "media": SERIES,
        "id": series["id"],
        "adult": series.get("adult", False),
        "title": series.get("name"),
        "original_title": series.get("original_name"),
        "original_language": series.get("original_language"),
        "overview": series.get("overview"),
        "tagline": series.get("tagline"),
        "release_date": series.get("first_air_date"),
        "last_air_date": series.get("last_air_date"),
        "in_production": bool(series.get("in_production")),
        "seasons": series.get("number_of_seasons"),
        "episodes": series.get("number_of_episodes"),
        "runtime": minutes[0] if minutes else None,
        "genres": [{"name": name} for name in genres],
        "keywords": {"keywords": keywords},
        "credits": {
            "cast": [
                {**person, "order": order}
                for order, person in enumerate(series.get("cast") or [])
            ],
            "crew": [
                {**person, "job": "Creator"} for person in series.get("created_by") or []
            ],
        },
        "translations": _translations(series),
        "poster_path": series.get("poster_path"),
        "popularity": series.get("popularity"),
        "vote_average": series.get("vote_average"),
        "vote_count": series.get("vote_count"),
        "watch/providers": series.get("watch/providers") or {},
    }


def load_series(path: Path) -> list[dict]:
    return [as_film_record(series) for series in load_movies(path)]


def media_of(record: dict) -> str:
    return record.get("media", MOVIE)


__all__ = ["as_film_record", "film_genres", "load_series", "media_of"]
