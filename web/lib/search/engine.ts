import type { DataPackage, Film, Media, TextIndex } from "@/lib/package/types";
import { audience, filmPrior, isMedia } from "./audience";
import { embedQuery } from "./embed";
import { EMPTY_FILTERS, filterPredicate, hasFilters, type Filters } from "./filters";
import { documentFrequency, getTextIndex, lexicalScores, rowsWith, semanticQuery } from "./lexical";
import {
  detectMoods,
  dominantMoods,
  getMoodIndex,
  hasMood,
  moodIntensity,
  moodSimilarity,
  type MoodIndex,
} from "./moods";
import { foreignGenres, impliedGenres, meaningScores, topicSimilarity, topMatches } from "./topic";
import { contentTokens, stem } from "./text";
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
  understood: (Pick<Constraint, "kind" | "value" | "not"> | { kind: "media"; value: Media; not?: boolean })[];
  /** The query that was really searched, when a typo was fixed. */
  corrected: string | null;
}

// Relative weight of each signal once rescaled to 0..1 (tuned with tests/relevance).
const WORDS_WEIGHT = 0.6;
const MEANING_WEIGHT = 1;
const TITLE_WORDS_WEIGHT = 0.25;
/** Likeness to the films that best match a short query, relative to everything else. */
const TOPIC_WEIGHT = 1;
/** Being of the genre those films share. */
const IMPLIED_GENRE_WEIGHT = 0.6;
/** What a film keeps when it only resembles a one-word topic and never says it. */
const UNSAID_TOPIC = 0.65;
/** Fewer films than this using the word and it is no evidence of what the topic is. */
const MIN_FILMS_SAYING = 15;
/** What a film keeps when it belongs to a world foreign to the genre the query implies. */
const FOREIGN_WORLD = 0.75;
/** Longer queries describe one plot, not a topic with many films. */
const MAX_TOPIC_STEMS = 3;
const MOOD_WEIGHT = 0.5;
/** Share of a mentioned title's weight given to its mood profile. */
const TITLE_MOOD_WEIGHT = 0.15;
const FEELING_MOOD_WEIGHT = 0.6;
/** What a film keeps for each thing the query asked for and it does not have. */
const MISSED_CONSTRAINT = 0.3;
/** People and platforms are all or nothing: a film without them is hardly an answer. */
const MISSED_FACT = 0.05;
/** How much of the score depends on being a well-known, well-rated film. */
const PRIOR_WEIGHT = 0.85;
/** Next to a reference film, likeness matters more than fame. */
const REFERENCE_PRIOR_WEIGHT = 0.6;
const BEST_PRIOR_WEIGHT = 0.9;
/** Results far below the best one are noise. */
const MIN_RELATIVE_SCORE = 0.25;

/** A film this little known does not own a common word that happens to be its title. */
const MIN_TITLE_VOTES = 500;
/** Films that must use a word for it to be a topic. */
const MIN_TOPIC_FILMS = 40;
const MAX_TOPIC_TITLE_WORDS = 2;
/** Where that film still shows up in the results. */
const TOPIC_TITLE_POSITION = 3;

/** Mood words that are also a subject, so they still count as text. */
const SUBJECT_MOODS = new Set(
  "venganza revenge amor misterio mystery soledad loneliness locura noir neon gore nostalgia superacion".split(" "),
);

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
  if (!text && !hasFilters(filters) && !filters.media) return empty;

  const moodIndex = getMoodIndex(pkg);
  const tab = isMedia(filters.media) ? filters.media : null;
  let keep = filterPredicate(pkg, filters);
  const total = pkg.films.length;
  const filterMoods = moodIndex
    ? filters.moods.map((id) => moodIndex.ids.indexOf(id)).filter((m) => m >= 0)
    : [];

  if (!text) return browse(pkg, keep, moodIndex, filterMoods, limit);

  const read = understand(pkg, text, tab);
  // "series de terror" typed under "All" asks for series; a chosen tab always wins.
  const media = tab ?? read.media;
  if (media && !tab) keep = filterPredicate(pkg, { ...filters, media });
  const titleRow = read.exact[0] ?? -1;
  if (titleRow >= 0 && isTopic(pkg, read.corrected ?? text, titleRow)) {
    // "superheroes" is the title of a little-known romance: search the topic instead.
    read.exact = [];
    read.content = contentTokens(read.corrected ?? text);
    read.rest = read.content;
  }
  if (read.exact.length > 0 && media) {
    const within = read.exact.filter((row) => pkg.films[row].media === media);
    if (within.length === 0) {
      // A film title typed under "Series": look for series like that film.
      if (audience(pkg.films[titleRow]) >= MIN_TITLE_VOTES) read.seeds = [titleRow];
      else read.rest = read.content = contentTokens(read.corrected ?? text);
    }
    read.exact = within;
  }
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

  let foreign = new Set<string>();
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

    const meaning = seeds.length > 0 ? plainMeaning(index, stems) : meaningScores(index, stems);
    if (meaning) add(meaning, MEANING_WEIGHT * share);
    // An embeddings API is optional: it adds to the local index, never replaces it.
    const vector = await embed(words.length < 3 ? text : read.rest.join(" "), pkg.manifest);
    if (vector) {
      add(
        rescale(cosines(pkg.vectors, pkg.manifest.embedding.dimensions, vector)),
        MEANING_WEIGHT * share,
      );
    }

    if (index.semantic && seeds.length === 0 && stems.length <= MAX_TOPIC_STEMS) {
      // The films that match best show what the topic is, whatever words name it.
      const top = topMatches(
        relevance,
        (i) => filmPrior(pkg.films[i]),
        (i) => !media || pkg.films[i].media === media,
      );
      const genres = impliedGenres(pkg, top);
      const base = weights;
      for (const { rows, share } of genres) add(rows, IMPLIED_GENRE_WEIGHT * share * base);
      if (genres.length > 0) foreign = foreignGenres(pkg, top);
      add(topicSimilarity(index.semantic, top), TOPIC_WEIGHT * base);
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
  // "ajedrez": Rocky resembles the chess films, but it is not about chess.
  const saying =
    seeds.length === 0 && constraints.length === 0 && stems.length === 1
      ? filmsSaying(index, stems[0])
      : null;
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
    if (saying && saying.size >= MIN_FILMS_SAYING && !saying.has(i)) score *= UNSAID_TOPIC;
    if (foreign.size > 0 && film.genres.some((g) => foreign.has(g))) score *= FOREIGN_WORLD;
    // Popularity only nudges: it scales relevance, it never lifts an irrelevant film.
    score *= 1 - priorWeight + priorWeight * filmPrior(film);
    hits.push({ film, score, because });
  }
  hits.sort((a, b) => b.score - a.score);
  if (titleRow >= 0) {
    const at = hits.findIndex((hit) => hit.film === pkg.films[titleRow]);
    if (at > TOPIC_TITLE_POSITION) {
      const [hit] = hits.splice(at, 1);
      hits.splice(TOPIC_TITLE_POSITION, 0, { ...hit, score: hits[TOPIC_TITLE_POSITION - 1].score });
    }
  }
  const floor = (hits[0]?.score ?? 0) * MIN_RELATIVE_SCORE;

  const shownMoods =
    moodIndex === null ? [] : feeling ? dominantMoods(moodIndex, seeds) : detected.moods;

  return {
    hits: hits.slice(0, limit).filter((hit) => hit.score > floor),
    mentioned: seeds.map((s) => pkg.films[s]),
    mode,
    moods: shownMoods.map((m) => moodIndex!.ids[m]),
    feeling,
    understood: [
      ...constraints.map(({ kind, value, not }) => ({ kind, value, ...(not ? { not } : {}) })),
      ...(media && !tab ? [{ kind: "media" as const, value: media }] : []),
    ],
    corrected: read.corrected,
  };
}

/** True when a title is a common word or two and its film is little known. */
function isTopic(pkg: DataPackage, title: string, row: number): boolean {
  if (audience(pkg.films[row]) >= MIN_TITLE_VOTES) return false;
  const words = contentTokens(title);
  const index = getTextIndex(pkg);
  return (
    words.length > 0 &&
    words.length <= MAX_TOPIC_TITLE_WORDS &&
    words.every((word) => documentFrequency(index, stem(word)) >= MIN_TOPIC_FILMS)
  );
}

function plainMeaning(index: TextIndex, stems: string[]): Float32Array | null {
  const vector = semanticQuery(index, stems);
  if (!vector || !index.semantic) return null;
  return rescale(cosines(index.semantic.films, index.semantic.dimensions, vector));
}

/** Films that use the word or one of its family ("boxeo", "boxeador"). */
function filmsSaying(index: TextIndex, term: string): Set<number> {
  const root = term.slice(0, Math.max(4, term.length - 1));
  return rowsWith(index, [term, ...[...index.terms.keys()].filter((t) => t.startsWith(root))]);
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
  media: Media = "movie",
): { film: Film; score: number }[] {
  const row = pkg.films.findIndex((f) => f.id === filmId && f.media === media);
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

export function findFilm(pkg: DataPackage, filmId: number, media: Media = "movie"): Film | undefined {
  return pkg.films.find((film) => film.id === filmId && film.media === media);
}
