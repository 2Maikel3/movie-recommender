import { describe, expect, it } from "vitest";
import { buildTitleLookup, findTitles } from "@/lib/search/entities";
import { embedQuery } from "@/lib/search/embed";
import { findFilm, search, similarTo } from "@/lib/search/engine";
import { normalise } from "@/lib/search/text";
import { loadSample } from "./helpers";

const noEmbedding = async () => null;

describe("text", () => {
  it("normalises like the Python pipeline", () => {
    expect(normalise("Amor en París!")).toBe("amor en paris");
    expect(normalise("Lluvia de neón")).toBe("lluvia de neon");
  });
});

describe("title recognition", () => {
  it("finds several titles and leaves the rest of the query", async () => {
    const pkg = await loadSample();
    const lookup = buildTitleLookup(pkg.titleIndex);

    const { matches, rest } = findTitles(
      "quiero algo como Arenas de Arrakor con ambientación de Neon Rain y más acción",
      lookup,
    );

    expect(matches.map((m) => pkg.films[m.film].id).sort()).toEqual([101, 103]);
    expect(rest).toContain("accion");
    expect(rest).not.toContain("arrakor");
  });

  it("prefers the longest title", async () => {
    const pkg = await loadSample();
    const { matches } = findTitles(
      "sands of arrakor part two",
      buildTitleLookup(pkg.titleIndex),
    );

    expect(matches.map((m) => pkg.films[m.film].id)).toEqual([102]);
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

  it("falls back to keywords when there is no embedding provider", async () => {
    const pkg = await loadSample();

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

    const result = await search(pkg, "como Neon Rain pero con romance", {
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
