/** One int8 row as floats. The scale is irrelevant: every use below is a cosine. */
export function rowVector(rows: Int8Array, dimensions: number, row: number): Float32Array {
  return Float32Array.from(rows.subarray(row * dimensions, (row + 1) * dimensions));
}

/** Cosine similarity between a vector and every row. */
export function cosines(rows: Int8Array, dimensions: number, query: Float32Array): Float32Array {
  const total = rows.length / dimensions;
  const out = new Float32Array(total);
  let queryNorm = 0;
  for (const value of query) queryNorm += value * value;
  if (queryNorm === 0) return out;

  for (let row = 0, base = 0; row < total; row++, base += dimensions) {
    let dot = 0;
    let norm = 0;
    for (let d = 0; d < dimensions; d++) {
      const value = rows[base + d];
      dot += value * query[d];
      norm += value * value;
    }
    out[row] = norm === 0 ? 0 : dot / Math.sqrt(norm * queryNorm);
  }
  return out;
}

/**
 * Puts scores from different models on one scale: 0 is an average film or worse, 1 is the
 * best one. `skip` rows (the films the user named) do not count as the best.
 */
export function rescale(scores: Float32Array, skip: ReadonlySet<number> = new Set()): Float32Array {
  let sum = 0;
  let max = -Infinity;
  for (let i = 0; i < scores.length; i++) {
    sum += scores[i];
    if (!skip.has(i) && scores[i] > max) max = scores[i];
  }
  const mean = sum / scores.length;
  const range = max - mean;
  return scores.map((s) => (range > 0 ? Math.min(1, Math.max(0, (s - mean) / range)) : 0));
}
