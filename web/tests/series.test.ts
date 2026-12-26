import path from "node:path";
import { describe, expect, it } from "vitest";
import { constraintLabel } from "@/lib/i18n";
import { readPackage } from "@/lib/package/read";
import { search, similarTo, findFilm, type SearchResponse } from "@/lib/search/engine";
import { EMPTY_FILTERS, filterOptions, parseFilters } from "@/lib/search/filters";
import { understand } from "@/lib/search/understand";
import { fileSource, loadSample } from "./helpers";

// Built from tests/fixtures/movies.jsonl and series.jsonl:
//   python -m src.pipeline.build --input tests/fixtures/movies.jsonl \
//     --series tests/fixtures/series.jsonl --output web/tests/fixtures/mixed --embedder hashing:64
const loadMixed = () => readPackage(fileSource(path.join(import.meta.dirname, "fixtures", "mixed")));

const run = async (query: string, media?: "movie" | "tv" | "all") =>
  search(await loadMixed(), query, {
    embed: async () => null,
    filters: { ...EMPTY_FILTERS, media },
  });
const kinds = (result: SearchResponse) => [...new Set(result.hits.map((h) => h.film.media))].sort();

describe("films and series", () => {
  it("searches both by default, or only the chosen kind", async () => {
    const query = "space empire";

    expect(kinds(await run(query))).toEqual(["movie", "tv"]);
    expect(kinds(await run(query, "movie"))).toEqual(["movie"]);
    expect(kinds(await run(query, "tv"))).toEqual(["tv"]);
  });

  it("lists the best of a tab without a query", async () => {
    expect(kinds(await run("", "tv"))).toEqual(["tv"]);
    expect(kinds(await run("", "all"))).toEqual(["movie", "tv"]);
    expect((await run("")).mode).toBe("empty");
  });

  it("reads the kind from the words, unless a tab was chosen", async () => {
    const asked = await run("series de ciencia ficción");

    expect(kinds(asked)).toEqual(["tv"]);
    expect(asked.understood).toContainEqual({ kind: "media", value: "tv" });
    expect(kinds(await run("series de ciencia ficción", "movie"))).toEqual(["movie"]);
    expect(constraintLabel({ kind: "media", value: "tv" }, "es")).toBe("Series");
  });

  it("does not take a serial killer for a request for series", async () => {
    const pkg = await loadMixed();

    expect(understand(pkg, "un asesino en serie").media).toBeNull();
    expect(understand(pkg, "series y películas de detectives").media).toBeNull();
  });

  it("ignores the word when there are no series", async () => {
    expect(understand(await loadSample(), "series de terror").media).toBeNull();
  });

  it("finds series like a film, and films like a series", async () => {
    const series = await run("series como Sands of Arrakor");
    expect(series.mentioned.map((f) => f.media)).toEqual(["movie"]);
    expect(kinds(series)).toEqual(["tv"]);

    const films = await run("películas como Orbit Station");
    expect(films.mentioned.map((f) => f.media)).toEqual(["tv"]);
    expect(kinds(films)).toEqual(["movie"]);
  });

  it("looks for series like a film whose title is typed in the series tab", async () => {
    const result = await run("Sands of Arrakor", "tv");

    expect(result.mentioned.map((f) => f.id)).toEqual([101]);
    expect(kinds(result)).toEqual(["tv"]);
  });

  it("keeps a film and a series with the same TMDB id apart", async () => {
    const pkg = await loadMixed();

    expect(findFilm(pkg, 101)?.title.en).toBe("Sands of Arrakor");
    expect(findFilm(pkg, 101, "tv")?.title.en).toBe("Orbit Station");
    expect(similarTo(pkg, 101, 3, "tv").every((s) => s.film.media === "tv")).toBe(true);
    expect(similarTo(pkg, 101, 3).every((s) => s.film.media === "movie")).toBe(true);
  });

  it("filters series by seasons and leaves them out of film lengths", async () => {
    const pkg = await loadMixed();
    const by = async (query: string) =>
      (await search(pkg, "", { filters: parseFilters(new URLSearchParams(query)) })).hits;

    expect((await by("media=tv&seas=many")).map((h) => h.film.id)).toEqual([503]);
    expect((await by("media=all&dur=long")).every((h) => h.film.media === "movie")).toBe(true);
    expect(filterOptions(pkg, "movie").genres).not.toContain("Politics");
    expect(filterOptions(pkg, "tv").genres).toContain("Politics");
  });
});
