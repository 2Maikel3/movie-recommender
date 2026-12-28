import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { promisify } from "node:util";
import { gunzip } from "node:zlib";
import { readPackage, type FileSource } from "./read";
import type { DataPackage } from "./types";

/**
 * Where the package lives:
 * - PACKAGE_URL: base URL of a published package (Vercel Blob), used in production.
 * - PACKAGE_DIR: local folder, e.g. data/package from the offline build.
 * - otherwise the compressed package in .package/ (made by scripts/package.mjs before
 *   `dev` and `build`), then data/package/, then the small sample in sample-data/.
 */
export function packageSource(env = process.env): FileSource {
  const url = env.PACKAGE_URL;
  if (url) {
    const base = url.endsWith("/") ? url : `${url}/`;
    return async (name) => {
      const response = await fetch(new URL(name, base));
      if (!response.ok) {
        throw new Error(`Could not fetch ${name}: ${response.status}`);
      }
      return new Uint8Array(await response.arrayBuffer());
    };
  }

  const dir = env.PACKAGE_DIR ?? defaultDir();
  return async (name) => {
    const file = path.join(/*turbopackIgnore: true*/ dir, name);
    if (existsSync(`${file}.gz`)) {
      return new Uint8Array(await decompress(await readFile(/*turbopackIgnore: true*/ `${file}.gz`)));
    }
    return new Uint8Array(await readFile(/*turbopackIgnore: true*/ file));
  };
}

const decompress = promisify(gunzip);

function defaultDir(): string {
  const root = /*turbopackIgnore: true*/ process.cwd();
  for (const [folder, manifest] of [
    [".package", "manifest.json.gz"],
    ["data/package", "manifest.json"],
  ]) {
    const dir = path.join(/*turbopackIgnore: true*/ root, folder);
    if (existsSync(path.join(/*turbopackIgnore: true*/ dir, manifest))) return dir;
  }
  return path.join(/*turbopackIgnore: true*/ root, "sample-data");
}

let cached: Promise<DataPackage> | undefined;

/** Loaded once per server instance and kept in memory between requests. */
export function getPackage(): Promise<DataPackage> {
  cached ??= readPackage(packageSource()).catch((error) => {
    cached = undefined;
    throw error;
  });
  return cached;
}
