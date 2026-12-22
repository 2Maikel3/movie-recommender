import type { DataPackage } from "@/lib/package/types";

/**
 * Mood profiles precomputed offline (moods.json + moods.u8.bin). Everything here is
 * plain arithmetic over those bytes: no model runs at request time.
 */
export interface MoodIndex {
  count: number;
  ids: string[];
  /** Raw intensities scaled to 0..1, row-major [film][mood]. */
  values: Float32Array;
  /** Per film, the profile minus the catalogue mean, L2-normalised. */
  centred: Float32Array;
  /** Mean intensity of each mood across the catalogue. */
  mean: Float32Array;
  /** Intensity a film needs to count as "this mood" in a filter (top quarter). */
  threshold: Float32Array;
  terms: { mood: number; term: string }[];
  feelingTerms: string[];
}

const FILTER_QUANTILE = 0.75;
const indexes = new WeakMap<DataPackage, MoodIndex | null>();

export function getMoodIndex(pkg: DataPackage): MoodIndex | null {
  if (indexes.has(pkg)) return indexes.get(pkg) ?? null;
  const index = buildIndex(pkg);
  indexes.set(pkg, index);
  return index;
}

function buildIndex(pkg: DataPackage): MoodIndex | null {
  const { moods, moodScores } = pkg;
  if (!moods || !moodScores) return null;

  const count = moods.moods.length;
  const total = pkg.films.length;
  const values = new Float32Array(total * count);
  const mean = new Float32Array(count);

  for (let i = 0; i < values.length; i++) {
    values[i] = moodScores[i] / moods.scale;
    mean[i % count] += values[i] / total;
  }

  const centred = new Float32Array(total * count);
  for (let row = 0; row < total; row++) {
    let norm = 0;
    for (let m = 0; m < count; m++) {
      const value = values[row * count + m] - mean[m];
      centred[row * count + m] = value;
      norm += value * value;
    }
    norm = Math.sqrt(norm) || 1;
    for (let m = 0; m < count; m++) centred[row * count + m] /= norm;
  }

  const threshold = new Float32Array(count);
  for (let m = 0; m < count; m++) {
    const column = Array.from({ length: total }, (_, row) => values[row * count + m]);
    column.sort((a, b) => a - b);
    threshold[m] = column[Math.floor(FILTER_QUANTILE * (total - 1))] ?? 0;
  }

  return {
    count,
    ids: moods.moods.map((m) => m.id),
    values,
    centred,
    mean,
    threshold,
    terms: moods.moods.flatMap((m, mood) => m.terms.map((term) => ({ mood, term }))),
    feelingTerms: moods.feeling_terms,
  };
}

function termMatches(term: string, tokens: string[], padded: string): number[] {
  if (term.includes(" ")) {
    const phrase = term.replace(/\*$/, "");
    if (!padded.includes(` ${phrase} `)) return [];
    // Mark every token of the phrase as used.
    const words = phrase.split(" ");
    const hits: number[] = [];
    for (let start = 0; start + words.length <= tokens.length; start++) {
      if (words.every((word, offset) => tokens[start + offset] === word)) {
        for (let k = 0; k < words.length; k++) hits.push(start + k);
      }
    }
    return hits;
  }
  const prefix = term.endsWith("*");
  const stem = prefix ? term.slice(0, -1) : term;
  return tokens.flatMap((token, position) =>
    (prefix ? token.startsWith(stem) : token === stem) ? [position] : [],
  );
}

/**
 * Mood words in a normalised query ("algo angustioso con giro final") and whether it
 * talks about feelings ("que me haga sentir como…").
 */
export function detectMoods(
  index: MoodIndex,
  tokens: string[],
): { moods: number[]; feeling: boolean; feelingTokens: Set<number>; moodTokens: Set<number> } {
  const padded = ` ${tokens.join(" ")} `;
  const moods = new Set<number>();
  const moodTokens = new Set<number>();
  for (const { mood, term } of index.terms) {
    const positions = termMatches(term, tokens, padded);
    if (positions.length > 0) moods.add(mood);
    for (const position of positions) moodTokens.add(position);
  }

  const feelingTokens = new Set<number>();
  for (const term of index.feelingTerms) {
    for (const position of termMatches(term, tokens, padded)) feelingTokens.add(position);
  }

  return { moods: [...moods], feeling: feelingTokens.size > 0, feelingTokens, moodTokens };
}

/** Cosine between each film's centred mood profile and a target profile. */
export function moodSimilarity(index: MoodIndex, rows: number[]): Float32Array {
  const { count, centred } = index;
  const target = new Float32Array(count);
  for (const row of rows) {
    for (let m = 0; m < count; m++) target[m] += centred[row * count + m];
  }
  let norm = 0;
  for (const value of target) norm += value * value;
  norm = Math.sqrt(norm) || 1;

  const total = centred.length / count;
  const out = new Float32Array(total);
  for (let row = 0; row < total; row++) {
    let dot = 0;
    for (let m = 0; m < count; m++) dot += centred[row * count + m] * target[m];
    out[row] = dot / norm;
  }
  return out;
}

/** How strongly each film carries all the requested moods, 0..1. */
export function moodIntensity(index: MoodIndex, moods: number[]): Float32Array {
  const { count, values } = index;
  const total = values.length / count;
  const out = new Float32Array(total);
  if (moods.length === 0) return out;
  for (let row = 0; row < total; row++) {
    let sum = 0;
    for (const m of moods) sum += values[row * count + m];
    out[row] = sum / moods.length;
  }
  return out;
}

/** The moods that stand out most in a set of films, strongest first. */
export function dominantMoods(index: MoodIndex, rows: number[], limit = 3): number[] {
  const { count, values, mean } = index;
  const lift = new Float32Array(count);
  for (const row of rows) {
    for (let m = 0; m < count; m++) lift[m] += values[row * count + m] - mean[m];
  }
  return Array.from({ length: count }, (_, m) => m)
    .filter((m) => lift[m] > 0)
    .sort((a, b) => lift[b] - lift[a])
    .slice(0, limit);
}

export function hasMood(index: MoodIndex, row: number, mood: number): boolean {
  const value = index.values[row * index.count + mood];
  // Above the catalogue mean as well, so a flat column does not let everything through.
  return value >= index.threshold[mood] && value > index.mean[mood];
}
