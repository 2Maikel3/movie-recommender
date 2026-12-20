import { createHash } from "node:crypto";
import type { DataPackage, Film, Manifest, MoodVocabulary } from "./types";

export const FORMAT_VERSION = 1;

const REQUIRED_FILES = [
  "films.json",
  "vectors.i8.bin",
  "neighbors.bin",
  "title_index.json",
] as const;

const MOOD_FILES = ["moods.json", "moods.u8.bin"] as const;

/** Fetches one package file as bytes (from disk, or from a URL in production). */
export type FileSource = (name: string) => Promise<Uint8Array>;

function sha256(bytes: Uint8Array): string {
  return createHash("sha256").update(bytes).digest("hex");
}

function toArrayBuffer(bytes: Uint8Array): ArrayBuffer {
  return bytes.buffer.slice(
    bytes.byteOffset,
    bytes.byteOffset + bytes.byteLength,
  ) as ArrayBuffer;
}

function parseJson<T>(bytes: Uint8Array): T {
  return JSON.parse(new TextDecoder().decode(bytes)) as T;
}

/** Reads and verifies a data package. Mirrors read_package() in the Python pipeline. */
export async function readPackage(source: FileSource): Promise<DataPackage> {
  const manifest = parseJson<Manifest>(await source("manifest.json"));

  if (manifest.format_version !== FORMAT_VERSION) {
    throw new Error(
      `Unsupported package format_version ${manifest.format_version}`,
    );
  }

  const files: Record<string, Uint8Array> = {};
  const names = manifest.moods ? [...REQUIRED_FILES, ...MOOD_FILES] : REQUIRED_FILES;
  for (const name of names) {
    const entry = manifest.files[name];
    if (!entry) throw new Error(`Manifest is missing ${name}`);
    const bytes = await source(name);
    if (sha256(bytes) !== entry.sha256) {
      throw new Error(`Checksum mismatch for ${name}`);
    }
    files[name] = bytes;
  }

  const count = manifest.film_count;
  const { dimensions } = manifest.embedding;
  const k = manifest.neighbors.k;

  const vectors = new Int8Array(toArrayBuffer(files["vectors.i8.bin"]));
  if (vectors.length !== count * dimensions) {
    throw new Error("vectors.i8.bin has an unexpected size");
  }

  const neighborBuffer = toArrayBuffer(files["neighbors.bin"]);
  const half = count * k * 4;
  if (neighborBuffer.byteLength !== half * 2) {
    throw new Error("neighbors.bin has an unexpected size");
  }

  let moods: MoodVocabulary | null = null;
  let moodScores: Uint8Array | null = null;
  if (manifest.moods) {
    moods = parseJson<MoodVocabulary>(files["moods.json"]);
    moodScores = new Uint8Array(toArrayBuffer(files["moods.u8.bin"]));
    if (
      moods.moods.length !== manifest.moods.count ||
      moodScores.length !== count * manifest.moods.count
    ) {
      throw new Error("mood files have an unexpected size");
    }
  }

  return {
    manifest,
    films: parseJson<Film[]>(files["films.json"]),
    vectors,
    neighborIndices: new Uint32Array(neighborBuffer.slice(0, half)),
    neighborScores: new Float32Array(neighborBuffer.slice(half)),
    titleIndex: parseJson(files["title_index.json"]),
    moods,
    moodScores,
  };
}
