import { cp, mkdtemp, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { readPackage } from "@/lib/package/read";
import { fileSource, loadSample, SAMPLE_DIR } from "./helpers";

describe("data package reader", () => {
  it("loads the sample package with consistent shapes", async () => {
    const pkg = await loadSample();
    const { film_count, embedding, neighbors } = pkg.manifest;

    expect(pkg.films).toHaveLength(film_count);
    expect(pkg.vectors).toHaveLength(film_count * embedding.dimensions);
    expect(pkg.neighborIndices).toHaveLength(film_count * neighbors.k);
    expect(pkg.neighborScores).toHaveLength(film_count * neighbors.k);
  });

  it("keeps Spanish titles and Spanish providers", async () => {
    const pkg = await loadSample();
    const film = pkg.films.find((f) => f.id === 101)!;

    expect(film.title.es).toBe("Arenas de Arrakor");
    expect(film.providers_es[0].name).toBe("Netflix");
  });

  it("rejects a file that does not match its checksum", async () => {
    const dir = await mkdtemp(path.join(os.tmpdir(), "pkg-"));
    await cp(SAMPLE_DIR, dir, { recursive: true });
    await writeFile(path.join(dir, "films.json"), "[]");

    await expect(readPackage(fileSource(dir))).rejects.toThrow(/Checksum/);
  });

  it("rejects an unknown format version", async () => {
    const source = fileSource(SAMPLE_DIR);
    const patched = async (name: string) => {
      const bytes = await source(name);
      if (name !== "manifest.json") return bytes;
      const manifest = JSON.parse(new TextDecoder().decode(bytes));
      manifest.format_version = 99;
      return new TextEncoder().encode(JSON.stringify(manifest));
    };

    await expect(readPackage(patched)).rejects.toThrow(/format_version/);
  });
});
