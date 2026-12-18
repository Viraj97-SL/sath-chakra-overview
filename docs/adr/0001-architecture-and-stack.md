# ADR-0001: Architecture and stack
- Status: Accepted (owner, 2026-11-28)
- Date: 2026-11-11
- Deciders: Viraj Bulugahapitiya (owner)
- Related: SPEC-001, ADR-0002, ADR-0003, docs/SYSTEM_DESIGN.md

## Context
- One developer working evenings. Launch is 1 January 2027, seven weeks away.
- The workload is spiky (New Year) and slow: a reading takes 5 or more LLM calls plus a headless Chromium render. The bottleneck is LLM rate limits and Chromium memory, not HTTP throughput.
- v1 ran all of this inside an HTTP request and timed out.
- The growth loop is card links shared on WhatsApp and Facebook. Their crawlers need server-rendered Open Graph tags; a Vite SPA cannot serve them per card.
- The owner already uses Supabase. The AI stack (LangGraph, LangSmith, the v1 prompts) is Python.
- Users are on mobile, and many will sign in from in-app browsers (WhatsApp, Facebook). Magic links often open in the wrong browser there.

## Options considered
### Option A: Modular monolith, three processes (api, worker, scheduler), Python backend, Next.js frontend, Supabase Auth
- Pros: One codebase, one deploy pipeline, shared typed service interfaces. LLM and browser work runs off the request path. The worker scales separately from the API. Modules can be split later along their interfaces.
- Cons: Two languages (Python, TypeScript). Two hosts (Railway, Vercel) plus Supabase.
- Cost: Railway usage for 3 services (low tens of USD a month at launch scale), Vercel Hobby or Pro, Supabase (ADR-0002).
- Risk: Low. These are well-known parts.

### Option B: Microservices (separate auth, reading, card, notification services)
- Pros: Independent scaling and deploys.
- Cons: Network contracts, distributed tracing and several pipelines for one person in seven weeks. Nothing here needs independent deploys yet.
- Risk: High schedule risk for no current benefit.

### Option C: Serverless TypeScript full stack (Next.js route handlers, Vercel functions, a hosted durable-workflow or queue service, Supabase)
- Pros: One language, no servers to run, scales to zero.
- Cons: Porting the Python prompts, LangGraph flow and evals to TypeScript costs a week we don't have. Headless Chromium in serverless functions runs into size and memory limits. Long multi-step LLM jobs need a durable-workflow product, which is a new dependency and a new lock-in.
- Risk: Medium to high (rewrite plus platform limits).

### Option D (frontend): Keep the Vite SPA
- Pros: Already exists.
- Cons: No per-card server-rendered OG tags, so share previews show a generic image. That breaks the growth loop. A separate prerender service would be needed.

### Option E (auth): Clerk or Auth.js instead of Supabase Auth
- Clerk: excellent DX and email codes, but an extra vendor and a paid tier above its free limits. Its user data lives outside our database region.
- Auth.js: free and flexible, but we would build OTP email delivery, rate limits and abuse controls ourselves.
- Supabase Auth: Google and email OTP built in, sits next to the database (ADR-0002), rate-limits OTP sends, supports CAPTCHA, issues standard JWTs the API can verify.

## Decision
We choose **Option A** with **Next.js (App Router, TypeScript, Tailwind) on Vercel** and **Supabase Auth (Google + 6-digit email OTP)**, because it keeps the Python AI code, takes all slow work off the request path and gives server-rendered share pages, with the fewest moving parts one person can run.

Concretely:
- Backend package `sath_chakra` with modules `auth`, `profiles`, `consents`, `assessments`, `astro`, `readings`, `plans`, `cards`, `notifications`, `admin`. Each exposes a `service.py` with typed functions. No module imports another module's ORM models.
- Entry points: `sath_chakra.api:app` (FastAPI, uvicorn), `sath_chakra.worker` (queue consumer, ADR-0003), `sath_chakra.scheduler` (enqueues digests, sweeps stuck jobs).
- The API never calls an LLM, browser or email provider. It enqueues a job and returns an ID.
- The worker runs one persistent Chromium with bounded concurrency (start at 2 pages per worker).
- The API verifies Supabase JWTs locally using the project's JWKS (asymmetric signing keys), with the legacy shared secret only if the project has not migrated. No network call per request.
- The frontend talks to Supabase only for auth. All data goes through the API.

## Consequences
- Positive: Clear path for load (scale workers), cost (one gateway with a budget) and correctness (typed boundaries). Share pages work for the growth loop.
- Negative / accepted trade-offs: Two languages and three hosts. The OpenAPI-to-TypeScript client must be generated and checked in CI to stop drift. Vercel and Railway regions must be chosen so API calls are not cross-continent (ADR-0002).
- Follow-ups and revisit triggers:
  - Revisit the worker split (separate card-render worker) if Chromium memory forces the reading worker to scale beyond 3 replicas.
  - Revisit the monolith if a second team member joins or one module needs a different deploy cadence.
  - The M5 coach graph reuses the worker and scheduler; no new process.
