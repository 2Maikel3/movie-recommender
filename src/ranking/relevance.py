"""Which titles are worth having: well rated, or known by a lot of people."""

from datetime import date, timedelta

MIN_RATING = 6.5
# Below the rating, a title stays if this many people voted: it is one people look for.
KNOWN_VOTES = 500
# New releases have no settled rating yet.
RECENT_DAYS = 180
RECENT_MIN_POPULARITY = 5


def is_relevant(item: dict, today: date | None = None) -> bool:
    """Works on TMDB films and series, both listings and details."""

    if (item.get("vote_average") or 0) >= MIN_RATING:
        return True
    if (item.get("vote_count") or 0) >= KNOWN_VOTES:
        return True
    released = item.get("release_date") or item.get("first_air_date") or ""
    since = ((today or date.today()) - timedelta(days=RECENT_DAYS)).isoformat()
    return released >= since and (item.get("popularity") or 0) >= RECENT_MIN_POPULARITY
