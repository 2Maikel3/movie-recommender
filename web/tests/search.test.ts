import { describe, expect, it } from "vitest";
import { embedQuery } from "@/lib/search/embed";
import { findFilm, search, similarTo } from "@/lib/search/engine";
import { editDistance, normalise, stem } from "@/lib/search/text";
import { understand } from "@/lib/search/understand";
import stems from "../../contracts/stems.json";
import { loadSample } from "./helpers";

const noEmbedding = async () => null;

describe("text", () => {
  it("normalises like the Python pipeline", () => {
    expect(normalise("Amor en París!")).toBe("amor en paris");
    expect(normalise("Lluvia de neón")).toBe("lluvia de neon");
  });

  it("stems like the Python pipeline", () => {
    for (const [word, expected] of Object.entries(stems)) expect(stem(word)).toBe(expected);
  });

  it("measures typos, swapped letters included", () => {
    expect(editDistance("jhon", "john", 1)).toBe(1);
    expect(editDistance("poter", "potter", 1)).toBe(1);
    expect(editDistance("alien", "dune", 1)).toBe(2);
  });
});

describe("understanding a query", () => {
  const read = async (query: string) => {
    const pkg = await loadSample();
    const result = understand(pkg, query);
    return {
      ...result,
      seeds: result.seeds.map((row) => pkg.films[row].id),
      exact: result.exact.map((row) => pkg.films[row].id),
      asked: result.constraints.map((c) => `${c.not ? "not " : ""}${c.kind}:${c.value}`),
    };
  };

  it("finds several reference titles and leaves the rest", async () => {
    const result = await read("quiero algo como Arenas de Arrakor con ambientación de Neon Rain y robots");

    expect(result.seeds.sort()).toEqual([101, 103]);
    expect(result.content).toEqual(["robots"]);
  });

  it("prefers the longest title and accepts a list of titles", async () => {
    expect((await read("como sands of arrakor part two")).seeds).toEqual([102]);
    expect((await read("Neon Rain y Chrome Ghosts")).seeds.sort()).toEqual([103, 104]);
  });

  it("treats a bare title as a lookup, with typos too", async () => {
    expect((await read("neon rain")).exact).toEqual([103]);
    const typo = await read("sands of arakor");
    expect(typo.exact).toEqual([101]);
    expect(typo.corrected).toBe("sands of arrakor");
  });

  it("reads genre, language, decade, length and people", async () => {
    expect((await read("comedias románticas coreanas de los 90")).asked).toEqual([
      "genre:Comedy",
      "genre:Romance",
      "language:ko",
      "years:1990-1999",
    ]);
    expect((await read("terror de menos de 90 minutos")).asked).toEqual(["genre:Horror", "duration:<90"]);
    expect((await read("algo de Lena Ortiz")).asked).toEqual(["person:Lena Ortiz"]);
    expect((await read("drama de 2010 en adelante")).asked[1]).toMatch(/^years:2010-/);
    expect((await read("ciencia ficción antes de 1980")).asked).toEqual([
      "genre:Science Fiction",
      "years:1800-1979",
    ]);
  });

  it("understands what the query rules out", async () => {
    expect((await read("comedia que no sea romántica")).asked).toEqual(["genre:Comedy", "not genre:Romance"]);
    expect((await read("algo sin violencia")).asked).toEqual(["not word:violencia"]);
    expect((await read("engaña a todos sin saberlo")).asked).toEqual([]);
  });

  it("ignores who the film is for and small talk", async () => {
    expect((await read("quiero una peli para ver con mis padres")).content).toEqual([]);
  });
});

describe("search", () => {
  it("returns an empty response for an empty query", async () => {
    const pkg = await loadSample();

    expect((await search(pkg, "   ")).mode).toBe("empty");
  });

  it("ranks by the vectors of the mentioned titles and excludes them", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "parecida a Sands of Arrakor", {
      embed: noEmbedding,
    });

    expect(result.mode).toBe("titles");
    expect(result.mentioned.map((f) => f.id)).toEqual([101]);
    expect(result.hits.map((h) => h.film.id)).not.toContain(101);
    expect(result.hits[0].film.id).toBe(102);
    expect(result.hits[0].because).toEqual([101]);
  });

  it("puts the film first when the query is its title", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "sands of arrakor", { embed: noEmbedding });

    expect(result.mode).toBe("lookup");
    expect(result.hits.slice(0, 2).map((h) => h.film.id)).toEqual([101, 102]);
  });

  it("still works by words with a package that has no search index", async () => {
    const pkg = { ...(await loadSample()), textIndex: null };

    const result = await search(pkg, "android detective dystopian city", {
      embed: noEmbedding,
    });

    expect(result.mode).toBe("keywords");
    expect(result.hits.slice(0, 2).map((h) => h.film.id).sort()).toEqual([103, 104]);
  });

  it("understands Spanish keywords", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "detective androides lluvia", {
      embed: noEmbedding,
    });

    expect(result.hits[0].film.id).toBe(103);
  });

  it("blends text with the mentioned titles when embeddings exist", async () => {
    const pkg = await loadSample();
    const dims = pkg.manifest.embedding.dimensions;
    const fake = async () => new Float32Array(dims).fill(1 / Math.sqrt(dims));

    const result = await search(pkg, "como Neon Rain pero con policías", {
      embed: fake,
    });

    expect(result.mode).toBe("titles+text");
    expect(result.hits.length).toBeGreaterThan(0);
  });

  it("respects the limit", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "the", { embed: noEmbedding, limit: 3 });

    expect(result.hits.length).toBeLessThanOrEqual(3);
  });
});

describe("similar films", () => {
  it("reads precomputed neighbours without recomputing", async () => {
    const pkg = await loadSample();

    const similar = similarTo(pkg, 101, 3);

    expect(similar[0].film.id).toBe(102);
    expect(similar.map((s) => s.score)).toEqual(
      [...similar.map((s) => s.score)].sort((a, b) => b - a),
    );
    expect(similarTo(pkg, 999)).toEqual([]);
    expect(findFilm(pkg, 103)?.title.en).toBe("Neon Rain");
  });
});

describe("query embedding", () => {
  const manifest = {
    embedding: { model: "openai/text-embedding-3-small", dimensions: 3 },
  } as never;

  it("is skipped without an API key", async () => {
    expect(await embedQuery("x", manifest, {} as never)).toBeNull();
  });

  it("is skipped for local models that Vercel cannot run", async () => {
    const local = { embedding: { model: "sentence-transformers/x", dimensions: 3 } } as never;

    expect(await embedQuery("x", local, { AI_GATEWAY_API_KEY: "k" } as never)).toBeNull();
  });

  it("returns a normalised vector from the gateway", async () => {
    const fetcher = (async () =>
      new Response(JSON.stringify({ data: [{ embedding: [3, 0, 4] }] }))) as typeof fetch;

    const vector = await embedQuery("x", manifest, { AI_GATEWAY_API_KEY: "k" } as never, fetcher);

    expect(Array.from(vector!)).toEqual([0.6000000238418579, 0, 0.800000011920929]);
  });

  it("embeds queries with Gemini when the catalogue used a gemini model", async () => {
    const gemini = { embedding: { model: "gemini-embedding-001", dimensions: 3 } } as never;
    let body: Record<string, unknown> = {};
    const fetcher = (async (_url: string, init: RequestInit) => {
      body = JSON.parse(String(init.body));
      return new Response(JSON.stringify({ embedding: { values: [3, 0, 4, 9] } }), { status: 200 });
    }) as unknown as typeof fetch;

    expect(await embedQuery("x", gemini, {} as never, fetcher)).toBeNull();
    const vector = await embedQuery("x", gemini, { GEMINI_API_KEY: "k" } as never, fetcher);
    expect(body.taskType).toBe("RETRIEVAL_QUERY");
    expect(body.outputDimensionality).toBe(3);
    expect(Array.from(vector!)).toEqual([0.6000000238418579, 0, 0.800000011920929]);
  });

  it("degrades to null on gateway errors or wrong dimensions", async () => {
    const env = { AI_GATEWAY_API_KEY: "k" } as never;
    const failing = (async () => new Response("no", { status: 500 })) as typeof fetch;
    const wrong = (async () =>
      new Response(JSON.stringify({ data: [{ embedding: [1, 2] }] }))) as typeof fetch;

    expect(await embedQuery("x", manifest, env, failing)).toBeNull();
    expect(await embedQuery("x", manifest, env, wrong)).toBeNull();
  });
});
