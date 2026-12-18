# Architecture

Sath-Chakra is a modular monolith: one Python codebase runs as three processes (API, worker, scheduler), next to a separate Next.js frontend. There are no microservices; modules talk through typed service interfaces so they could be split later.

```mermaid
flowchart LR
  U[User's browser] --> FE[Next.js frontend]
  FE -->|JWT| API[FastAPI API]
  API --> DB[(PostgreSQL, row-level security)]
  API -->|enqueue job| Q[(Redis queue)]
  S[Scheduler] -->|ticks, sweeps| Q
  Q --> W[Worker]
  W --> DB
  W --> LLM[Model gateway]
  W --> R[Card renderer]
  W --> ST[(Private storage)]
  W --> EM[Email]
  W --> TG[Telegram bot]
```

## The request rule

No model call, browser render, email or Telegram send happens inside an HTTP request. The API validates the request, checks consent, quota and budget, enqueues a job and answers `202` with a job ID. The browser follows progress by server-sent events or polling; if the queue is deep, the reading arrives by email.

## The reading pipeline

A graph of steps runs in the worker:

1. **Facts**: the user's lagna is combined with a static, versioned table of 2027 transits to produce plain facts ("Saturn transits your 7th house until ...").
2. **Writers**: analysis of the eight life areas, the year plan, and the persona (archetype).
3. **Decomposer**: the plan as a typed tree: year themes, four quarters, month 1 in detail, week 1 as dated tasks.
4. **Critic**: rule checks and grounding checks. Anything that makes a forbidden claim, or disagrees with the supplied facts, is rejected and regenerated or replaced with a safe fallback.

Graph state is checkpointed in the database, so a crashed run resumes instead of starting again.

## Data and privacy

- Every table with user data has an owner column, and every query filters by it; each endpoint has a test for cross-user access.
- Row-level security is on, with least-privilege database logins for the API, the worker and migrations.
- Direct identifiers are stripped before any prompt is built; the first name is inserted at render time.
- No user data is ever written to the local filesystem or to git.
- Consent (policy version and time) is stored before profile data. Export and delete are self-service.

## Cards

A card is an HTML template rendered to PNG by a headless browser in the worker: owner-approved hero art (twelve archetypes in six art styles), the archetype title, the user's first name and a tagline. The renderer blocks all network access and fails a render if any text overflows instead of clipping it.

## Cost and abuse controls

Per-user quotas, a global daily model budget with a kill switch, rate limits per IP, a bot check before email sign-in codes, and a hold-and-release path so readings wait rather than fail when the budget is reached.

## Environments

Local (Docker Compose), staging (deployed on every merge) and production (deployed from a tagged release). Before launch, production runs in a registration-only mode: the product routes are not mounted at all.
