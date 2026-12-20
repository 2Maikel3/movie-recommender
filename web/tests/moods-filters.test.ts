import { describe, expect, it } from "vitest";
import { search } from "@/lib/search/engine";
import { filterOptions, parseFilters, providerKey } from "@/lib/search/filters";
import { detectMoods, getMoodIndex } from "@/lib/search/moods";
import { loadSample } from "./helpers";

const noEmbedding = async () => null;
const ids = (hits: { film: { id: number } }[]) => hits.map((h) => h.film.id);

describe("mood detection", () => {
  it("finds mood words, prefixes and phrases in Spanish and English", async () => {
    const index = getMoodIndex(await loadSample())!;
    const tokens = "algo angustioso con humor negro y un giro final creepy".split(" ");

    const { moods, feeling } = detectMoods(index, tokens);

    expect(moods.map((m) => index.ids[m]).sort()).toEqual(
      ["darkcomedy", "distressing", "twist", "unsettling"].sort(),
    );
    expect(feeling).toBe(false);
  });

  it("spots feeling phrasing", async () => {
    const index = getMoodIndex(await loadSample())!;

    expect(detectMoods(index, "que me haga sentir como".split(" ")).feeling).toBe(true);
    expect(detectMoods(index, "same vibe as".split(" ")).feeling).toBe(true);
  });
});

describe("mood search", () => {
  it("'feel like X' ranks by how films feel, not by plot", async () => {
    const pkg = await loadSample();

    const plot = await search(pkg, "parecida a Neon Rain", { embed: noEmbedding });
    const feel = await search(pkg, "algo que me haga sentir como Neon Rain", {
      embed: noEmbedding,
    });

    expect(feel.feeling).toBe(true);
    expect(plot.feeling).toBe(false);
    expect(feel.mentioned.map((f) => f.id)).toEqual([103]);
    // Chrome Ghosts shares the paranoid, mysterious, unsettling mood.
    expect(feel.hits[0].film.id).toBe(104);
    expect(feel.moods).toContain("paranoid");
  });

  it("ranks by mood words alone", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "algo bonito y reconfortante", { embed: noEmbedding });

    expect(result.moods).toContain("heartwarming");
    expect(ids(result.hits).slice(0, 2).sort()).toEqual([105, 108]);
  });
});

describe("filters", () => {
  it("parses URL parameters and ignores junk", () => {
    const filters = parseFilters(
      new URLSearchParams("g=Thriller&g=Crime&from=1990&to=abc&dur=long&rating=7&p=Netflix&mood=tense"),
    );

    expect(filters).toMatchObject({
      genres: ["Thriller", "Crime"],
      yearFrom: 1990,
      yearTo: undefined,
      duration: "long",
      minRating: 7,
      providers: ["Netflix"],
      moods: ["tense"],
    });
  });

  it("groups platform variants", () => {
    expect(providerKey("Netflix Standard with Ads")).toBe("Netflix");
    expect(providerKey("HBO Max Amazon Channel")).toBe("HBO Max");
    expect(providerKey("Movistar Plus+ Ficción Total ")).toBe("Movistar Plus+");
    expect(providerKey("Sky Showtime Amazon Channel")).toBe("SkyShowtime");
  });

  it("applies filters to a query", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "parecida a Sands of Arrakor", {
      embed: noEmbedding,
      filters: parseFilters({ g: "Thriller", from: "1990" }),
    });

    for (const { film } of result.hits) {
      expect(film.genres).toContain("Thriller");
      expect(film.year).toBeGreaterThanOrEqual(1990);
    }
    expect(ids(result.hits)).not.toContain(103);
  });

  it("browses with filters and no query", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "", {
      filters: parseFilters({ ol: "en", dur: "short" }),
    });

    expect(result.mode).toBe("browse");
    expect(ids(result.hits)).toEqual([108]);
  });

  it("filters by streaming platform and mood", async () => {
    const pkg = await loadSample();

    const netflix = await search(pkg, "", { filters: parseFilters({ p: "Netflix" }) });
    const tense = await search(pkg, "", { filters: parseFilters({ mood: "paranoid" }) });

    expect(ids(netflix.hits).sort()).toEqual([101, 102]);
    expect(ids(tense.hits)).toContain(104);
    expect(ids(tense.hits)).not.toContain(105);
  });

  it("offers options from the catalogue", async () => {
    const options = filterOptions(await loadSample());

    expect(options.genres[0]).toBe("Science Fiction");
    expect(options.providers).toContain("Netflix");
    expect(options.moods.length).toBe(24);
    expect(options.decades[0]).toBe(2020);
  });
});

describe("mood filter with a query", () => {
  it("still ranks when the words match nothing but a mood is chosen", async () => {
    const pkg = await loadSample();

    const result = await search(pkg, "algo bonito", {
      embed: noEmbedding,
      filters: parseFilters({ mood: "heartwarming" }),
    });

    expect(ids(result.hits)).toContain(108);
  });
});
