import type { Manifest } from "@/lib/package/types";

/**
 * Turns free text into a vector with the SAME model that embedded the catalogue
 * (manifest.embedding.model): Google Gemini (GEMINI_API_KEY, free tier) when the
 * model is a gemini one, otherwise the Vercel AI Gateway (AI_GATEWAY_API_KEY).
 * Returns null when no embedding provider is configured or the call fails, so
 * search degrades to title and keyword matching instead of breaking.
 */
export async function embedQuery(
  text: string,
  manifest: Manifest,
  env = process.env,
  fetcher: typeof fetch = fetch,
): Promise<Float32Array | null> {
  const model = manifest.embedding.model;
  if (model.startsWith("gemini")) {
    return embedWithGemini(text, manifest, env, fetcher);
  }
  const key = env.AI_GATEWAY_API_KEY;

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

async function embedWithGemini(
  text: string,
  manifest: Manifest,
  env: NodeJS.ProcessEnv,
  fetcher: typeof fetch,
): Promise<Float32Array | null> {
  const key = env.GEMINI_API_KEY;
  if (!key) return null;
  const { model, dimensions } = manifest.embedding;

  try {
    const response = await fetcher(
      `https://generativelanguage.googleapis.com/v1beta/models/${model}:embedContent`,
      {
        method: "POST",
        headers: { "x-goog-api-key": key, "Content-Type": "application/json" },
        body: JSON.stringify({
          model: `models/${model}`,
          content: { parts: [{ text }] },
          taskType: "RETRIEVAL_QUERY",
          outputDimensionality: dimensions,
        }),
        signal: AbortSignal.timeout(4000),
      },
    );
    if (!response.ok) return null;

    const body = (await response.json()) as { embedding?: { values?: number[] } };
    const values = body.embedding?.values;
    if (!values || values.length < dimensions) return null;
    // Truncated vectors must be re-normalised.
    return normaliseVector(Float32Array.from(values.slice(0, dimensions)));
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
