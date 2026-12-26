import type { DataPackage, Film } from "@/lib/package/types";
import { search } from "@/lib/search/engine";
import { EMPTY_FILTERS } from "@/lib/search/filters";
import cases from "./cases.json";
import topics from "./topics.json";

interface Case {
  kind: string;
  query: string;
  top: number;
  /** At least one of these films must be in the first `top` results. */
  any?: number[];
  /** Share of the first `top` results that meet every fact. */
  all?: { genre?: string; language?: string; person?: string; years?: number[] };
}

function meets(film: Film, facts: NonNullable<Case["all"]>): boolean {
  return (
    (!facts.genre || film.genres.includes(facts.genre)) &&
    (!facts.language || film.language === facts.language) &&
    (!facts.person || [...film.directors, ...film.cast].includes(facts.person)) &&
    (!facts.years || (film.year !== null && film.year >= facts.years[0] && film.year <= facts.years[1]))
  );
}

export type Embed = (text: string) => Promise<Float32Array | null>;

const noEmbedding: Embed = async () => null;

// The benchmarks list films, so they run on the films tab: series are not wrong answers.
const FILMS = { ...EMPTY_FILTERS, media: "movie" as const };

/** Score 0..1 per kind of query, and the queries that did not do well. */
export async function measure(pkg: DataPackage, embed: Embed = noEmbedding) {
  const byKind: Record<string, number[]> = {};
  const failures: string[] = [];
  for (const test of cases as Case[]) {
    const { hits } = await search(pkg, test.query, { limit: test.top, embed, filters: FILMS });
    const films = hits.map((h) => h.film);
    const score = test.all
      ? films.filter((f) => meets(f, test.all!)).length / Math.max(1, films.length)
      : Number(films.some((f) => f.media === "movie" && test.any!.includes(f.id)));
    (byKind[test.kind] ??= []).push(score);
    if (score < 1) {
      const got = films.slice(0, 6).map((f) => `${f.title.en} (${f.year})`);
      failures.push(`${test.kind} ${score.toFixed(1)} "${test.query}": ${got.join(" · ")}`);
    }
  }
  const scores = Object.fromEntries(
    Object.entries(byKind).map(([kind, all]) => [kind, all.reduce((a, b) => a + b, 0) / all.length]),
  );
  return { scores, failures };
}

interface TopicResult {
  kind: string;
  query: string;
  top10: number;
  top3: number;
  titles: string[];
}

/**
 * Short topic queries against well-known films about each topic. "topic" queries were used to
 * tune the ranking and "topic-new" ones only to check it. The lists are not complete, so 1 is
 * out of reach: compare the numbers between versions of the ranking.
 */
export async function measureTopics(pkg: DataPackage, embed: Embed = noEmbedding) {
  const results: TopicResult[] = [];
  for (const { kind, query, films } of topics) {
    const { hits } = await search(pkg, query, { limit: 10, embed, filters: FILMS });
    const found = hits.map((hit) => hit.film.media === "movie" && films.includes(hit.film.id));
    results.push({
      kind,
      query,
      top10: found.filter(Boolean).length / 10,
      top3: found.slice(0, 3).filter(Boolean).length / 3,
      titles: hits.map((hit) => hit.film.title.en),
    });
  }
  const mean = (kind: string, key: "top10" | "top3") => {
    const group = results.filter((result) => result.kind === kind);
    return group.reduce((sum, result) => sum + result[key], 0) / group.length;
  };
  const scores = Object.fromEntries(
    ["topic", "topic-new"].map((kind) => [kind, { top10: mean(kind, "top10"), top3: mean(kind, "top3") }]),
  );
  return { scores, results };
}
