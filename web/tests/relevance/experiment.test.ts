/** Compares embedding models. Skipped unless scripts/fase2.sh sets FASE2_DIR. */
import path from "node:path";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { describe, it } from "vitest";
import { readPackage } from "@/lib/package/read";
import type { DataPackage } from "@/lib/package/types";
import { search } from "@/lib/search/engine";
import { fileSource } from "../helpers";
import { measure, measureTopics, type Embed } from "./measure";

const DIR = process.env.FASE2_DIR;
const REAL = path.join(import.meta.dirname, "..", "..", "data", "package");
const EXAMPLES = ["futbol", "venganza", "ajedrez", "hackers", "far west"];

async function report(name: string, pkg: DataPackage, embed: Embed) {
  const { scores } = await measure(pkg, embed);
  const topics = (await measureTopics(pkg, embed)).scores;
  const pct = (value: number) => `${Math.round(value * 100)}`.padStart(3);
  let text = `\n## ${name}\n`;
  for (const [kind, { top10, top3 }] of Object.entries(topics)) {
    text += `${kind.padEnd(10)} top10 ${pct(top10)}%  top3 ${pct(top3)}%\n`;
  }
  text += Object.entries(scores).map(([kind, value]) => `${kind} ${pct(value)}%`).join(" | ") + "\n";
  for (const query of EXAMPLES) {
    const { hits } = await search(pkg, query, { limit: 5, embed });
    text += `  ${query}: ${hits.map((hit) => hit.film.title.en).join(" · ")}\n`;
  }
  return text;
}

describe.skipIf(!DIR || !existsSync(REAL))("phase 2 experiments", () => {
  it(process.env.FASE2_STEP ?? "skip", async () => {
    const dir = DIR!;
    const pkg = await readPackage(fileSource(REAL));

    if (process.env.FASE2_STEP === "queries") {
      // Every text the engine would send to an embedding model for the benchmark.
      const asked = new Set<string>();
      const record: Embed = async (text) => (asked.add(text), null);
      await measure(pkg, record);
      await measureTopics(pkg, record);
      for (const query of EXAMPLES) await search(pkg, query, { embed: record });
      mkdirSync(dir, { recursive: true });
      writeFileSync(path.join(dir, "queries.json"), JSON.stringify([...asked]));
      return;
    }

    let text = await report("Actual", pkg, async () => null);
    for (const folder of readdirSync(dir, { withFileTypes: true })) {
      const file = path.join(dir, folder.name, "queries.json");
      if (!folder.isDirectory() || !existsSync(file)) continue;
      const { model, dimensions, vectors } = JSON.parse(readFileSync(file, "utf8"));
      const bytes = readFileSync(path.join(dir, folder.name, "vectors.i8.bin"));
      const variant: DataPackage = {
        ...pkg,
        vectors: new Int8Array(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length)),
        manifest: { ...pkg.manifest, embedding: { ...pkg.manifest.embedding, model, dimensions } },
      };
      text += await report(`${model} · solo fichas nuevas (se podría publicar)`, variant, async () => null);
      text += await report(
        `${model} · techo, si Vercel pudiera entender la consulta`,
        variant,
        async (query) => (vectors[query] ? Float32Array.from(vectors[query]) : null),
      );
    }
    writeFileSync(path.join(dir, "resultados.txt"), text);
    console.log(text);
  }, 900_000);
});
