import type { DataPackage, Film } from "@/lib/package/types";
import { embedQuery } from "./embed";
import { EMPTY_FILTERS, filterPredicate, hasFilters, type Filters } from "./filters";
import { getTextIndex, lexicalScores, rowsWith, semanticQuery } from "./lexical";
import {
  detectMoods,
  dominantMoods,
  getMoodIndex,
  hasMood,
  moodIntensity,
  moodSimilarity,
  type MoodIndex,
} from "./moods";
import { stem } from "./text";
import { getCatalogue, understand, type Constraint } from "./understand";
import { cosines, rescale, rowVector } from "./vectors";

export interface SearchHit {
  film: Film;
  score: number;
  /** Films that made this result relevant, for the "because you mentioned…" line. */
  because: number[];
}

export interface SearchResponse {
  hits: SearchHit[];
  /** Films used as a reference. */
  mentioned: Film[];
  /**
   * What drove the ranking: "lookup" is a film title, "constraints" is only things like
   * genre, decade or people, "keywords" means the package has no semantic index.
   */
  mode:
    | "lookup"
    | "titles"
    | "titles+text"
    | "text"
    | "keywords"
    | "moods"
    | "constraints"
    | "browse"
    | "empty";
  /** Mood ids behind the ranking: asked for, or felt in the mentioned films. */
  moods: string[];
  /** True when the query asked to match how a mentioned film feels. */
  feeling: boolean;
  /** What was read from the words of the query: genre, decade, language, people… */
  understood: Pick<Constraint, "kind" | "value" | "not">[];
  /** The query that was really searched, when a typo was fixed. */
  corrected: string | null;
}

// Relative weight of each signal once rescaled to 0..1 (tuned with tests/relevance).
const WORDS_WEIGHT = 0.6;
const MEANING_WEIGHT = 1;
const TITLE_WORDS_WEIGHT = 0.5;
const MOOD_WEIGHT = 0.5;
/** Share of a mentioned title's weight given to its mood profile. */
const TITLE_MOOD_WEIGHT = 0.15;
const FEELING_MOOD_WEIGHT = 0.6;
/** What a film keeps for each thing the query asked for and it does not have. */
const MISSED_CONSTRAINT = 0.3;
/** People and platforms are all or nothing: a film without them is hardly an answer. */
const MISSED_FACT = 0.05;
/** How much of the score depends on being a well-known, well-rated film. */
const PRIOR_WEIGHT = 0.8;
/** Next to a reference film, likeness matters more than fame. */
const REFERENCE_PRIOR_WEIGHT = 0.6;
const BEST_PRIOR_WEIGHT = 0.9;
/** Results far below the best one are noise. */
const MIN_RELATIVE_SCORE = 0.25;

/** Mood words that are also a subject, so they still count as text. */
const SUBJECT_MOODS = new Set(
  "venganza revenge amor misterio mystery soledad loneliness locura noir neon gore nostalgia superacion".split(" "),
);

/** 0..1: known by many people and well rated. */
export function filmPrior(film: Film): number {
  // Squared: in a large catalogue obscure films would otherwise crowd out known ones.
  const known = Math.min(Math.log10(film.votes + 1) / 4.3, 1) ** 2;
  const rated = Math.min(Math.max((film.quality - 5) / 3.5, 0), 1);
  return 0.6 * known + 0.4 * rated;
}

/** How close every film is to the reference films, 0..1. */
function seedSimilarity(pkg: DataPackage, seeds: number[]): Float32Array {
  const skip = new Set(seeds);
  const spaces: [Int8Array, number][] = [[pkg.vectors, pkg.manifest.embedding.dimensions]];
  const semantic = pkg.textIndex?.semantic;
  if (semantic) spaces.push([semantic.films, semantic.dimensions]);

  const total = pkg.films.length;
  const each = seeds.map((seed) => {
    const sum = new Float32Array(total);
    for (const [rows, dimensions] of spaces) {
      const scores = rescale(cosines(rows, dimensions, rowVector(rows, dimensions, seed)), skip);
      for (let i = 0; i < total; i++) sum[i] += scores[i] / spaces.length;
    }
    return sum;
  });

  // A film close to every reference beats one very close to a single one.
  const out = new Float32Array(total);
  for (let i = 0; i < total; i++) {
    const values = each.map((scores) => scores[i]);
    const mean = values.reduce((a, b) => a + b, 0) / values.length;
    out[i] = 0.8 * mean + 0.2 * Math.min(...values);
  }
  return out;
}

export async function search(
  pkg: DataPackage,
  query: string,
  options: { limit?: number; embed?: typeof embedQuery; filters?: Filters } = {},
): Promise<SearchResponse> {
  const limit = options.limit ?? 20;
  const embed = options.embed ?? embedQuery;
  const filters = options.filters ?? EMPTY_FILTERS;
  const text = query.trim();
  const empty: SearchResponse = {
    hits: [],
    mentioned: [],
    mode: "empty",
    moods: [],
    feeling: false,
    understood: [],
    corrected: null,
  };
  if (!text && !hasFilters(filters)) return empty;

  const moodIndex = getMoodIndex(pkg);
  const keep = filterPredicate(pkg, filters);
  const total = pkg.films.length;
  const filterMoods = moodIndex
    ? filters.moods.map((id) => moodIndex.ids.indexOf(id)).filter((m) => m >= 0)
    : [];

  if (!text) return browse(pkg, keep, moodIndex, filterMoods, limit);

  const read = understand(pkg, text);
  if (read.exact.length > 0) {
    return { ...lookup(pkg, read.exact, keep, limit), corrected: read.corrected };
  }

  const { seeds, constraints } = read;
  const seedSet = new Set(seeds);
  const index = getTextIndex(pkg);

  // Mood words and "feel like…" phrasing, read from the precomputed vocabulary.
  const detected = moodIndex
    ? detectMoods(moodIndex, read.rest)
    : { moods: [], feeling: false, feelingTokens: new Set<number>(), moodTokens: new Set<number>() };
  const feeling = detected.feeling && seeds.length > 0;
  const moodWords = new Set(
    [...detected.moodTokens].map((i) => read.rest[i]).filter((word) => !SUBJECT_MOODS.has(word)),
  );
  const feelingWords = new Set([...detected.feelingTokens].map((i) => read.rest[i]));
  const words = read.content.filter((word) => !moodWords.has(word) && !feelingWords.has(word));
  const stems = words.map(stem);

  const relevance = new Float32Array(total);
  let weights = 0;
  const add = (scores: Float32Array, weight: number) => {
    for (let i = 0; i < total; i++) relevance[i] += scores[i] * weight;
    weights += weight;
  };

  let mode: SearchResponse["mode"] = "constraints";
  if (seeds.length > 0) {
    const similarity = seedSimilarity(pkg, seeds);
    if (moodIndex) {
      const share = feeling ? FEELING_MOOD_WEIGHT : TITLE_MOOD_WEIGHT;
      add(similarity, 1.5 * (1 - share));
      add(rescale(moodSimilarity(moodIndex, seeds), seedSet), 1.5 * share);
    } else {
      add(similarity, 1.5);
    }
    mode = "titles";
  }

  if (stems.length > 0) {
    // Next to a reference film, the extra words only adjust the result.
    const share = seeds.length > 0 ? 0.5 : 1;
    add(lexicalScores(index, stems, total), WORDS_WEIGHT * share);
    if (seeds.length === 0) add(titleScores(pkg, stems), TITLE_WORDS_WEIGHT);

    const meaning = semanticQuery(index, stems);
    if (meaning && index.semantic) {
      const { films, dimensions } = index.semantic;
      add(rescale(cosines(films, dimensions, meaning)), MEANING_WEIGHT * share);
    }
    // An embeddings API is optional: it adds to the local index, never replaces it.
    const vector = await embed(words.length < 3 ? text : read.rest.join(" "), pkg.manifest);
    if (vector) {
      add(
        rescale(cosines(pkg.vectors, pkg.manifest.embedding.dimensions, vector)),
        MEANING_WEIGHT * share,
      );
    }
    mode = seeds.length > 0 ? "titles+text" : meaning || vector ? "text" : "keywords";
  }

  const queryMoods = [...new Set([...detected.moods, ...filterMoods])];
  if (moodIndex && queryMoods.length > 0) {
    add(rescale(moodIntensity(moodIndex, queryMoods)), MOOD_WEIGHT);
    if (mode === "constraints") mode = "moods";
  }
  // Words were typed but none of them means anything here.
  if (weights === 0 && constraints.length === 0 && !read.best) {
    return { ...empty, corrected: read.corrected };
  }

  const avoidRows = rowsWith(index, read.avoid.map(stem));
  const avoidMoods = moodIndex ? detectMoods(moodIndex, read.avoid).moods : [];

  const priorWeight =
    seeds.length > 0 ? REFERENCE_PRIOR_WEIGHT : read.best || weights === 0 ? BEST_PRIOR_WEIGHT : PRIOR_WEIGHT;
  const hits: SearchHit[] = [];
  const because = seeds.map((s) => pkg.films[s].id);
  for (let i = 0; i < total; i++) {
    if (seedSet.has(i) || !keep(i)) continue;
    const film = pkg.films[i];
    let score = weights > 0 ? relevance[i] / weights : 1;
    if (score <= 0) continue;
    for (const { kind, test } of constraints) {
      if (!test(film)) score *= kind === "person" || kind === "provider" ? MISSED_FACT : MISSED_CONSTRAINT;
    }
    if (avoidRows.has(i) || avoidMoods.some((m) => hasMood(moodIndex!, i, m))) score *= MISSED_CONSTRAINT;
    // Popularity only nudges: it scales relevance, it never lifts an irrelevant film.
    score *= 1 - priorWeight + priorWeight * filmPrior(film);
    hits.push({ film, score, because });
  }
  hits.sort((a, b) => b.score - a.score);
  const floor = (hits[0]?.score ?? 0) * MIN_RELATIVE_SCORE;

  const shownMoods =
    moodIndex === null ? [] : feeling ? dominantMoods(moodIndex, seeds) : detected.moods;

  return {
    hits: hits.slice(0, limit).filter((hit) => hit.score > floor),
    mentioned: seeds.map((s) => pkg.films[s]),
    mode,
    moods: shownMoods.map((m) => moodIndex!.ids[m]),
    feeling,
    understood: constraints.map(({ kind, value, not }) => ({ kind, value, ...(not ? { not } : {}) })),
    corrected: read.corrected,
  };
}

/** 1 for films whose title has every word of the query ("harry potter"), else 0. */
function titleScores(pkg: DataPackage, stems: string[]): Float32Array {
  const { titleStems } = getCatalogue(pkg);
  return Float32Array.from(titleStems, (title) => (stems.every((s) => title.has(s)) ? 1 : 0));
}

/** The film (or films) with that title, then its saga, then the films most like it. */
function lookup(
  pkg: DataPackage,
  exact: number[],
  keep: (row: number) => boolean,
  limit: number,
): SearchResponse {
  const { titleStems } = getCatalogue(pkg);
  const [main] = exact;
  const own = new Set(exact);
  const similarity = seedSimilarity(pkg, [main]);
  // The words shared by all the titles of the film would be too strict: use the shortest title.
  const name = pkg.titleIndex
    .filter((entry) => entry.i === main)
    .map((entry) => entry.t.split(" ").map(stem).filter((s) => titleStems[main].has(s)))
    .filter((stems) => stems.length > 0)
    .sort((a, b) => a.length - b.length)[0];

  const hits: SearchHit[] = [];
  pkg.films.forEach((film, row) => {
    if (!keep(row)) return;
    const saga = name !== undefined && name.every((s) => titleStems[row].has(s));
    const base = own.has(row) ? 2 : (saga ? 0.6 : 0) + similarity[row];
    const score = base * (1 - PRIOR_WEIGHT + PRIOR_WEIGHT * filmPrior(film));
    hits.push({ film, score: row === main ? 3 : score, because: [] });
  });
  hits.sort((a, b) => b.score - a.score);
  return {
    hits: hits.slice(0, limit),
    mentioned: [],
    mode: "lookup",
    moods: [],
    feeling: false,
    understood: [],
    corrected: null,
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
    const prior = filmPrior(film);
    hits.push({ film, score: intensity ? intensity[row] * (0.5 + 0.5 * prior) : prior, because: [] });
  });
  hits.sort((a, b) => b.score - a.score);
  return { hits: hits.slice(0, limit), mentioned: [], mode: "browse", moods: [], feeling: false, understood: [], corrected: null };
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
