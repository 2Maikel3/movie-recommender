# Movie Finder

Private shared web app for global film discovery, with natural-language search,
visual filters, and provider information for Spain.

## Current milestone

M0 is implemented: a React/Vite + Cloudflare Worker foundation, shared runtime
contracts, contract tests, safe local-secret configuration, and a separated
Python workspace for future offline catalogue tooling.

## Local commands

The workspace uses `pnpm` and Node 24 or later.

```powershell
pnpm install
pnpm run check
pnpm run dev
```

Copy `.dev.vars.example` to `.dev.vars` only when a later milestone requires
local secrets. Never commit the populated file.

## Planning documents

- `PROJECT_PLAN.md`
- `UX_AND_ACCEPTANCE_SPEC.md`
- `DATA_CONTRACT_AND_REFRESH_PLAN.md`
- `RANKING_AND_RECOMMENDATION_PLAN.md`
- `DEPLOYMENT_AND_SECURITY_PLAN.md`
- `IMPLEMENTATION_BACKLOG.md`

