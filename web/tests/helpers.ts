import { readFile } from "node:fs/promises";
import path from "node:path";
import { readPackage } from "@/lib/package/read";

export const SAMPLE_DIR = path.join(import.meta.dirname, "..", "sample-data");

export const fileSource = (dir: string) => async (name: string) =>
  new Uint8Array(await readFile(path.join(dir, name)));

export const loadSample = () => readPackage(fileSource(SAMPLE_DIR));
