import type { DataPackage, Film, Lang } from "@/lib/package/types";
import { embedQuery, normaliseVector } from "./embed";
import { buildTitleLookup, findTitles } from "./entities";
import { contentTokens } from "./text";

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
  mode: "titles" | "titles+text" | "text" | "keywords" | "empty";
}

const SEMANTIC_WEIGHT = 0.8;
const QUALITY_WEIGHT = 0.2;
const MAX_QUALITY = 10;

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
  options: { lang?: Lang; limit?: number; embed?: typeof embedQuery } = {},
): Promise<SearchResponse> {
  const limit = options.limit ?? 20;
  const embed = options.embed ?? embedQuery;
  const text = query.trim();
  if (!text) return { hits: [], mentioned: [], mode: "empty" };

  const index = getIndex(pkg);
  const { matches, rest } = findTitles(text, index.lookup);
  const seeds = [...new Set(matches.map((m) => m.film))];
  const seedSet = new Set(seeds);
  const total = pkg.manifest.film_count;

  const semantic = new Float32Array(total);
  let mode: SearchResponse["mode"] = "keywords";
  let semanticParts = 0;

  if (seeds.length > 0) {
    const similarity = similarityTo(pkg, mean(seeds.map((s) => dequantised(pkg, s))));
    for (let i = 0; i < total; i++) semantic[i] += similarity[i];
    semanticParts++;
    mode = "titles";
  }

  const freeText = seeds.length > 0 ? rest : text;
  if (contentTokens(freeText).length > 0) {
    const vector = await embed(freeText, pkg.manifest);
    if (vector) {
      const similarity = similarityTo(pkg, vector);
      const weight = seeds.length > 0 ? 0.5 : 1;
      for (let i = 0; i < total; i++) semantic[i] += similarity[i] * weight;
      semanticParts += weight;
      mode = seeds.length > 0 ? "titles+text" : "text";
    } else {
      // No embedding available: keywords carry the free-text part.
      const keywords = keywordScores(pkg, freeText);
      const weight = seeds.length > 0 ? 0.5 : 1;
      for (let i = 0; i < total; i++) semantic[i] += keywords[i] * weight;
      semanticParts += weight;
    }
  }

  const hits: SearchHit[] = [];
  for (let i = 0; i < total; i++) {
    if (seedSet.has(i)) continue;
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

  return {
    hits: hits.slice(0, limit),
    mentioned: seeds.map((s) => pkg.films[s]),
    mode,
  };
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
