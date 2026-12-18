<p align="center"><img src="images/cover.jpg" alt="Sath-Chakra: plan your 2027 before it starts" width="100%"></p>

<h1 align="center">Sath-Chakra</h1>

<p align="center"><b>Plan your 2027 before it starts.</b><br>
A free, Sinhala-first year-planning app for Sri Lanka. Opens 1 January 2027.</p>

<p align="center">
<a href="https://sathchakra.com">sathchakra.com</a> ·
<a href="https://www.facebook.com/profile.php?id=61597617660936">Facebook</a> ·
<a href="https://www.tiktok.com/@sathchakra">TikTok @sathchakra</a> ·
hello@sathchakra.com
</p>

<p align="center">
<img src="https://img.shields.io/badge/Python-3.12-30363d" alt="Python 3.12">
<img src="https://img.shields.io/badge/FastAPI-30363d" alt="FastAPI">
<img src="https://img.shields.io/badge/LangGraph-30363d" alt="LangGraph">
<img src="https://img.shields.io/badge/PostgreSQL-30363d" alt="PostgreSQL">
<img src="https://img.shields.io/badge/Redis-30363d" alt="Redis">
<img src="https://img.shields.io/badge/Next.js-30363d" alt="Next.js">
<img src="https://img.shields.io/badge/TypeScript-30363d" alt="TypeScript">
<img src="https://img.shields.io/badge/Playwright-30363d" alt="Playwright">
<img src="https://img.shields.io/badge/OpenTelemetry-30363d" alt="OpenTelemetry">
<img src="https://img.shields.io/badge/Docker-30363d" alt="Docker">
<img src="https://img.shields.io/badge/Launch-1%20Jan%202027-b7791f" alt="Launch 1 January 2027">
</p>

| For users | For engineers |
|---|---|
| Rate eight areas of your life and add your lagna (rising sign). Get a 2027 reading, a week-by-week plan and your own archetype card. A weekly coach keeps the plan realistic, by email, Telegram and calendar. | A production AI system designed, built and operated by one person working with AI coding agents: agent graphs, a job queue, evaluation tooling, an image pipeline, full observability, and a separate team of marketing agents. |

![Six of the card art styles](images/card-art-styles.jpg)

> The source code is private. This repository is the public overview, with selected decision records and code samples.

## Contents

- [The engineering problem](#the-engineering-problem)
- [System map](#system-map)
- [Services and tools](#services-and-tools)
- [The reading agent](#the-reading-agent)
- [The coach agent](#the-coach-agent)
- [Cards and the image pipeline](#cards-and-the-image-pipeline)
- [Channels: email, Telegram, calendar](#channels-email-telegram-calendar)
- [Observability and operations](#observability-and-operations)
- [Quality: tests and evaluation](#quality-tests-and-evaluation)
- [Privacy and security](#privacy-and-security)
- [Cost control](#cost-control)
- [Delivery](#delivery)
- [Marketing agents](#marketing-agents)
- [How it is developed](#how-it-is-developed)
- [What is in this repository](#what-is-in-this-repository)

## The engineering problem

Give a free consumer product an AI feature that is:

- **Safe**: no claims about illness, death, or guaranteed money or relationship outcomes.
- **Grounded**: the model never computes or invents astrology; it writes about facts it is given.
- **Private**: no name, email or other direct identifier ever reaches a model.
- **Affordable**: cost per user is bounded by design, because nobody pays.
- **Sinhala first**: with English and Tamil behind the same translation keys.

## System map

```mermaid
flowchart LR
  U[Browser<br>Next.js, 3 languages] --> API[API<br>FastAPI]
  TG[Telegram] --> API
  API -->|enqueue, return job id| Q[(Redis queue)]
  Q --> W[Worker]
  S[Scheduler] --> Q
  W --> RG[Reading graph<br>LangGraph]
  W --> CG[Coach graph<br>LangGraph]
  W --> CR[Card renderer<br>headless browser]
  W --> OUT[Email outbox<br>Telegram sender]
  RG --> GW[LLM gateway<br>schemas, caps, ledger]
  CG --> GW
  API --> DB[(PostgreSQL<br>row-level security)]
  W --> DB
  W --> ST[(Private file storage)]
  API -.-> OBS[OpenTelemetry]
  W -.-> OBS
  S -.-> OBS
  OBS --> GF[Grafana dashboards<br>and alerts]
  GF --> AL[Owner alerts<br>on Telegram]
  GW -.-> LS[LangSmith traces]
```

Three processes share one codebase: **API**, **worker** and **scheduler**. It is a modular monolith on purpose: modules talk through typed service interfaces, so any of them can be split out later. No model call, browser rendering or email send ever happens inside a web request; the API enqueues a job and returns a job id, and the browser follows progress over a live status stream.

## Services and tools

| Area | What is used | For |
|---|---|---|
| Frontend | Next.js (App Router), React, TypeScript, Tailwind, hosted on Vercel | The app, the landing page, the admin dashboards; Sinhala, English, Tamil |
| API | FastAPI, Pydantic, SQLAlchemy 2 | Stateless HTTP API with a generated TypeScript client |
| Jobs | Redis with Dramatiq; a scheduler process | Readings, coach runs, card rendering, email, sweeps, digests |
| Agents | LangGraph with database checkpointing | The reading graph and the coach graph; a crashed run resumes |
| Models | Gemini and Anthropic adapters behind one gateway | Structured output only, token and cost caps, a spend ledger |
| Database | PostgreSQL on Supabase, Alembic migrations | Row-level security, least-privilege logins per process |
| Sign-in | Supabase Auth: Google or an email code; Cloudflare Turnstile | No passwords; a bot check before any code is sent |
| Files | Private storage buckets, short-lived signed links | Card images and the approved art library |
| Cards | Playwright (headless Chromium) | HTML templates rendered to PNG with real Sinhala fonts |
| Image generation | fal.ai behind a provider interface | The card art library, generated offline and reviewed |
| Email | Resend behind an outbox table | Sign-in codes, reading-ready, weekly digest, with suppression and unsubscribe |
| Messaging | Telegram Bot API (two bots) | A user companion bot; a separate owner alerts bot |
| Calendar | ICS feed | Plan tasks in Google, Apple and Outlook calendars |
| Tracing and metrics | OpenTelemetry to Grafana Cloud | Dashboards for API, queue, models and releases; alert rules |
| Model tracing | LangSmith | Sampled, redacted traces of reading and coach runs |
| Hosting | Railway (API, worker, scheduler, Redis), Vercel, Supabase | Separate staging and production environments |
| CI/CD | GitHub Actions, Docker | Ten workflows: tests, deploy, evals, load test, release gate and more |
| Load testing | k6 | Nominal, spike and coach scenarios |
| Marketing | A team of AI agents on Paperclip, publishing through Buffer | Drafts of posts and short videos for Facebook and TikTok |

## The reading agent

A reading is produced by a graph of steps in the worker, not by one prompt.

1. **Facts.** The user's lagna is combined with a static, versioned table of 2027 transits. The output is plain facts. The loader verifies a checksum and refuses an unreviewed table in production ([sample](samples/backend/astro/table.py), [tests](samples/backend/astro/test_table.py)).
2. **Writers.** Separate writer steps produce the analysis of the eight life areas, the year plan and the persona (one of twelve archetypes).
3. **Decomposer.** The plan becomes a typed tree: year themes, four quarters, the first month in detail, the first week as dated tasks.
4. **Critic.** Rule and lexicon checks for forbidden claims, plus grounding checks against the supplied facts. A failed section is regenerated or replaced with a safe static text.
5. **Consistency gates.** Deterministic checks (dates, counts, script ratio, cross-section agreement) run before any model-graded judge ([ADR-0028](docs/adr/0028-deterministic-consistency-before-judges.md)).
6. **Hold and release.** When the daily budget is reached, readings wait in a queue and are released later instead of failing.

Every model answer must parse into a Pydantic schema. Graph state is checkpointed in the database, and progress reaches the browser through a status channel ([ADR-0008](docs/adr/0008-graph-checkpointing-and-status-channel.md)).

## The coach agent

Each week a second graph reviews the user's check-ins and adapts the plan.

- **Deterministic first.** Progress and the mode (keep, shrink or re-plan the week) are computed in code from completion thresholds. The model writes the note and the tasks for a mode it did not choose.
- **Own critic.** Coach text passes the same safety screen; a failure produces a static message, never unsafe text.
- **Scheduling.** A weekly fan-out is idempotent per user and week, respects the budget and the kill switch, and survives scheduler restarts.
- **Month roll-over.** The last run of a month builds the next month from the year plan.
- **Typed memory (built, opt-in).** A small table of user-visible facts such as best weekday and preferred task size, derived in code, editable and deletable by the user.
- **Prompt optimisation (built, offline).** Tooling to improve the coach prompts against the evaluation set with hard spend caps, acceptance gates and a blinded comparison sheet.
- **Caching and batch (built, behind flags).** Provider prompt caching and batch calls, with a savings report that decides whether they stay on.

## Cards and the image pipeline

Each user gets a shareable card: one of twelve archetypes in one of six art styles.

- **Text is never drawn by an image model.** Image models cannot write Sinhala. The card is an HTML template; the worker renders it to PNG in three sizes with a real Sinhala font.
- **Legibility is measured.** At render time the worker samples the pixels behind each text block, computes the WCAG contrast ratio and strengthens the backdrop if it is too low.
- **An offline art pipeline** builds the library: versioned prompt templates with enum slots, then quality gates from cheapest to dearest (technical checks, text detection, duplicate detection, similarity to style anchors, an aesthetic score, then vision-model verdicts), then human review. Nothing unreviewed can appear on a card.
- **Provenance.** Output images carry content credentials marking them as AI-generated.
- **Spend ledger.** Every image call is recorded, with per-batch and monthly caps and its own kill switch.

## Channels: email, Telegram, calendar

- **Email** goes through an outbox table, so a send is retried safely and never duplicated. Suppression lists and one-click unsubscribe are built in.
- **Telegram companion bot.** Users link their account with a one-time code, then receive daily reminders and a weekly summary with done and skip buttons. Chat identifiers are encrypted at rest.
- **Calendar feed.** A private ICS link puts plan tasks into any calendar app, chosen over a calendar API to avoid broad account permissions ([ADR-0027](docs/adr/0027-ics-feed-before-google-calendar-api.md)).
- **Pre-launch registration.** A double opt-in waiting list with hashed tokens ([sample](samples/backend/prelaunch/tokens.py)), a capped launch-email job and automatic deletion after launch.

## Observability and operations

- **Structured JSON logs** with request and trace ids. Secrets, tokens and personal data are never logged.
- **OpenTelemetry** traces and metrics from all three processes. An allow-list exporter rebuilds every span before export: only listed attributes survive, and anything shaped like an email, token, address or id is dropped. Trace context follows a job across the queue.
- **Custom metrics**: model cost, tokens, calls and latency; readings finished; job duration; queue depth.
- **Grafana**: four dashboards (API, queue, models, releases) and alert rules kept as code in the repository.
- **Alerts on Telegram.** Grafana alerts and in-app alert rules reach the owner through a dedicated alerts bot, with a heartbeat for the scheduler.
- **LangSmith** receives sampled, redacted traces of reading and coach runs for debugging model behaviour.
- **Model quality metrics**: deterministic quality signals are recorded on every run and charted.
- **Admin dashboards**: owner-only pages for activity, spend, art review and the waiting list, behind two-factor sign-in, with an audit trail.
- **Ops digest**: a scheduled summary of the system's health for the owner.
- **Ops MCP server (built)**: a read-only tool server that lets an AI assistant answer operational questions from aggregated views, with no access to user rows and an audit entry per read.
- **Runbooks**: 19 written procedures, including deploy, launch day, kill-switch rehearsal and a database restore drill.

## Quality: tests and evaluation

- **Test pyramid**: unit tests with fakes, integration tests on a real PostgreSQL and Redis, end-to-end tests in a browser, and visual tests for cards. Requirement ids are cited in test docstrings.
- **Property-based tests** for parsers and date logic.
- **Cross-user access test** for every endpoint that touches user data.
- **Golden evaluation set** for model output, run offline in CI with no keys and no cost; a separate workflow runs it against real providers.
- **Model bake-off harness** for choosing a provider on quality, latency and cost.
- **Judge calibration design**: model-graded judges are trusted only after measured agreement with human labels, with identity binding and model-family independence ([ADR-0015](docs/adr/0015-judge-calibration.md)).
- **Rehearsal tests** walk a user through the first weeks of January with a controllable clock.
- **Accessibility and performance gates**: automated accessibility checks, Lighthouse budgets, reduced-motion support.
- **Strict static checks**: `mypy --strict`, ruff, eslint, `tsc`.

## Privacy and security

- Consent (policy version and time) is recorded before any profile data is stored. Export and delete are self-service.
- Income and expenses are stored as bands, never exact figures.
- Every user table has an owner column, every query filters by it, and row-level security backs that up in the database.
- Separate least-privilege database logins for the API, the worker and migrations.
- Direct identifiers are stripped before a prompt is built; the first name is inserted at render time.
- All user and retrieved content is treated as untrusted input to the model; output is validated before use.
- No user data on the local filesystem or in git.
- Rate limits, a bot check before sign-in codes, signed short-lived file links.
- Secret scanning and dependency audits run on every change; a written threat model is kept up to date.

## Cost control

- Per-user quotas for readings and card changes.
- A global daily model budget with a kill switch; work is held and released, not dropped.
- Token and cost caps on every call, recorded in a ledger per run.
- A budget alarm to the owner before the cap is reached.
- Separate caps and a kill switch for image generation.

## Delivery

- Docker images for API and worker; migrations run before the new code starts and are expand-only.
- Staging deploys on every merge; production is a tagged release.
- The pipeline on every pull request: lint, types, unit, integration, end-to-end, card rendering, API-client drift, secret scan, dependency audit, image builds.
- A release gate and a load test (k6) before launch.
- Production ran in a registration-only mode before launch, with the full app on staging.

## Marketing agents

Marketing runs on a second, separate agent system so it cannot touch the product.

- **Roles**: chief of staff, growth lead, content, video, community, outreach and analyst, each with written instructions and a shared playbook built from their own audience research.
- **One brand template** produces every post and video frame from approved card art.
- **Video with music**: short vertical videos assembled with generated music and normalised loudness.
- **Human approval**: agents save drafts; the owner approves before anything is scheduled.

![Social template](images/social-template.jpg)

## How it is developed

One person owns the product; the code is written with AI coding agents under a written rule set. Every feature starts as a specification with numbered requirements and testable acceptance criteria, then a plan, then failing tests, then code. Significant choices become decision records: 31 so far, alongside 10 specifications and 17 implementation plans. Independent agent sessions review changes before they are merged through pull requests.

More in [how we build](docs/how-we-build.md).

## What is in this repository

| Path | What it is |
|---|---|
| [docs/architecture.md](docs/architecture.md) | The system on one page |
| [docs/how-we-build.md](docs/how-we-build.md) | The working method |
| [ADR-0001](docs/adr/0001-architecture-and-stack.md) | Architecture and stack |
| [ADR-0003](docs/adr/0003-job-queue.md) | Job queue: a first choice overturned by a reproducible crash-recovery test |
| [ADR-0008](docs/adr/0008-graph-checkpointing-and-status-channel.md) | Graph checkpointing and the live status channel |
| [ADR-0015](docs/adr/0015-judge-calibration.md) | How model-graded judges earn trust |
| [ADR-0021](docs/adr/0021-eval-regression-in-ci.md) | Evaluation regressions in CI |
| [ADR-0027](docs/adr/0027-ics-feed-before-google-calendar-api.md) | Calendar feed before a calendar API |
| [ADR-0028](docs/adr/0028-deterministic-consistency-before-judges.md) | Deterministic checks before judges |
| [docs/specs/SPEC-000-template.md](docs/specs/SPEC-000-template.md) | The specification template |
| [samples/backend/astro/](samples/backend/astro) | The transit-table loader and its tests |
| [samples/backend/prelaunch/tokens.py](samples/backend/prelaunch/tokens.py) | Link tokens: only a hash is stored |

Samples import modules that are not published; they are for reading, not running.

## Status

- **December 2026**: registration page live; the first 50 confirmed registrations are in line for a printed year planner.
- **1 January 2027**: public launch.

© 2026 Sath-Chakra. All rights reserved. The text and images here are shared for information; they are not licensed for reuse.
