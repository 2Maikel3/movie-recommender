export type Lang = "es" | "en";

export interface Provider {
  id: number;
  name: string;
  type: "flatrate" | "free" | "ads" | "rent" | "buy";
  logo: string | null;
}

export interface Film {
  id: number;
  title: Record<Lang | "original", string>;
  overview: Record<Lang, string>;
  year: number | null;
  genres: string[];
  rating: number;
  votes: number;
  popularity: number;
  quality: number;
  poster: string | null;
  runtime: number | null;
  language: string | null;
  directors: string[];
  cast: string[];
  providers_es: Provider[];
}

export interface Manifest {
  format_version: number;
  package_version: string;
  created_at: string;
  film_count: number;
  languages: string[];
  embedding: { model: string; dimensions: number; dtype: string; scale: number };
  neighbors: { k: number; source: string };
  /** Present when the package carries mood profiles (moods.json + moods.u8.bin). */
  moods?: { count: number; scale: number };
  files: Record<string, { sha256: string; bytes: number }>;
}

export interface MoodVocabulary {
  scale: number;
  moods: { id: string; label: Record<Lang, string>; terms: string[] }[];
  /** Words that make a mentioned title a feeling reference ("feel like X"). */
  feeling_terms: string[];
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
}
