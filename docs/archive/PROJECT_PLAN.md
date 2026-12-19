# Movie Finder — Project Plan

## 1. Product vision

A private, shared web application for discovering films from around the world.
Visitors can describe what they want to watch in natural language or use visual
filters. The app returns real, explainable recommendations and shows where a
film is available in Spain.

The interface language and primary search language are English. The catalogue
is global: films are not restricted by country or original language.

## 2. MVP scope

### Included

- Password-protected, private shared website.
- Anonymous, isolated, temporary browser sessions; no accounts or persistent
  taste profiles.
- Natural-language film discovery using Google Gemini's free tier to parse a
  request into validated structured criteria.
- Visual filters: genre, release year/decade, runtime, rating, popularity,
  original language, production country, availability type, and streaming
  provider.
- Home-page exploration collections: Trending, Top rated, Hidden gems, and
  New releases.
- Hybrid retrieval: hard filters, semantic retrieval, lexical retrieval, and
  ranking by relevance, quality, popularity, and diversity.
- Film detail pages with metadata, cast and crew, synopsis, ratings, keywords,
  similar titles, and availability in Spain.
- Session-only feedback: like, not interested, and watched. It refines the
  current session and expires with it.
- Clear explanation of why each result matches the request.

### Not included in the MVP

- User accounts, permanent watchlists, or cross-user recommendations.
- TV series or other non-film media.
- Training a recommendation or language model.
- A knowledge graph.
- A paid hosting, database, model, or custom-domain service.

## 3. Experience design

The visual direction is dark and cinematic: charcoal backgrounds, large poster
artwork, warm accent colours, restrained motion, and high-contrast readable
text. The product should feel like a focused film companion, not a dashboard.

### Primary screens

1. **Private access** — shared password, secure cookie, and no user profile.
2. **Home / Explore** — natural-language prompt, quick filters, curated
   collections, and example searches.
3. **Search results** — poster grid with essential facts, availability badges,
   match explanations, and session feedback actions.
4. **Filters** — a responsive filter drawer that complements, rather than
   replaces, text search.
5. **Film details** — full metadata, synopsis, people, providers in Spain,
   similar films, and external trailer/source links when available.

## 4. Data and recommendation design

### Sources

- **TMDB** is the main catalogue source for film metadata, translated content,
  artwork, people, keywords, ratings, and watch providers.
- **MovieLens** complements TMDB with aggregate rating and tag signals.

The catalogue is built and versioned locally, then published to the cloud. It
is not rebuilt while a visitor searches. Updates run manually from a local
machine when desired.

### Retrieval pipeline

1. Gemini turns a natural-language request into a small validated filter
   object; it does not select or invent films.
2. Mandatory visual and interpreted filters remove ineligible films.
3. Semantic retrieval finds films whose enriched descriptions match the
   request.
4. Lexical retrieval preserves exact terms, names, titles, and phrases.
5. A deterministic ranker combines the two signals with quality, popularity,
   availability, and diversity.
6. Session feedback adjusts the rank for the current visitor only.

Embeddings are generated offline with a compact multilingual model and stored
for approximately 10,000 curated films in the initial catalogue. A graph is
explicitly deferred; relational metadata plus vector search is simpler and
better aligned with the MVP.

## 5. Zero-cost cloud architecture

```text
TMDB + MovieLens
       ↓
Local ingestion, cleaning, embedding, and catalogue publishing
       ↓
Cloudflare Pages + Workers
  ├── D1: catalogue metadata, filters, and anonymous sessions
  ├── Vectorize: semantic-search embeddings
  └── R2: catalogue exports and auxiliary assets
       ↓
Google Gemini: query-to-filter interpretation only
```

- Cloudflare's free tiers host the site and server-side API.
- The implementation is TypeScript-first so it can run within Workers; there
  is no separately hosted Python API.
- The Gemini key stays server-side. Queries are rate-limited and only sent when
  natural-language interpretation is used.
- The site states that free-tier Gemini processing sends natural-language
  searches to Google. No profiles or permanent behavioural data are stored.
- The free architecture has quotas and no service-level guarantee; it targets a
  small, private group. A free Cloudflare subdomain is used initially.

## 6. Delivery phases and acceptance criteria

### Phase 0 — Specification and UX

Define data fields, filter behaviour, ranking rules, design tokens, screen
flows, and a benchmark set of real search prompts.

**Done when:** every MVP capability has an acceptance criterion and the
interface flows are agreed.

### Phase 1 — Data foundation

Build reproducible ingestion, cleaning, deduplication, validation, and a
versioned catalogue publication step.

**Done when:** a representative global catalogue is queryable with complete
core metadata and provider information for Spain.

### Phase 2 — Search and ranking

Implement filters, lexical search, offline embeddings, vector retrieval,
hybrid ranking, explanations, and benchmark evaluation.

**Done when:** the expected films consistently appear in the top results for
the agreed test prompts, and invalid filters never leak into results.

### Phase 3 — Private web experience

Build Cloudflare deployment, password gate, temporary sessions, Explore,
results, details, filters, and cinematic visual system.

**Done when:** several people can use the deployed site independently without
accounts and with responsive, readable results.

### Phase 4 — Natural language and feedback

Integrate Gemini with strict schema validation, graceful fallback, rate limits,
and session-only feedback re-ranking.

**Done when:** free-form English requests work end-to-end, malformed model
responses do not break searches, and feedback affects only its own session.

### Phase 5 — Release readiness

Test accessibility, security, mobile layouts, quota behaviour, data refresh,
and failure states.

**Done when:** the app is usable on phone and desktop, secrets are protected,
and all third-party failures have an understandable fallback message.

## 7. Open decisions for Phase 0

- Exact fields and sorting options visible in the results cards.
- Whether trailers open externally or play in an embedded provider.
- Catalogue selection rule for the first 10,000 films.
- Benchmark queries and what counts as a successful recommendation.
- Shared-password rotation procedure.
