# Movie Finder — UX and Acceptance Specification

## 1. Experience principles

1. **Start with intent.** A visitor can begin with one plain-English sentence;
   filters are helpful controls, not a required form.
2. **Stay explainable.** Every recommendation shows concise factual reasons for
   appearing in the list.
3. **Never hide constraints.** Active filters are visible, removable, and apply
   consistently to every result.
4. **Be useful before personalisation.** The first search works well without an
   account, rating history, or previous visit.
5. **Make discovery feel cinematic, not cluttered.** Artwork leads; controls
   remain accessible and calm.

## 2. Primary user flows

### A. Enter the private site

1. Visitor opens the shared URL.
2. The access screen asks for the shared password.
3. A successful entry creates a secure anonymous session and opens Home.
4. An incorrect password gives a neutral error without revealing whether the
   site or password is valid.

**Acceptance:** an unauthenticated visitor cannot access catalogue or search
endpoints; a successful session survives normal navigation but expires after a
defined inactivity period.

### B. Search in natural language

1. On Home, the visitor enters a request such as `A smart, short sci-fi film
   without horror`.
2. The app shows the interpreted criteria as editable chips: `Sci-Fi`,
   `Runtime under 100 min`, `Exclude Horror`.
3. The visitor can remove or add filters before searching again.
4. Results display in ranked order and explain the main matching factors.

**Acceptance:** the app never presents an LLM interpretation as an uneditable
fact; if interpretation fails or hits a quota, it searches the original words
and clearly says that advanced interpretation is temporarily unavailable.

### C. Search with controls only

1. The visitor opens Filters without entering text.
2. They set values, for example `Comedy`, `1990–2009`, `under 120 min`, and
   `Netflix`.
3. Results apply all selected constraints and show the active-count badge.

**Acceptance:** every returned film satisfies all hard filters; clearing filters
returns the visitor to an unfiltered Explore state.

### D. Explore without a request

1. The visitor browses a Home collection.
2. Selecting a poster opens Film Details.
3. Selecting `More like this` starts a search seeded by the selected film.

**Acceptance:** collections have a visible rationale (for example, recent
popularity or a high rating with low vote count) and never claim personalisation.

### E. Use feedback during a session

1. The visitor marks a film as liked, not interested, or watched.
2. The current and following result lists change subtly to favour or avoid
   related titles.
3. The visitor can undo the most recent feedback.

**Acceptance:** feedback is scoped to one anonymous session, is not visible to
other visitors, and is deleted when the session expires.

## 3. Screen requirements

### Home / Explore

- Full-width search prompt: `What would you like to watch?`
- Example prompts below the input.
- Quick chips: genre, mood, runtime, decade, language, and `Available in Spain`.
- Four collection rows: Trending, Top rated, Hidden gems, New releases.
- A persistent `Filters` trigger with active-filter count.

### Search Results

- Query summary and interpreted criteria at the top.
- Sort options: `Best match` (default), `Rating`, `Popularity`, `Newest`, and
  `Runtime`.
- Responsive poster grid with progressive loading.
- Explicit empty state with suggested ways to relax filters.
- A result never shows a provider unless availability is known for Spain.

### Film Card

Required information:

- Poster; title; release year; original-language badge.
- Genre labels; runtime; TMDB rating and vote count.
- Short synopsis.
- Spanish provider badges, when known, split by subscription, free/ad-supported,
  rent, and buy.
- One `Why this matches` line using factual signals only.
- Like, not interested, watched, and open-details actions.

### Film Details

- Back navigation that preserves the search state.
- Artwork, synopsis, runtime, release date, countries, original language,
  genres, ratings, director, and main cast.
- Keywords and similar titles.
- Provider availability in Spain with a timestamp or `last updated` label.
- External trailer/source links; no embedded third-party player in the MVP.

### Filters

Hard-filter groups:

| Group | MVP controls |
| --- | --- |
| Discovery | genres include/exclude, keywords, people when supported |
| Time | release-year range, runtime range |
| Quality | minimum rating, minimum vote count, popularity band |
| Origin | original language, production country |
| Availability | Spain-only provider, subscription/free/rent/buy |
| Safety | age certification when TMDB data is present |

Filters are applied with explicit AND/OR behaviour described in the control.
Genre inclusion uses OR by default; exclusions are always strict.

## 4. Visual system

- Near-black charcoal base; no pure-white large surfaces.
- Warm gold/amber for primary actions and focus states; muted red only for
  destructive or exclusion actions.
- Poster-first cards with a restrained elevation effect on hover.
- Sans-serif interface type with an expressive but readable display face for
  featured collection headings.
- Keyboard focus, contrast, text scaling, and reduced motion are required—not
  visual polish deferred to later.

## 5. Recommendation quality benchmark

Before implementation, maintain a hand-reviewed benchmark of at least 30
requests. Each has required constraints, optional preferences, exclusions, and
several accepted films; it is a test harness, not a claim of one objective
"correct" list.

Initial representative requests:

| Request | Non-negotiable check |
| --- | --- |
| `A clever, short sci-fi film without horror` | Sci-Fi; runtime limit; no Horror |
| `A Korean crime thriller from the last decade` | South Korea, Crime/Thriller, year range |
| `A beautiful animated film for adults` | Animation must rank; not limited to children |
| `A light comedy available on Netflix in Spain` | Comedy plus current ES Netflix availability |
| `A tense courtroom drama with great acting` | Drama; semantic cues should dominate exact words |
| `Something like Arrival, but less sad` | Similarity seed; avoid a melancholy-heavy rank |

### Quality gates

- **Constraint precision:** 100% of the first 20 results comply with all hard
  filters in every benchmark query.
- **Retrieval usefulness:** at least one human-accepted title appears in the
  top 10 for at least 80% of benchmark requests.
- **Explanation integrity:** every explanation maps to stored metadata or an
  observed retrieval/ranking signal.
- **Diversity:** the first 10 results do not contain avoidable near-duplicates
  from the same franchise, director, or cast cluster.
- **Performance:** cached exploration and filtered search feel responsive on a
  typical mobile connection; exact timing targets will be set after a small
  deployed catalogue is measured.

## 6. Failure and privacy behaviour

- Gemini is optional per query. A quota or network error falls back to lexical
  and semantic retrieval without breaking the page.
- A concise privacy notice says that natural-language searches are sent to
  Google Gemini when used.
- Password, API credentials, and TMDB tokens are server-side secrets only.
- No analytics or persistent behavioural tracking are part of the MVP.
- Provider availability is labelled as information from the latest catalogue
  refresh and may change.

## 7. Decisions locked by this specification

- English UI and primary query language; global film catalogue; Spain as the
  provider-availability region.
- Dark cinematic design.
- Shared password, anonymous temporary sessions, and session-only feedback.
- Provider availability is both an optional filter and film-detail information.
- Natural language is parsed by Gemini; it is not the source of recommendations.
- External links rather than embedded trailer playback.
