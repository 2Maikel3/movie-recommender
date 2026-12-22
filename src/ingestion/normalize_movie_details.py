

MAX_CAST = 15
MAX_CREW = 20
SUPPORTED_LANGUAGES = {"es", "en"}
# Offers for every country are over 80 % of a TMDB record; the web only shows these.
WATCH_COUNTRIES = {"ES"}


def normalize_movie_details(movie: dict) -> dict:
    """
    Keep only the TMDB fields required by Movie Finder.

    The raw API response may contain hundreds of credits.
    We intentionally reduce it before storing the catalogue.
    """

    normalized = {
        "adult": movie.get("adult", False),
        "backdrop_path": movie.get("backdrop_path"),
        "belongs_to_collection": movie.get(
            "belongs_to_collection"
        ),
        "budget": movie.get("budget"),
        "genres": movie.get("genres", []),
        "homepage": movie.get("homepage"),
        "id": movie.get("id"),
        "imdb_id": movie.get("imdb_id"),
        "origin_country": movie.get(
            "origin_country",
            [],
        ),
        "original_language": movie.get(
            "original_language"
        ),
        "original_title": movie.get(
            "original_title"
        ),
        "overview": movie.get("overview"),
        "popularity": movie.get("popularity"),
        "poster_path": movie.get("poster_path"),
        "production_companies": movie.get(
            "production_companies",
            [],
        ),
        "production_countries": movie.get(
            "production_countries",
            [],
        ),
        "release_date": movie.get(
            "release_date"
        ),
        "revenue": movie.get("revenue"),
        "runtime": movie.get("runtime"),
        "spoken_languages": movie.get(
            "spoken_languages",
            [],
        ),
        "status": movie.get("status"),
        "tagline": movie.get("tagline"),
        "title": movie.get("title"),
        "video": movie.get("video", False),
        "vote_average": movie.get(
            "vote_average"
        ),
        "vote_count": movie.get(
            "vote_count"
        ),
    }

    # -------------------------------------------------
    # Translations (only the languages the app serves)
    # -------------------------------------------------

    normalized["translations"] = [
        {
            "iso_639_1": item.get("iso_639_1"),
            "data": {
                "title": item.get("data", {}).get("title"),
                "overview": item.get("data", {}).get("overview"),
                "tagline": item.get("data", {}).get("tagline"),
            },
        }
        for item in movie.get("translations", {}).get(
            "translations",
            [],
        )
        if item.get("iso_639_1") in SUPPORTED_LANGUAGES
    ]

    # -------------------------------------------------
    # Credits
    # -------------------------------------------------

    credits = movie.get(
        "credits",
        {},
    )

    cast = credits.get(
        "cast",
        [],
    )

    crew = credits.get(
        "crew",
        [],
    )

    normalized_cast = []

    for person in cast[:MAX_CAST]:

        normalized_cast.append(
            {
                "id": person.get("id"),
                "name": person.get("name"),
                "character": person.get(
                    "character"
                ),
                "order": person.get(
                    "order"
                ),
                "profile_path": person.get(
                    "profile_path"
                ),
            }
        )

    normalized_crew = []

    for person in crew:

        job = person.get("job")

        if job not in {
            "Director",
            "Writer",
            "Screenplay",
            "Story",
        }:
            continue

        normalized_crew.append(
            {
                "id": person.get("id"),
                "name": person.get("name"),
                "job": job,
                "department": person.get(
                    "department"
                ),
            }
        )

        if len(normalized_crew) >= MAX_CREW:
            break

    normalized["credits"] = {
        "cast": normalized_cast,
        "crew": normalized_crew,
    }

    # -------------------------------------------------
    # Keywords
    # -------------------------------------------------

    keywords = movie.get(
        "keywords",
        {},
    )

    normalized["keywords"] = {
        "keywords": [
            {
                "id": keyword.get("id"),
                "name": keyword.get("name"),
            }
            for keyword in keywords.get(
                "keywords",
                [],
            )
        ]
    }

    # -------------------------------------------------
    # External IDs
    # -------------------------------------------------

    external_ids = movie.get(
        "external_ids",
        {}
    )

    normalized["external_ids"] = {
        "imdb_id": external_ids.get(
            "imdb_id"
        ),
        "wikidata_id": external_ids.get(
            "wikidata_id"
        ),
    }

    # -------------------------------------------------
    # Watch providers
    # -------------------------------------------------

    watch_providers = movie.get(
        "watch/providers",
        {}
    )

    normalized["watch/providers"] = {
        "results": {
            country: offers
            for country, offers in (watch_providers.get("results") or {}).items()
            if country in WATCH_COUNTRIES
        }
    }

    return normalized
