// Prepares the data package the server ships with: compressed, in .package/.
//
// If package-release.json names a published package it is downloaded from the GitHub
// release, otherwise the one in data/package/ is used.
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import { gzip } from "node:zlib";

const web = path.join(import.meta.dirname, "..");
const output = path.join(web, ".package");
const pointer = path.join(web, "package-release.json");

async function download() {
  const { url } = JSON.parse(await readFile(pointer, "utf8"));
  console.log(`Downloading the data package from ${url}`);
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Could not download the package: ${response.status}`);
  const folder = await mkdtemp(path.join(tmpdir(), "package-"));
  const archive = path.join(folder, "package.tar.gz");
  await writeFile(archive, new Uint8Array(await response.arrayBuffer()));
  const files = path.join(folder, "files");
  await mkdir(files);
  execFileSync("tar", ["-xzf", archive, "-C", files]);
  return files;
}

const source = existsSync(pointer) ? await download() : path.join(web, "data", "package");

await rm(output, { recursive: true, force: true });
if (existsSync(path.join(source, "manifest.json"))) {
  await mkdir(output);
  const compress = promisify(gzip);
  for (const name of await readdir(source)) {
    const bytes = await compress(await readFile(path.join(source, name)), { level: 9 });
    await writeFile(path.join(output, `${name}.gz`), bytes);
  }
  console.log("Data package ready in .package/");
}
