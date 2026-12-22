import type { DataPackage, Film } from "@/lib/package/types";
import { search } from "@/lib/search/engine";
import cases from "./cases.json";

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

/** Score 0..1 per kind of query, and the queries that did not do well. */
export async function measure(pkg: DataPackage) {
  const byKind: Record<string, number[]> = {};
  const failures: string[] = [];
  for (const test of cases as Case[]) {
    const { hits } = await search(pkg, test.query, { limit: test.top, embed: async () => null });
    const films = hits.map((h) => h.film);
    const score = test.all
      ? films.filter((f) => meets(f, test.all!)).length / Math.max(1, films.length)
      : Number(films.some((f) => test.any!.includes(f.id)));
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
