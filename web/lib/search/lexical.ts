import type { DataPackage, Film, TextIndex } from "@/lib/package/types";
import { contentTokens, stem } from "./text";

const fallbacks = new WeakMap<DataPackage, TextIndex>();

/** The precomputed index, or a word-only one built from films.json for older packages. */
export function getTextIndex(pkg: DataPackage): TextIndex {
  if (pkg.textIndex) return pkg.textIndex;
  let index = fallbacks.get(pkg);
  if (!index) {
    index = buildFallback(pkg.films);
    fallbacks.set(pkg, index);
  }
  return index;
}

function buildFallback(films: Film[]): TextIndex {
  const lists = new Map<string, Map<number, number>>();
  films.forEach((film, row) => {
    const add = (text: string, weight: number) => {
      for (const token of contentTokens(text)) {
        const term = stem(token);
        const list = lists.get(term) ?? new Map<number, number>();
        list.set(row, (list.get(row) ?? 0) + weight);
        lists.set(term, list);
      }
    };
    add([...new Set(Object.values(film.title))].join(" "), 3);
    add([...film.directors, ...film.cast].join(" "), 2);
    add(film.genres.join(" "), 1.5);
    add([...new Set(Object.values(film.overview))].join(" "), 1);
  });

  const size = [...lists.values()].reduce((sum, list) => sum + list.size, 0);
  const offsets = new Uint32Array(lists.size + 1);
  const postings = new Uint32Array(size);
  const impacts = new Float32Array(size);
  let at = 0;
  let term = 0;
  for (const list of lists.values()) {
    const idf = Math.log(1 + films.length / list.size);
    for (const [row, weight] of list) {
      postings[at] = row;
      impacts[at++] = (idf * weight) / (weight + 1.2);
    }
    offsets[++term] = at;
  }
  const terms = new Map([...lists.keys()].map((name, position) => [name, position]));
  return { terms, offsets, postings, impacts, semantic: null };
}

/** In how many films a stem appears. */
export function documentFrequency(index: TextIndex, term: string): number {
  const position = index.terms.get(term);
  return position === undefined ? 0 : index.offsets[position + 1] - index.offsets[position];
}

/** BM25F score of every film for the given stems, scaled to 0..1. */
export function lexicalScores(index: TextIndex, stems: string[], total: number): Float32Array {
  const scores = new Float32Array(total);
  for (const term of new Set(stems)) {
    const position = index.terms.get(term);
    if (position === undefined) continue;
    for (let p = index.offsets[position]; p < index.offsets[position + 1]; p++) {
      scores[index.postings[p]] += index.impacts[p];
    }
  }
  const max = scores.reduce((a, b) => Math.max(a, b), 0);
  if (max > 0) for (let i = 0; i < total; i++) scores[i] /= max;
  return scores;
}

/**
 * Meaning of the stems as a vector in the space of index.semantic.films: the sum of the
 * precomputed vectors of its words. Null when no word is known.
 */
export function semanticQuery(index: TextIndex, stems: string[]): Float32Array | null {
  const { semantic } = index;
  if (!semantic) return null;
  const out = new Float32Array(semantic.dimensions);
  let known = false;
  for (const term of stems) {
    const position = index.terms.get(term);
    if (position === undefined || position >= semantic.count) continue;
    known = true;
    const base = position * semantic.dimensions;
    for (let d = 0; d < out.length; d++) {
      out[d] += semantic.terms[base + d] * semantic.weights[position];
    }
  }
  return known ? out : null;
}

/** Films that contain any of the stems. */
export function rowsWith(index: TextIndex, stems: string[]): Set<number> {
  const rows = new Set<number>();
  for (const term of stems) {
    const position = index.terms.get(term);
    if (position === undefined) continue;
    for (let p = index.offsets[position]; p < index.offsets[position + 1]; p++) {
      rows.add(index.postings[p]);
    }
  }
  return rows;
}
