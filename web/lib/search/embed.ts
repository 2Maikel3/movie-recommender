import type { Manifest } from "@/lib/package/types";

/**
 * Turns free text into a vector with the SAME model that embedded the catalogue
 * (manifest.embedding.model), through the Vercel AI Gateway. Returns null when no
 * embedding provider is configured or the call fails, so search degrades to
 * title and keyword matching instead of breaking.
 */
export async function embedQuery(
  text: string,
  manifest: Manifest,
  env = process.env,
  fetcher: typeof fetch = fetch,
): Promise<Float32Array | null> {
  const key = env.AI_GATEWAY_API_KEY;
  const model = manifest.embedding.model;

  // Local sentence-transformers and test models cannot be called from Vercel.
  if (!key || !model.includes("/") || model.startsWith("sentence-transformers/")) {
    return null;
  }

  try {
    const response = await fetcher("https://ai-gateway.vercel.sh/v1/embeddings", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${key}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model,
        input: [text],
        dimensions: manifest.embedding.dimensions,
      }),
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) return null;

    const body = (await response.json()) as {
      data?: { embedding?: number[] }[];
    };
    const embedding = body.data?.[0]?.embedding;
    if (!embedding || embedding.length !== manifest.embedding.dimensions) {
      return null;
    }
    return normaliseVector(Float32Array.from(embedding));
  } catch {
    return null;
  }
}

export function normaliseVector(vector: Float32Array): Float32Array {
  let sum = 0;
  for (const value of vector) sum += value * value;
  const norm = Math.sqrt(sum) || 1;
  return vector.map((value) => value / norm);
}
