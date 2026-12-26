"""The data-package contract shared by the offline pipeline and the web app.

Bump ``FORMAT_VERSION`` for any change the web app must know about.
"""

FORMAT_VERSION = 1

MANIFEST_FILE = "manifest.json"
FILMS_FILE = "films.json"
VECTORS_FILE = "vectors.i8.bin"
NEIGHBORS_FILE = "neighbors.bin"
TITLE_INDEX_FILE = "title_index.json"
MOODS_FILE = "moods.json"
MOOD_SCORES_FILE = "moods.u8.bin"
TERMS_FILE = "terms.txt"
POSTINGS_FILE = "postings.bin"
SEMANTIC_FILE = "semantic.bin"

DATA_FILES = (
    FILMS_FILE,
    VECTORS_FILE,
    NEIGHBORS_FILE,
    TITLE_INDEX_FILE,
)

# Optional: a package without them still loads; the web app then skips mood search.
OPTIONAL_FILES = (MOODS_FILE, MOOD_SCORES_FILE)

# Optional: without them the web app builds a weaker word-only index in memory.
SEARCH_FILES = (TERMS_FILE, POSTINGS_FILE, SEMANTIC_FILE)

LANGUAGES = ("es", "en")

# Kinds of title. A record without "media" is a film.
MOVIE = "movie"
SERIES = "tv"

# Vectors are L2-normalised floats quantised as round(x * VECTOR_SCALE).
VECTOR_SCALE = 127

REQUIRED_MANIFEST_KEYS = {
    "format_version": int,
    "package_version": str,
    "created_at": str,
    "film_count": int,
    "embedding": dict,
    "neighbors": dict,
    "languages": list,
    "files": dict,
}

REQUIRED_SERIES_KEYS = {"seasons", "episodes", "ended", "last_year"}

REQUIRED_FILM_KEYS = {
    "id",
    "media",
    "title",
    "year",
    "genres",
    "rating",
    "votes",
    "popularity",
    "quality",
    "poster",
    "runtime",
    "language",
    "overview",
    "providers_es",
}


class ContractError(ValueError):
    """The package does not follow the contract."""


def validate_manifest(manifest: dict) -> None:
    for key, expected in REQUIRED_MANIFEST_KEYS.items():
        if key not in manifest:
            raise ContractError(f"manifest is missing '{key}'")
        if not isinstance(manifest[key], expected):
            raise ContractError(
                f"manifest '{key}' must be {expected.__name__}"
            )

    if manifest["format_version"] != FORMAT_VERSION:
        raise ContractError(
            f"unsupported format_version {manifest['format_version']}"
        )

    for key in ("model", "dimensions", "scale"):
        if key not in manifest["embedding"]:
            raise ContractError(f"manifest embedding is missing '{key}'")

    if "k" not in manifest["neighbors"]:
        raise ContractError("manifest neighbors is missing 'k'")

    for name in DATA_FILES:
        entry = manifest["files"].get(name)
        if not entry or "sha256" not in entry or "bytes" not in entry:
            raise ContractError(f"manifest files is missing '{name}'")

    if "moods" in manifest:
        for key in ("count", "scale"):
            if key not in manifest["moods"]:
                raise ContractError(f"manifest moods is missing '{key}'")
        for name in OPTIONAL_FILES:
            if name not in manifest["files"]:
                raise ContractError(f"manifest files is missing '{name}'")

    if "search" in manifest:
        for key in ("terms", "postings", "semantic_terms", "dimensions"):
            if key not in manifest["search"]:
                raise ContractError(f"manifest search is missing '{key}'")
        for name in SEARCH_FILES:
            if name not in manifest["files"]:
                raise ContractError(f"manifest files is missing '{name}'")


def validate_film(film: dict) -> None:
    required = REQUIRED_FILM_KEYS
    if film.get("media") == SERIES:
        required = required | REQUIRED_SERIES_KEYS
    missing = required - film.keys()
    if missing:
        raise ContractError(
            f"film {film.get('id')} is missing {sorted(missing)}"
        )
