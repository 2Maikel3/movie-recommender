# Movie Finder — Deployment and Security Plan

## 1. Operating model

The application is a small, private shared service on Cloudflare's free tier.
It is designed for a trusted group, not for public high-traffic or adversarial
use. No component depends on the owner's computer remaining switched on.

```text
Visitor over HTTPS
       ↓
Cloudflare Pages / Worker
  ├── access gate and signed anonymous session
  ├── same-origin application API
  ├── D1, Vectorize, R2 bindings
  └── server-to-server Gemini request
```

The public route only exposes the access experience, static application shell,
and a minimal health response. Catalogue, search, feedback, and Gemini routes
all require an active session.

## 2. Environments and release path

| Environment | Purpose | Data / secrets |
| --- | --- | --- |
| Local | data build, unit tests, UI development | local fixtures and `.dev.vars`, never committed |
| Preview | visual and endpoint checks per change | synthetic or small non-production dataset; no production secrets |
| Production | shared private site | active catalogue and Cloudflare Worker secrets |

### Production release sequence

1. Run tests and build the static application locally.
2. Deploy a preview and verify the access flow, mobile view, empty states, and
   no-secret build output.
3. Publish a validated catalogue release following the data refresh plan.
4. Deploy the Worker and static assets using a tagged release.
5. Perform authenticated smoke tests: access, a filtered search, a natural-
   language request, provider labels, feedback, and logout.
6. Record deployment ID, Git commit, catalogue version, model versions, and
   secrets *names* (never values) in the release manifest.

The initial process is manual from the owner workstation. Continuous deployment
is deferred until it can be added without exposing deployment credentials.

## 3. Shared-password access gate

The shared password is an entry control, not a user identity system.

- The password itself is never stored. Production holds a salted, deliberately
  slow PBKDF2-derived verifier as a Worker secret.
- The Worker derives and compares the submitted value using Web Crypto and a
  timing-safe comparison. It never logs the request body, verifier, or error
  details.
- On success, the Worker generates a high-entropy opaque session value. Only a
  hash of that value is stored in D1.
- The browser receives the token only in an `HttpOnly`, `Secure`, `SameSite=Strict`
  cookie with a narrow path and explicit expiry.
- Login regenerates a session; logout deletes it server-side and clears the
  cookie. Session expiry also clears temporary feedback.
- Password rotation replaces the verifier secret and increments an auth-version
  secret, invalidating every existing session. The owner communicates the new
  password out of band.

### Abuse limits

- Login attempts are limited by a rotating, salted hash of the requester IP and
  a short time window. The raw IP is not written to D1 or logs.
- Search and Gemini calls are limited per active session and by a small global
  circuit breaker to protect free quotas.
- Repeated failures receive a generic `try again later` response; the system
  does not disclose whether a password, session, quota, or internal dependency
  caused the rejection.
- Limits are conservative configuration values tested in Preview, not security
  theatre. Cloudflare edge protections remain an additional layer.

## 4. Secrets and third-party access

The following are Worker secrets, never client configuration:

- `GEMINI_API_KEY`
- `TMDB_API_TOKEN` (used only by the local refresh workflow if not needed in
  production; otherwise isolated to the relevant Worker)
- password verifier, salt, and auth version
- session-signing and IP-hash pepper keys
- Cloudflare deployment credentials, kept only on the owner workstation or a
  future protected CI secret store

Local values live in `.dev.vars` or an ignored equivalent; repository history,
frontend bundles, R2, D1, Vectorize metadata, and logs must contain none.
Deployment validates the required secret *names* before promotion.

## 5. Application security controls

- HTTPS only; no HTTP fallback.
- Same-origin API only, with restrictive CORS and an allow-list Content Security
  Policy. External image, trailer, TMDB, and Gemini connections are explicitly
  scoped rather than permitted globally.
- State-changing requests verify method, origin, active session, and a
  per-session CSRF token.
- All input is schema-validated and parameterized before D1/FTS use. No raw SQL,
  provider URL, filter expression, or prompt fragment can become executable
  query syntax.
- Output is encoded by the UI framework; source descriptions are treated as
  untrusted text, never injected HTML.
- The shared password is distinct from the Cloudflare, TMDB, and Google account
  passwords. The Cloudflare account uses MFA and recovery codes stored safely.
- Dependency versions are pinned and reviewed before deployment.

## 6. Privacy and logging

- There are no accounts, analytics SDKs, persistent identifiers, or behavioural
  profiles.
- Session feedback and rate-limit state expire automatically.
- Gemini receives only the natural-language query needed to interpret it, not
  an IP address, session ID, password, catalogue, or feedback history.
- Logs store only a timestamp, route category, status class, bounded latency,
  catalogue version, and anonymous error code. They never record search text,
  credentials, cookies, external payloads, or raw IP addresses.
- Cloudflare free log retention is short; logs are sampled and used for diagnosis
  rather than long-term product analytics.

The access page and search UI state plainly that natural-language queries are
processed by Google Gemini and that provider information is refreshed
periodically.

## 7. Quota and failure controls

| Dependency | Expected failure | User-visible behaviour |
| --- | --- | --- |
| Gemini free quota/network | query interpretation unavailable | search original text plus filters; show a concise notice |
| Vectorize | semantic candidates unavailable | use FTS plus filters and quality ranking |
| D1 | catalogue/session unavailable | unavailable screen; do not fall back to unfiltered remote TMDB |
| TMDB during refresh | source update incomplete | keep existing catalogue live |
| Cloudflare free request/storage limit | capacity limit reached | stop nonessential writes, preserve reads where possible, notify owner |

The Worker has a small timeout budget and performs no embedding generation or
full-catalogue scans in a request. A global `maintenance` flag can temporarily
disable login/search while a catalogue repair is in progress.

## 8. Catalogue deployment and rollback constraint

The production Vectorize free tier cannot retain two full 10,000-film,
384-dimension indexes simultaneously. Therefore:

- Preview uses a small representative index, not a duplicate of production.
- Every production catalogue release is fully validated before vector upload.
- R2 and the owner workstation retain normalized manifests and prior vector
  payloads.
- A rollback re-upserts the previous vector payload and switches the active D1
  manifest after validation. It is a controlled recovery operation, not an
  instant blue/green switch.

This constraint is accepted for a zero-cost private MVP and must be revisited
before expanding the catalogue or user base.

## 9. Operations checklist

### Before first deployment

- Enable MFA on Cloudflare, Google/Gemini, and TMDB accounts.
- Set every production secret through Cloudflare's encrypted secret mechanism.
- Confirm `.dev.vars*` and all generated data are ignored by Git.
- Test password rotation, logout, expiry, rate limit, and all degraded search
  paths in Preview.
- Confirm TMDB attribution, provider display requirements, and MovieLens use
  terms in the rendered UI/release documentation.

### Monthly maintenance

- Refresh and validate the catalogue.
- Inspect free-tier request, D1, Vectorize, R2, Gemini, and error usage.
- Review only privacy-safe sampled errors.
- Apply dependency security updates and rotate the shared password if needed.
- Verify that a release artifact can restore the active catalogue.

## 10. Completion criteria

The deployment/security plan is ready for implementation when:

1. an unauthenticated request cannot read catalogue data or invoke Gemini;
2. no secret is present in source, client output, data exports, or logs;
3. a shared-password session, logout, expiry, and rotation work predictably;
4. quota and provider failures follow their documented degraded path;
5. production releases record enough version information to diagnose or recover
   them; and
6. all controls fit within the free-tier operating model.
