import os
import time

import requests
from dotenv import load_dotenv


load_dotenv()


class TMDBClient:
    """Client for the TMDB API."""

    BASE_URL = "https://api.themoviedb.org/3"
    MAX_ATTEMPTS = 5

    def __init__(self) -> None:
        token = os.getenv("TMDB_API_TOKEN")

        if not token:
            raise RuntimeError(
                "TMDB_API_TOKEN is not configured."
            )

        self.session = requests.Session()

        self.session.headers.update(
            {
                "Authorization": (
                    f"Bearer {token}"
                ),
                "Accept": "application/json",
            }
        )

    def _get(
        self,
        endpoint: str,
        params: dict | None = None,
    ) -> dict:
        """Perform a GET request, waiting out rate limits and brief failures."""

        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            last = attempt == self.MAX_ATTEMPTS
            try:
                response = self.session.get(
                    f"{self.BASE_URL}{endpoint}",
                    params=params,
                    timeout=30,
                )
            except (requests.ConnectionError, requests.Timeout):
                if last:
                    raise
                time.sleep(2**attempt)
                continue

            if (response.status_code == 429 or response.status_code >= 500) and not last:
                retry_after = response.headers.get("Retry-After", "")
                time.sleep(int(retry_after) if retry_after.isdigit() else 2**attempt)
                continue

            response.raise_for_status()
            return response.json()

        raise RuntimeError("unreachable")

    def discover_movies(
        self,
        page: int = 1,
        sort_by: str = "popularity.desc",
        vote_count_gte: int | None = None,
        vote_count_lte: int | None = None,
        vote_average_gte: float | None = None,
        release_date_gte: str | None = None,
        release_date_lte: str | None = None,
        original_language: str | None = None,
        genres: str | None = None,
    ) -> dict:
        """
        Discover movies using TMDB filters.

        Parameters
        ----------
        page:
            TMDB page number.

        sort_by:
            TMDB sorting expression.

        vote_count_gte:
            Minimum number of votes.

        vote_average_gte:
            Minimum TMDB rating.

        release_date_gte:
            Minimum release date, YYYY-MM-DD.

        release_date_lte:
            Maximum release date, YYYY-MM-DD.

        original_language:
            ISO 639-1 language code.

        genres:
            TMDB genre IDs separated by '|'.
        """

        params = {
            "page": page,
            "sort_by": sort_by,
            "include_adult": "false",
            "include_video": "false",
        }

        if vote_count_gte is not None:
            params[
                "vote_count.gte"
            ] = vote_count_gte

        if vote_count_lte is not None:
            params[
                "vote_count.lte"
            ] = vote_count_lte
            
        if vote_average_gte is not None:
            params[
                "vote_average.gte"
            ] = vote_average_gte

        if release_date_gte is not None:
            params[
                "primary_release_date.gte"
            ] = release_date_gte

        if release_date_lte is not None:
            params[
                "primary_release_date.lte"
            ] = release_date_lte

        if original_language is not None:
            params[
                "with_original_language"
            ] = original_language

        if genres is not None:
            params[
                "with_genres"
            ] = genres

        return self._get(
            "/discover/movie",
            params=params,
        )

    def get_movie(
        self,
        movie_id: int,
    ) -> dict:
        """Get basic movie information."""

        return self._get(
            f"/movie/{movie_id}"
        )

    def get_movie_details(
        self,
        movie_id: int,
    ) -> dict:
        """Get detailed information for a movie."""

        return self._get(
            f"/movie/{movie_id}",
            params={
                "append_to_response": (
                    "credits,"
                    "keywords,"
                    "external_ids,"
                    "translations,"
                    "watch/providers"
                )
            },
        )
    def discover_series(
        self,
        page: int = 1,
        sort_by: str = "popularity.desc",
        vote_count_gte: int | None = None,
        first_air_date_gte: str | None = None,
        first_air_date_lte: str | None = None,
        original_language: str | None = None,
    ) -> dict:
        """Discover TV series. Same meaning as in ``discover_movies``."""

        optional = {
            "vote_count.gte": vote_count_gte,
            "first_air_date.gte": first_air_date_gte,
            "first_air_date.lte": first_air_date_lte,
            "with_original_language": original_language,
        }
        return self._get(
            "/discover/tv",
            params={
                "page": page,
                "sort_by": sort_by,
                "include_adult": "false",
                **{k: v for k, v in optional.items() if v is not None},
            },
        )

    def get_series_details(self, series_id: int) -> dict:
        """Get detailed information for a TV series."""

        return self._get(
            f"/tv/{series_id}",
            params={
                "append_to_response": (
                    "aggregate_credits,keywords,translations,watch/providers"
                )
            },
        )
