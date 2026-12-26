import type { DataPackage, TextIndex } from "@/lib/package/types";
import { semanticQuery } from "./lexical";
import { cosines, rescale, rowVector } from "./vectors";

/** How much of the meaning is "close to every word", not just to their sum. */
const EVERY_WORD_SHARE = 0.6;
/** Films taken as examples of what the query is about. */
const EXAMPLES = 20;
/** Known films describe a topic better than obscure ones. */
const EXAMPLE_PRIOR_WEIGHT = 0.8;
/** A genre is implied when most examples have it and it is rare in the catalogue. */
const MIN_GENRE_SHARE = 0.6;
const MIN_GENRE_LIFT = 10;

export interface Example {
  row: number;
  score: number;
}

/**
 * How close every film is to the meaning of the query, 0..1. The sum of several words can
 * land on just one of them ("edad media" on social media), so films also have to be close
 * to each word.
 */
export function meaningScores(index: TextIndex, stems: string[]): Float32Array | null {
  const { semantic } = index;
  if (!semantic) return null;
  const score = (terms: string[]) => {
    const vector = semanticQuery(index, terms);
    return vector && rescale(cosines(semantic.films, semantic.dimensions, vector));
  };

  const sum = score(stems);
  const each = [...new Set(stems)].map((term) => score([term])).filter((s) => s !== null);
  if (!sum || each.length < 2) return sum;
  return rescale(
    sum.map((value, row) => {
      const weakest = Math.min(...each.map((scores) => scores[row]));
      return (1 - EVERY_WORD_SHARE) * value + EVERY_WORD_SHARE * weakest;
    }),
  );
}

/** The films that match best so far, leaning towards known ones. */
export function topMatches(
  relevance: Float32Array,
  prior: (row: number) => number,
  allowed: (row: number) => boolean = () => true,
): Example[] {
  const examples: Example[] = [];
  relevance.forEach((value, row) => {
    if (value <= 0 || !allowed(row)) return;
    examples.push({ row, score: value * (1 - EXAMPLE_PRIOR_WEIGHT + EXAMPLE_PRIOR_WEIGHT * prior(row)) });
  });
  return examples.sort((a, b) => b.score - a.score).slice(0, EXAMPLES);
}

/** Closeness of every film to the centre of the examples, 0..1. */
export function topicSimilarity(
  semantic: NonNullable<TextIndex["semantic"]>,
  examples: Example[],
): Float32Array {
  const { films, dimensions } = semantic;
  const centre = new Float32Array(dimensions);
  for (const { row, score } of examples) {
    const vector = rowVector(films, dimensions, row);
    const norm = Math.hypot(...vector) || 1;
    for (let d = 0; d < dimensions; d++) centre[d] += (vector[d] / norm) * score;
  }
  return rescale(cosines(films, dimensions, centre));
}

const genreCounts = new WeakMap<DataPackage, Map<string, number>>();

function countGenres(pkg: DataPackage): Map<string, number> {
  let counts = genreCounts.get(pkg);
  if (!counts) {
    counts = new Map();
    for (const film of pkg.films) {
      for (const genre of film.genres) counts.set(genre, (counts.get(genre) ?? 0) + 1);
    }
    genreCounts.set(pkg, counts);
  }
  return counts;
}

/** Genres the examples have in common ("far west" is Western), with no list of synonyms. */
export function impliedGenres(
  pkg: DataPackage,
  examples: Example[],
): { genre: string; share: number; rows: Float32Array }[] {
  const total = examples.reduce((sum, { score }) => sum + score, 0);
  const found = new Map<string, number>();
  for (const { row, score } of examples) {
    for (const genre of pkg.films[row].genres) found.set(genre, (found.get(genre) ?? 0) + score / total);
  }
  const counts = countGenres(pkg);
  return [...found]
    .filter(([genre, share]) => {
      const usual = counts.get(genre)! / pkg.films.length;
      return share >= MIN_GENRE_SHARE && share / usual >= MIN_GENRE_LIFT;
    })
    .map(([genre, share]) => ({
      genre,
      share,
      rows: Float32Array.from(pkg.films, (film) => (film.genres.includes(genre) ? 1 : 0)),
    }));
}
