PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS films (
    tmdb_id INTEGER PRIMARY KEY,
    imdb_id TEXT,

    title_original TEXT NOT NULL,
    title_en TEXT,

    overview_en TEXT,

    release_date TEXT,
    release_year INTEGER,

    runtime_minutes INTEGER,

    original_language TEXT,

    vote_average REAL,
    vote_count INTEGER,
    popularity REAL,

    adult INTEGER NOT NULL DEFAULT 0,
    video INTEGER NOT NULL DEFAULT 0,

    status TEXT,
    tagline TEXT,

    poster_path TEXT,
    backdrop_path TEXT,

    collection_id INTEGER,
    collection_name TEXT,

    refreshed_at TEXT NOT NULL,
    catalog_version TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS genres (
    genre_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);


CREATE TABLE IF NOT EXISTS film_genres (
    tmdb_id INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,

    PRIMARY KEY (tmdb_id, genre_id),

    FOREIGN KEY (tmdb_id)
        REFERENCES films(tmdb_id)
        ON DELETE CASCADE,

    FOREIGN KEY (genre_id)
        REFERENCES genres(genre_id)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS countries (
    country_code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS film_countries (
    tmdb_id INTEGER NOT NULL,
    country_code TEXT NOT NULL,

    PRIMARY KEY (tmdb_id, country_code),

    FOREIGN KEY (tmdb_id)
        REFERENCES films(tmdb_id)
        ON DELETE CASCADE,

    FOREIGN KEY (country_code)
        REFERENCES countries(country_code)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS people (
    person_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS film_credits (
    tmdb_id INTEGER NOT NULL,
    person_id INTEGER NOT NULL,

    role TEXT NOT NULL,
    character_name TEXT,
    department TEXT,
    job TEXT,
    cast_order INTEGER,

    PRIMARY KEY (
        tmdb_id,
        person_id,
        role,
        job
    ),

    FOREIGN KEY (tmdb_id)
        REFERENCES films(tmdb_id)
        ON DELETE CASCADE,

    FOREIGN KEY (person_id)
        REFERENCES people(person_id)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS keywords (
    keyword_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);


CREATE TABLE IF NOT EXISTS film_keywords (
    tmdb_id INTEGER NOT NULL,
    keyword_id INTEGER NOT NULL,

    PRIMARY KEY (tmdb_id, keyword_id),

    FOREIGN KEY (tmdb_id)
        REFERENCES films(tmdb_id)
        ON DELETE CASCADE,

    FOREIGN KEY (keyword_id)
        REFERENCES keywords(keyword_id)
        ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS providers (
    provider_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    logo_path TEXT
);


CREATE TABLE IF NOT EXISTS film_provider_offers (
    tmdb_id INTEGER NOT NULL,
    provider_id INTEGER NOT NULL,

    region TEXT NOT NULL,

    offer_type TEXT NOT NULL,

    provider_link TEXT,
    fetched_at TEXT NOT NULL,

    PRIMARY KEY (
        tmdb_id,
        provider_id,
        region,
        offer_type
    ),

    FOREIGN KEY (tmdb_id)
        REFERENCES films(tmdb_id)
        ON DELETE CASCADE,

    FOREIGN KEY (provider_id)
        REFERENCES providers(provider_id)
        ON DELETE CASCADE,

    CHECK (
        offer_type IN (
            'flatrate',
            'free',
            'ads',
            'rent',
            'buy'
        )
    )
);


CREATE INDEX IF NOT EXISTS idx_films_release_year
    ON films(release_year);


CREATE INDEX IF NOT EXISTS idx_films_original_language
    ON films(original_language);


CREATE INDEX IF NOT EXISTS idx_films_vote_average
    ON films(vote_average);


CREATE INDEX IF NOT EXISTS idx_films_popularity
    ON films(popularity);


CREATE INDEX IF NOT EXISTS idx_film_credits_person
    ON film_credits(person_id);


CREATE INDEX IF NOT EXISTS idx_film_provider_region
    ON film_provider_offers(region);


CREATE INDEX IF NOT EXISTS idx_film_provider_type
    ON film_provider_offers(offer_type);

CREATE TABLE IF NOT EXISTS film_search (
    tmdb_id INTEGER PRIMARY KEY,

    search_text TEXT NOT NULL,

    FOREIGN KEY (tmdb_id)
        REFERENCES films(tmdb_id)
        ON DELETE CASCADE
);


CREATE VIRTUAL TABLE IF NOT EXISTS film_search_fts
USING fts5(
    search_text,
    content='film_search',
    content_rowid='tmdb_id'
);


CREATE INDEX IF NOT EXISTS idx_film_search_tmdb_id
    ON film_search(tmdb_id);