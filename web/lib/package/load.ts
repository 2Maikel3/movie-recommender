import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { readPackage, type FileSource } from "./read";
import type { DataPackage } from "./types";

/**
 * Where the package lives:
 * - PACKAGE_URL: base URL of a published package (Vercel Blob), used in production.
 * - PACKAGE_DIR: local folder, e.g. data/package from the offline build.
 * - otherwise the real package committed in data/package/ if present,
 *   falling back to the small sample package in sample-data/.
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

  const committed = path.join(/*turbopackIgnore: true*/ process.cwd(), "data", "package");
  const dir =
    env.PACKAGE_DIR ??
    (existsSync(path.join(committed, "manifest.json"))
      ? committed
      : path.join(/*turbopackIgnore: true*/ process.cwd(), "sample-data"));
  return async (name) =>
    new Uint8Array(await readFile(/*turbopackIgnore: true*/ path.join(dir, name)));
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
