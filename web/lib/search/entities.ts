import { contentTokens, normalise } from "./text";

export interface TitleMatch {
  film: number;
  /** Token range [start, end) of the query that named the film. */
  start: number;
  end: number;
}

const MAX_TITLE_TOKENS = 8;
const MIN_TITLE_CHARS = 3;

export function buildTitleLookup(
  titleIndex: { t: string; i: number }[],
): Map<string, number> {
  const lookup = new Map<string, number>();
  for (const { t, i } of titleIndex) {
    if (!lookup.has(t)) lookup.set(t, i);
  }
  return lookup;
}

/**
 * Finds film titles inside a free-text query, preferring the longest match at each
 * position, without overlaps. "like dune with blade runner atmosphere" finds both films.
 */
export function findTitles(
  query: string,
  lookup: Map<string, number>,
): { matches: TitleMatch[]; rest: string } {
  const tokens = normalise(query).split(" ").filter(Boolean);
  const matches: TitleMatch[] = [];
  const used = new Array(tokens.length).fill(false);

  for (let size = Math.min(MAX_TITLE_TOKENS, tokens.length); size >= 1; size--) {
    for (let start = 0; start + size <= tokens.length; start++) {
      if (used.slice(start, start + size).some(Boolean)) continue;
      const phrase = tokens.slice(start, start + size).join(" ");
      if (phrase.length < MIN_TITLE_CHARS) continue;
      // A title made only of filler words ("the", "like") is not a reference.
      if (contentTokens(phrase).length === 0) continue;
      const film = lookup.get(phrase);
      if (film === undefined) continue;
      matches.push({ film, start, end: start + size });
      for (let t = start; t < start + size; t++) used[t] = true;
    }
  }

  matches.sort((a, b) => a.start - b.start);
  const rest = tokens.filter((_, index) => !used[index]).join(" ");
  return { matches, rest };
}
