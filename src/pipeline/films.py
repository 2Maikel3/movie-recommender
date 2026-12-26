"""Turn raw TMDB detail records into the film records the web app serves."""

from __future__ import annotations

import re
import unicodedata

from src.pipeline.contract import LANGUAGES, MOVIE, SERIES
from src.ranking.quality_score import (
    RatingParameters,
    calculate_global_mean,
    calculate_vote_threshold,
    weighted_rating,
)

MAX_CAST_IN_TEXT = 10
OFFER_TYPES = ("flatrate", "free", "ads", "rent", "buy")


def clean(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def normalise_title(text: str) -> str:
    """Lower-case, accent-free, punctuation-free form used for title matching."""

    decomposed = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def translation(movie: dict, language: str) -> dict:
    for item in movie.get("translations", []):
        if item.get("iso_639_1") == language:
            return item.get("data") or {}
    return {}


def localised(movie: dict) -> dict[str, dict[str, str]]:
    """Title and overview per language, falling back to the English TMDB fields."""

    result = {"title": {}, "overview": {}}

    for language in LANGUAGES:
        data = translation(movie, language)
        # TMDB leaves a translation empty when it matches the original title.
        own = movie.get("original_title") if language == movie.get("original_language") else ""
        result["title"][language] = clean(
            data.get("title") or own or (movie.get("title") if language == "en" else "")
        )
        result["overview"][language] = clean(
            data.get("overview")
            or (movie.get("overview") if language == "en" else "")
        )

    # A missing Spanish text falls back to the other language so the UI never shows blanks.
    for field in ("title", "overview"):
        for language in LANGUAGES:
            if not result[field][language]:
                other = next(
                    (
                        result[field][x]
                        for x in LANGUAGES
                        if result[field][x]
                    ),
                    "",
                )
                result[field][language] = other or clean(
                    movie.get("original_title")
                )

    return result


def names(items, key="name") -> list[str]:
    return [clean(item.get(key)) for item in items if item.get(key)]


def directors(movie: dict) -> list[str]:
    """Directors of a film or creators of a series."""

    crew = movie.get("credits", {}).get("crew", [])
    return [
        clean(person["name"])
        for person in crew
        if person.get("job") in ("Director", "Creator") and person.get("name")
    ]


def cast(movie: dict, limit: int = MAX_CAST_IN_TEXT) -> list[str]:
    people = sorted(
        movie.get("credits", {}).get("cast", []),
        key=lambda person: person.get("order", 9999),
    )
    return [clean(p["name"]) for p in people[:limit] if p.get("name")]


def embedding_text(movie: dict) -> str:
    """Multilingual document that is embedded for each film."""

    texts = localised(movie)
    titles = {
        texts["title"]["en"],
        texts["title"]["es"],
        clean(movie.get("original_title")),
    }
    overviews = []

    for language in LANGUAGES:
        value = texts["overview"][language]
        if value and value not in overviews:
            overviews.append(value)

    sections = [
        "Title: " + " / ".join(sorted(t for t in titles if t)),
        *(f"Plot: {value}" for value in overviews),
        "Genres: " + ", ".join(names(movie.get("genres", []))),
        "Keywords: "
        + ", ".join(names(movie.get("keywords", {}).get("keywords", []))),
        "Director: " + ", ".join(directors(movie)),
        "Cast: " + ", ".join(cast(movie)),
    ]

    return "\n".join(s for s in sections if s.split(": ", 1)[-1])


def providers_es(movie: dict) -> list[dict]:
    spain = movie.get("watch/providers", {}).get("results", {}).get("ES", {})
    offers = []

    for offer_type in OFFER_TYPES:
        for offer in spain.get(offer_type, []):
            if offer.get("provider_id") is None or not offer.get("provider_name"):
                continue
            offers.append(
                {
                    "id": offer["provider_id"],
                    "name": offer["provider_name"],
                    "type": offer_type,
                    "logo": offer.get("logo_path"),
                }
            )

    return offers


def rating_parameters(movies: list[dict]) -> RatingParameters:
    ratings = [
        (m.get("vote_average") or 0.0, m.get("vote_count") or 0)
        for m in movies
    ]
    return RatingParameters(
        global_mean=calculate_global_mean(ratings),
        min_votes=calculate_vote_threshold(ratings),
    )


def year_of(day: str | None) -> int | None:
    year = (day or "")[:4]
    return int(year) if year.isdigit() else None


def series_facts(series: dict) -> dict:
    return {
        "seasons": series.get("seasons"),
        "episodes": series.get("episodes"),
        "ended": not series.get("in_production"),
        "last_year": year_of(series.get("last_air_date")),
    }


def build_film(movie: dict, parameters: RatingParameters) -> dict:
    texts = localised(movie)
    media = movie.get("media", MOVIE)

    return {
        "id": int(movie["id"]),
        "media": media,
        "title": {
            **texts["title"],
            "original": clean(movie.get("original_title")),
        },
        "overview": texts["overview"],
        "year": year_of(movie.get("release_date")),
        "genres": names(movie.get("genres", [])),
        "rating": movie.get("vote_average") or 0.0,
        "votes": movie.get("vote_count") or 0,
        "popularity": movie.get("popularity") or 0.0,
        "quality": round(
            weighted_rating(
                movie.get("vote_average") or 0.0,
                movie.get("vote_count") or 0,
                parameters,
            ),
            4,
        ),
        "poster": movie.get("poster_path"),
        "runtime": movie.get("runtime"),
        "language": movie.get("original_language"),
        "directors": directors(movie),
        "cast": cast(movie, 5),
        "providers_es": providers_es(movie),
        **(series_facts(movie) if media == SERIES else {}),
    }
