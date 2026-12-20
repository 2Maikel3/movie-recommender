import type { DataPackage, Film, Lang } from "@/lib/package/types";
import { embedQuery, normaliseVector } from "./embed";
import { buildTitleLookup, findTitles } from "./entities";
import { EMPTY_FILTERS, filterPredicate, hasFilters, type Filters } from "./filters";
import {
  detectMoods,
  dominantMoods,
  getMoodIndex,
  moodIntensity,
  moodSimilarity,
  type MoodIndex,
} from "./moods";
import { contentTokens, normalise } from "./text";

export interface SearchHit {
  film: Film;
  score: number;
  /** Films that made this result relevant, for the "because you mentioned…" line. */
  because: number[];
}

export interface SearchResponse {
  hits: SearchHit[];
  /** Films recognised in the query. */
  mentioned: Film[];
  /** What drove the ranking. */
  mode: "titles" | "titles+text" | "text" | "keywords" | "moods" | "browse" | "empty";
  /** Mood ids behind the ranking: asked for, or felt in the mentioned films. */
  moods: string[];
  /** True when the query asked to match how a mentioned film feels. */
  feeling: boolean;
}

const SEMANTIC_WEIGHT = 0.8;
const QUALITY_WEIGHT = 0.2;
const MAX_QUALITY = 10;
/** Share of a mentioned title's weight given to its mood profile. */
const TITLE_MOOD_WEIGHT = 0.25;
const FEELING_MOOD_WEIGHT = 0.65;

interface Index {
  lookup: Map<string, number>;
  documents: Map<string, number>[];
  documentFrequency: Map<string, number>;
}

const indexes = new WeakMap<DataPackage, Index>();

function filmText(film: Film): string {
  return [
    film.title.es,
    film.title.en,
    film.title.original,
    film.overview.es,
    film.overview.en,
    film.genres.join(" "),
    film.directors.join(" "),
    film.cast.join(" "),
  ].join(" ");
}

function getIndex(pkg: DataPackage): Index {
  let index = indexes.get(pkg);
  if (index) return index;

  const documentFrequency = new Map<string, number>();
  const documents = pkg.films.map((film) => {
    const counts = new Map<string, number>();
    for (const token of contentTokens(filmText(film))) {
      counts.set(token, (counts.get(token) ?? 0) + 1);
    }
    for (const token of counts.keys()) {
      documentFrequency.set(token, (documentFrequency.get(token) ?? 0) + 1);
    }
    return counts;
  });

  index = { lookup: buildTitleLookup(pkg.titleIndex), documents, documentFrequency };
  indexes.set(pkg, index);
  return index;
}

/** TF-IDF keyword score of every film for the query tokens, scaled to 0..1. */
export function keywordScores(pkg: DataPackage, query: string): Float32Array {
  const { documents, documentFrequency } = getIndex(pkg);
  const total = documents.length;
  const scores = new Float32Array(total);
  const tokens = contentTokens(query);
  if (tokens.length === 0) return scores;

  documents.forEach((counts, row) => {
    let score = 0;
    for (const token of tokens) {
      const tf = counts.get(token);
      if (!tf) continue;
      const idf = Math.log(1 + total / (documentFrequency.get(token) ?? 1));
      score += (1 + Math.log(tf)) * idf;
    }
    scores[row] = score;
  });

  const max = scores.reduce((a, b) => Math.max(a, b), 0);
  if (max > 0) for (let i = 0; i < total; i++) scores[i] /= max;
  return scores;
}

function dequantised(pkg: DataPackage, row: number): Float32Array {
  const { dimensions, scale } = pkg.manifest.embedding;
  const out = new Float32Array(dimensions);
  const base = row * dimensions;
  for (let d = 0; d < dimensions; d++) out[d] = pkg.vectors[base + d] / scale;
  return out;
}

/** Cosine-like similarity of every film to a unit query vector. */
export function similarityTo(pkg: DataPackage, query: Float32Array): Float32Array {
  const { dimensions } = pkg.manifest.embedding;
  const total = pkg.manifest.film_count;
  const out = new Float32Array(total);

  for (let row = 0; row < total; row++) {
    let dot = 0;
    let norm = 0;
    const base = row * dimensions;
    for (let d = 0; d < dimensions; d++) {
      const value = pkg.vectors[base + d];
      dot += value * query[d];
      norm += value * value;
    }
    // The int8 scale cancels out: dividing by the row norm gives the cosine.
    out[row] = norm === 0 ? 0 : dot / Math.sqrt(norm);
  }
  return out;
}

function mean(vectors: Float32Array[]): Float32Array {
  const out = new Float32Array(vectors[0].length);
  for (const vector of vectors) {
    for (let d = 0; d < out.length; d++) out[d] += vector[d] / vectors.length;
  }
  return normaliseVector(out);
}

export async function search(
  pkg: DataPackage,
  query: string,
  options: {
    lang?: Lang;
    limit?: number;
    embed?: typeof embedQuery;
    filters?: Filters;
  } = {},
): Promise<SearchResponse> {
  const limit = options.limit ?? 20;
  const embed = options.embed ?? embedQuery;
  const filters = options.filters ?? EMPTY_FILTERS;
  const text = query.trim();
  const filtered = hasFilters(filters);
  const empty: SearchResponse = { hits: [], mentioned: [], mode: "empty", moods: [], feeling: false };
  if (!text && !filtered) return empty;

  const index = getIndex(pkg);
  const moodIndex = getMoodIndex(pkg);
  const keep = filterPredicate(pkg, filters);
  const total = pkg.manifest.film_count;
  const filterMoods = moodIndex
    ? filters.moods.map((id) => moodIndex.ids.indexOf(id)).filter((m) => m >= 0)
    : [];

  if (!text) return browse(pkg, keep, moodIndex, filterMoods, limit);

  const { matches, rest } = findTitles(text, index.lookup);
  const seeds = [...new Set(matches.map((m) => m.film))];
  const seedSet = new Set(seeds);

  // Mood words and "feel like…" phrasing, read from the precomputed vocabulary.
  const restTokens = (seeds.length > 0 ? rest : normalise(text)).split(" ").filter(Boolean);
  const detected = moodIndex
    ? detectMoods(moodIndex, restTokens)
    : { moods: [], feeling: false, feelingTokens: new Set<number>() };
  const feeling = detected.feeling && seeds.length > 0 && moodIndex !== null;
  // Keep the user's own wording for the embedding when nothing was taken out of it.
  const freeText =
    seeds.length === 0 && detected.feelingTokens.size === 0
      ? text
      : restTokens.filter((_, i) => !detected.feelingTokens.has(i)).join(" ");

  const semantic = new Float32Array(total);
  let mode: SearchResponse["mode"] = "keywords";
  let semanticParts = 0;
  const add = (scores: Float32Array, weight: number) => {
    for (let i = 0; i < total; i++) semantic[i] += scores[i] * weight;
    semanticParts += weight;
  };

  if (seeds.length > 0) {
    const plot = similarityTo(pkg, mean(seeds.map((s) => dequantised(pkg, s))));
    if (moodIndex) {
      // "Feel like X" compares how films feel; a bare title still leans on the plot.
      const moodWeight = feeling ? FEELING_MOOD_WEIGHT : TITLE_MOOD_WEIGHT;
      add(plot, 1 - moodWeight);
      add(moodSimilarity(moodIndex, seeds), moodWeight);
    } else {
      add(plot, 1);
    }
    mode = "titles";
  }

  const freeWeight = seeds.length > 0 ? 0.5 : 1;
  if (contentTokens(freeText).length > 0) {
    const vector = await embed(freeText, pkg.manifest);
    if (vector) {
      add(similarityTo(pkg, vector), freeWeight);
      mode = seeds.length > 0 ? "titles+text" : "text";
    } else {
      // No embedding available: keywords carry the free-text part.
      add(keywordScores(pkg, freeText), freeWeight);
    }
  }

  const queryMoods = [...new Set([...detected.moods, ...filterMoods])];
  if (moodIndex && queryMoods.length > 0) {
    add(moodIntensity(moodIndex, queryMoods), freeWeight);
    if (seeds.length === 0 && mode === "keywords") mode = "moods";
  }

  const hits: SearchHit[] = [];
  for (let i = 0; i < total; i++) {
    if (seedSet.has(i) || !keep(i)) continue;
    const relevance = semanticParts > 0 ? semantic[i] / semanticParts : 0;
    if (relevance <= 0) continue;
    const film = pkg.films[i];
    const quality = Math.min(film.quality, MAX_QUALITY) / MAX_QUALITY;
    hits.push({
      film,
      // Quality only nudges: it scales relevance, it never lifts an irrelevant film.
      score: relevance * (SEMANTIC_WEIGHT + QUALITY_WEIGHT * quality),
      because: seeds.map((s) => pkg.films[s].id),
    });
  }

  hits.sort((a, b) => b.score - a.score);

  const shownMoods =
    moodIndex === null
      ? []
      : feeling
        ? dominantMoods(moodIndex, seeds)
        : detected.moods;

  return {
    hits: hits.slice(0, limit),
    mentioned: seeds.map((s) => pkg.films[s]),
    mode,
    moods: shownMoods.map((m) => moodIndex!.ids[m]),
    feeling,
  };
}

/** No query, only filters: the best films that pass them (strongest mood first if asked). */
function browse(
  pkg: DataPackage,
  keep: (row: number) => boolean,
  moodIndex: MoodIndex | null,
  moods: number[],
  limit: number,
): SearchResponse {
  const intensity = moodIndex && moods.length > 0 ? moodIntensity(moodIndex, moods) : null;
  const hits: SearchHit[] = [];
  pkg.films.forEach((film, row) => {
    if (!keep(row)) return;
    const quality = Math.min(film.quality, MAX_QUALITY) / MAX_QUALITY;
    hits.push({ film, score: intensity ? intensity[row] * (0.5 + 0.5 * quality) : quality, because: [] });
  });
  hits.sort((a, b) => b.score - a.score);
  return { hits: hits.slice(0, limit), mentioned: [], mode: "browse", moods: [], feeling: false };
}

/** Precomputed neighbours of one film. No computation at request time. */
export function similarTo(
  pkg: DataPackage,
  filmId: number,
  limit = 12,
): { film: Film; score: number }[] {
  const row = pkg.films.findIndex((f) => f.id === filmId);
  if (row < 0) return [];

  const k = pkg.manifest.neighbors.k;
  const result: { film: Film; score: number }[] = [];
  for (let n = 0; n < Math.min(k, limit); n++) {
    result.push({
      film: pkg.films[pkg.neighborIndices[row * k + n]],
      score: pkg.neighborScores[row * k + n],
    });
  }
  return result;
}

export function findFilm(pkg: DataPackage, filmId: number): Film | undefined {
  return pkg.films.find((film) => film.id === filmId);
}
