import path from "node:path";
import { existsSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { readPackage } from "@/lib/package/read";
import { search } from "@/lib/search/engine";
import { fileSource } from "../helpers";
import { measure, measureTopics } from "./measure";

const REAL = path.join(import.meta.dirname, "..", "..", "data", "package");

/** Quality of the search on the real catalogue. Lower a threshold only on purpose. */
const MINIMUM = { plot: 0.85, "plot-new": 0.85, title: 0.9, like: 0.8, topic: 0.85, facts: 0.95 };

/** Share of the first results that are known films about the topic. */
const MINIMUM_TOPICS = { topic: { top10: 0.57, top3: 0.75 }, "topic-new": { top10: 0.53, top3: 0.68 } };

describe.skipIf(!existsSync(path.join(REAL, "manifest.json")))("relevance", () => {
  it("answers the benchmark queries on the committed package", async ({ skip }) => {
    const pkg = await readPackage(fileSource(REAL));
    if (!pkg.textIndex) skip("package without search index: run src.pipeline.build --index-only");

    const { scores, failures } = await measure(pkg);

    for (const [kind, minimum] of Object.entries(MINIMUM)) {
      expect(scores[kind], `${kind}\n${failures.join("\n")}`).toBeGreaterThanOrEqual(minimum);
    }
  }, 60_000);

  it("finds well-known films for short topics", async ({ skip }) => {
    const pkg = await readPackage(fileSource(REAL));
    if (!pkg.textIndex) skip("package without search index: run src.pipeline.build --index-only");

    const { scores, results } = await measureTopics(pkg);

    const report = results.map((r) => `${r.top10} ${r.query}: ${r.titles.slice(0, 5).join(" · ")}`).join("\n");
    for (const [kind, minimum] of Object.entries(MINIMUM_TOPICS)) {
      expect(scores[kind].top10, `${kind} top 10\n${report}`).toBeGreaterThanOrEqual(minimum.top10);
      expect(scores[kind].top3, `${kind} top 3\n${report}`).toBeGreaterThanOrEqual(minimum.top3);
    }
  }, 60_000);

  it("reads short queries as topics, not as obscure titles, names or dates", async ({ skip }) => {
    const pkg = await readPackage(fileSource(REAL));
    if (!pkg.textIndex) skip("package without search index: run src.pipeline.build --index-only");
    const run = (query: string) => search(pkg, query, { limit: 10, embed: async () => null });

    const west = await run("far west");
    expect(west.hits[0].film.genres).toContain("Western");

    // Also the title of a little-known romance, which stays visible further down.
    const heroes = await run("superheroes");
    expect(heroes.mode).toBe("text");
    expect(heroes.hits.findIndex((h) => h.film.title.en === "Superheroes")).toBe(3);

    // Sports films resemble chess films, but they are not about chess.
    const chess = await run("ajedrez");
    expect(chess.hits.slice(0, 5).map((h) => h.film.title.en)).not.toContain("Rocky");

    expect((await run("ciberpunk")).corrected).toBe("cyberpunk");
    expect((await run("antigua roma")).understood).toEqual([]);
    expect((await run("bandas de rock")).understood).toEqual([]);
    expect((await run("pelis de tarantino")).understood[0].value).toBe("Quentin Tarantino");
  }, 60_000);
});
