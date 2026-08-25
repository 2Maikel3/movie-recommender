# Movie Finder — Hybrid Ranking and Recommendation Plan

## 1. Objective

Return a small, varied list of real films that satisfies every explicit
constraint and is meaningfully aligned with a visitor's request. The ranker is
deterministic after retrieval: an LLM may interpret text into filters, but it
never chooses titles or assigns the final order.

## 2. Inputs

| Input | Source | Role |
| --- | --- | --- |
| `query_text` | visitor | semantic and lexical intent |
| `hard_filters` | controls plus validated Gemini output | eligibility only |
| `soft_preferences` | validated Gemini output | rank boost, never an exclusion |
| `seed_film` | `More like this` action | similarity intent |
| `session_feedback` | current anonymous session | modest personal re-ranking |
| `catalogue_version` | active release | reproducibility |

Hard filters include exclusions, runtime, year, country, language, rating,
provider, availability type, and adult/certification constraints. They are
never relaxed silently. If they leave no eligible title, the UI explains which
constraint can be loosened.

## 3. Candidate retrieval

Three independently useful candidate sources prevent a single retrieval method
from dominating:

1. **Semantic candidates** — embed the query with the same multilingual model
   used for film documents and retrieve the nearest Vectorize records.
2. **Lexical candidates** — query D1 FTS5 over titles, alternate titles,
   overview, people, genres, and keywords.
3. **Seed candidates** — when `More like this` is used, retrieve titles nearest
   to the seed film embedding.

The Worker joins candidate IDs to D1 metadata and applies hard filters before
scoring. It requests a deliberately larger candidate pool than the UI displays;
if filtering leaves fewer than the desired results, it may return a shorter
list but never violates a hard filter. A no-query Explore collection does not
run this pipeline: it uses a precomputed, documented collection.

Candidates are deduplicated by TMDB ID and franchise duplicates can be
suppressed after the first result. Cached query results are keyed by normalized
query, filters, active catalogue version, and session feedback revision.

## 4. Score components

All component scores are transformed to the range 0–1 within a comparable
candidate set. Raw model similarity is never displayed as a user-facing
percentage.

| Component | Meaning | Initial base weight |
| --- | --- | --- |
| `semantic` | embedding relevance of request and enriched film document | 0.52 |
| `lexical` | FTS/BM25-style relevance for exact terms and names | 0.25 |
| `quality` | confidence-adjusted TMDB/MovieLens aggregate signal | 0.16 |
| `popularity` | small confidence/popularity tie-breaker | 0.07 |

The initial base score is:

```text
base = 0.52 × semantic + 0.25 × lexical
     + 0.16 × quality  + 0.07 × popularity
```

Unavailable components are removed and the remaining weights are normalized;
they are never treated as zero merely because a source field is missing.

### Quality

Quality uses a Bayesian-adjusted rating rather than a raw average, so a film
with a handful of perfect votes does not automatically outrank a well-regarded
film with many votes. TMDB and MovieLens aggregates are normalized separately,
combined only when both are present, and versioned with the catalogue.

### Semantic and lexical balance

Semantic retrieval understands requests such as `quietly unsettling` or
`found family`, while lexical retrieval protects exact intent such as an actor,
title, country, provider, or uncommon phrase. This is why neither is replaced
by Gemini or TF-IDF alone.

## 5. Session-only feedback

Feedback starts influencing rank only after at least two meaningful actions;
one accidental click should not reshape a visit.

- **Like:** boosts films close to the liked film's embedding and shared tags.
- **Not interested:** applies a bounded negative similarity signal; it does not
  hide an entire genre unless the visitor explicitly filters it out.
- **Watched:** hides the film by default for the current session, with a visible
  `Show watched` override.
- **Undo:** reverses the latest action and increments the feedback revision.

After the threshold, a session preference score is blended into the result:

```text
rank_before_diversity = (1 - α) × base + α × session_preference
```

`α` starts at 0.15, grows only with consistent feedback, and is capped at 0.25.
The preference profile expires with the anonymous session and is never reused
by another visitor.

## 6. Similar-film mode

`More like this` provides an explicit seed. Its score starts with seed
similarity, while preserving any active filters:

```text
seed_score = 0.60 × seed_similarity + 0.25 × query_semantic
           + 0.10 × quality + 0.05 × popularity
```

If there is no concurrent text query, the query-semantic component is removed
and remaining weights are normalized. The seed title itself is never returned.

## 7. Diversity and final list construction

Sorting only by score produces repetitive lists. The final page is built with a
maximal-marginal-relevance-style pass:

1. Select the highest eligible ranked title.
2. For each next position, prefer a high-scoring title that is not near-duplicate
   in franchise, director, principal cast, or embedding space.
3. Keep a title when a diversity penalty would remove a clearly superior exact
   match; diversity must not override explicit intent.
4. Return 20 results, or fewer when hard filters make that necessary.

The first positions remain relevance-led. Controlled exploration is restricted
to non-search collection rows, especially `Hidden gems`; it is not injected
into a precise visitor search.

## 8. Explanations

Each card shows one concise, factual explanation selected from stored signals.
Examples:

- `Matches your request for Korean crime thrillers from the 2010s.`
- `Strong match for thoughtful science fiction; 98 minutes long.`
- `Available on Netflix in Spain.`
- `Similar in theme and tone to Arrival.`

An explanation may mention session feedback only in generic form, such as
`Similar to films you liked in this session`; it never exposes a hidden score or
pretends to know a visitor's identity. Every explanation is generated from a
rule template tied to the filter, metadata, or retrieval feature that caused
it.

## 9. LLM interpretation boundary

Gemini returns a strictly validated object with:

- hard include/exclude filters;
- soft concepts to retain in `query_text`;
- confidence per parsed filter;
- a short optional human-readable interpretation.

Low-confidence parsed filters are shown as suggestions, not applied invisibly.
Malformed, unsafe, or unavailable responses fall back to lexical and semantic
retrieval of the original query. The application never sends the whole
catalogue, ranking instructions, or result candidates to Gemini.

## 10. Evaluation and tuning

The benchmark from `UX_AND_ACCEPTANCE_SPEC.md` is expanded before tuning.
Each test case records:

- explicit constraints and exclusions;
- acceptable and undesirable films;
- whether semantic understanding, exact matching, or provider data is central;
- expected diversity properties.

### Required checks

- Every displayed benchmark result complies with hard filters.
- At least one accepted title occurs in the top 10 for at least 80% of cases.
- Queries for a named title/person remain robust when semantic score is weak.
- Short, vague, and contradictory requests produce understandable states rather
  than confident nonsense.
- A session's feedback affects only that session and disappears after expiry.
- Explanations can be traced to a score component or source field.

Weights are adjusted only by comparing versioned benchmark results. Any change
must record the old and new score configuration, query set, and observed trade-
offs; changing weights by intuition alone is not a release process.

## 11. Safety and graceful degradation

- Adult-content policy is applied during eligibility and cannot be bypassed by
  text.
- Provider data is stale-prone: it remains a hard filter only for the most
  recent published catalogue; otherwise the UI offers to remove it.
- Vector-search, FTS, Gemini, and provider-data failures degrade independently.
  A failure in one source does not empty the site if another valid source can
  produce compliant results.
- Search requests are rate-limited behind the shared password to protect free
  quotas. Responses never reveal API keys, raw third-party payloads, or hidden
  ranking configuration.

## 12. Phase 2 completion criteria

The algorithmic phase is ready when it can, on a fixed catalogue release:

1. retrieve, filter, rank, diversify, and explain the benchmark results;
2. obey every hard constraint under normal and degraded conditions;
3. demonstrate the agreed usefulness target and no evident franchise repetition;
4. apply feedback only within its active anonymous session; and
5. reproduce a result order from its recorded catalogue, ranking, and feedback
   versions.
