export type Lang = "es" | "en";

/** A film or a TV series. */
export type Media = "movie" | "tv";

export interface Provider {
  id: number;
  name: string;
  type: "flatrate" | "free" | "ads" | "rent" | "buy";
  logo: string | null;
}

/** A film or a series: `media` tells which. TMDB ids are only unique within each kind. */
export interface Film {
  id: number;
  media: Media;
  title: Record<Lang | "original", string>;
  overview: Record<Lang, string>;
  year: number | null;
  genres: string[];
  rating: number;
  votes: number;
  popularity: number;
  quality: number;
  poster: string | null;
  /** Minutes of a film, or of one episode. */
  runtime: number | null;
  language: string | null;
  /** Creators, for a series. */
  directors: string[];
  cast: string[];
  providers_es: Provider[];
  /** Only series have these. */
  seasons?: number | null;
  episodes?: number | null;
  ended?: boolean;
  last_year?: number | null;
}

export interface Manifest {
  format_version: number;
  package_version: string;
  created_at: string;
  /** Films plus series. */
  film_count: number;
  /** How many of each kind. Missing in packages that only have films. */
  media?: Partial<Record<Media, number>>;
  languages: string[];
  embedding: { model: string; dimensions: number; dtype: string; scale: number };
  neighbors: { k: number; source: string };
  /** Present when the package carries mood profiles (moods.json + moods.u8.bin). */
  moods?: { count: number; scale: number };
  /** Present when the package carries its search index (terms, postings, semantic). */
  search?: { terms: number; postings: number; semantic_terms: number; dimensions: number };
  files: Record<string, { sha256: string; bytes: number }>;
}

export interface MoodVocabulary {
  scale: number;
  moods: { id: string; label: Record<Lang, string>; terms: string[] }[];
  /** Words that make a mentioned title a feeling reference ("feel like X"). */
  feeling_terms: string[];
}

/** Inverted index plus latent semantic vectors, both precomputed offline. */
export interface TextIndex {
  /** Stem to position. The first semantic.count terms also have a vector. */
  terms: Map<string, number>;
  /** Term t covers postings[offsets[t] .. offsets[t + 1]). */
  offsets: Uint32Array;
  postings: Uint32Array;
  impacts: Uint8Array | Float32Array;
  semantic: {
    count: number;
    dimensions: number;
    weights: Float32Array;
    /** int8 unit rows, scaled by manifest.embedding.scale. */
    terms: Int8Array;
    films: Int8Array;
  } | null;
}

export interface DataPackage {
  manifest: Manifest;
  films: Film[];
  /** Row i is film i, int8, still scaled by manifest.embedding.scale. */
  vectors: Int8Array;
  neighborIndices: Uint32Array;
  neighborScores: Float32Array;
  titleIndex: { t: string; i: number }[];
  /** Mood vocabulary and uint8[film_count * moods] scores, or null in older packages. */
  moods: MoodVocabulary | null;
  moodScores: Uint8Array | null;
  /** Null in older packages: the web app then builds a word-only index in memory. */
  textIndex: TextIndex | null;
}
