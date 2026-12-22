import path from "node:path";
import { existsSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { readPackage } from "@/lib/package/read";
import { fileSource } from "../helpers";
import { measure } from "./measure";

const REAL = path.join(import.meta.dirname, "..", "..", "data", "package");

/** Quality of the search on the real catalogue. Lower a threshold only on purpose. */
const MINIMUM = { plot: 0.85, "plot-new": 0.85, title: 0.9, like: 0.8, topic: 0.85, facts: 0.95 };

describe.skipIf(!existsSync(path.join(REAL, "manifest.json")))("relevance", () => {
  it("answers the benchmark queries on the committed package", async ({ skip }) => {
    const pkg = await readPackage(fileSource(REAL));
    if (!pkg.textIndex) skip("package without search index: run src.pipeline.build --index-only");

    const { scores, failures } = await measure(pkg);

    for (const [kind, minimum] of Object.entries(MINIMUM)) {
      expect(scores[kind], `${kind}\n${failures.join("\n")}`).toBeGreaterThanOrEqual(minimum);
    }
  }, 60_000);
});
