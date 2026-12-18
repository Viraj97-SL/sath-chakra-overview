# ADR-0003: Job queue library
- Status: Accepted (2026-11-11, after the M0 spike): **Dramatiq**
- Date: 2026-11-11
- Deciders: Viraj Bulugahapitiya (owner)
- Related: SPEC-001 (FR-14, FR-17, FR-22, FR-40, NFR-2, NFR-7), ADR-0001

## Context
- Redis is the broker (SYSTEM_DESIGN §3). The question is which Python worker library sits on top.
- Jobs: reading graph (1 to 3 min, async LLM calls), card render (async Playwright with one persistent browser per worker), email send, export cleanup, weekly digest fan-out, stuck-job sweeper.
- The codebase is async (FastAPI, async SQLAlchemy, LangGraph async, async Playwright). Running it inside a sync worker means `asyncio.run` per task, which throws away a persistent browser and connection pool.
- Reliability: a worker killed mid-job must not lose the job (NFR-7). LangGraph checkpoints in Postgres mean a redelivered job can resume.
- We need queue depth and age for the "we will email you" decision (FR-17).
- One person maintains this. Fewer concepts and good failure defaults matter more than features.

Design principle regardless of library: **Postgres is the source of truth for job state; the queue is a delivery mechanism.** The `readings` row carries status, attempt count and heartbeat. The scheduler sweeps rows stuck in `running` with a stale heartbeat and re-enqueues or fails them. That makes broker-level message loss survivable and keeps the library swappable.

## Options considered
### Option A: Celery
- Pros: The most mature, biggest community, Flower UI, rich routing, beat scheduler, many tutorials.
- Cons: No native asyncio task support. Async code runs through `asyncio.run` per task or third-party shims, so the persistent Chromium and async DB pool don't fit naturally. Heavy configuration surface. Redis visibility-timeout semantics with long tasks need care (tasks redelivered while still running if the timeout is shorter than the task).
- Risk: Medium (async friction costs evenings).

### Option B: Taskiq
- Pros: Async-native: tasks are coroutines on one event loop, so one persistent browser and one DB pool per worker are natural. FastAPI-style dependency injection (`taskiq-fastapi`). Redis Streams broker supports acknowledgement, so un-acked messages survive a worker crash. Built-in scheduler. Small API.
- Cons: Smaller community and fewer maintainers (bus-factor risk). Fewer battle-tested production stories. Some features live in separate packages with their own release cadence. Must pick the right broker class (the list-based Redis broker has no acks).
- Risk: Medium (maturity), reduced by the Postgres-as-truth design.

### Option C: Dramatiq
- Pros: Simple, reliable defaults: messages are acked after processing, automatic retries with exponential backoff, time limits, a Redis broker that requeues messages from dead workers. Well regarded and stable for years.
- Cons: Actors are sync by default. Async actors work through its AsyncIO middleware (one event loop in a background thread), which is workable but less natural than Taskiq. No built-in scheduler (we have our own scheduler process anyway). Smaller ecosystem than Celery.
- Risk: Low to medium.

### Option D: arq
- Pros: Tiny, async-native, Redis-only, by the pydantic author.
- Cons: Maintenance has been in low-activity mode. Fewer reliability guarantees documented.
- Risk: Medium to high for a launch dependency.

## Decision
We choose **Taskiq with the Redis Streams broker**, provided the M0 spike passes. Otherwise we fall back to **Dramatiq with the AsyncIO middleware**.

Why: the worker's two expensive resources (persistent Chromium, async DB and HTTP pools) only work well with an async-native worker, and the Postgres-as-source-of-truth design limits the maturity risk.

M0 spike (2-hour timebox, results recorded in this ADR):
1. An async task holding a module-level Playwright browser renders 20 cards in a row without relaunching Chromium.
2. `kill -9` on the worker mid-task: the message is redelivered after restart (with Streams acks), **and** the sweeper path also recovers it.
3. Queue depth and oldest-message age can be read cheaply for FR-17.
4. Retries with backoff and a per-task timeout are configurable.

If any of 1 to 3 fails, switch to Dramatiq and run the same spike.

Versions are pinned at M0 and justified in PLAN-001.

## Consequences
- Positive: Natural async code in the worker. Crash recovery doesn't rest only on the library.
- Negative / accepted trade-offs: A younger library on the critical path. The sweeper, heartbeat column and idempotent graph nodes are code we own and must test (crash tests in M4).
- Follow-ups and revisit triggers:
  - Revisit if Taskiq has no release in 6 months or a reliability bug hits us twice.
  - Revisit if we need cross-language consumers or more than about 50 jobs per second (not expected).

## Spike results (2026-11-11, PLAN-001 T4)
Scripts: `backend/scripts/spikes/queue/` (`run_spike.py` for Taskiq, `dramatiq_spike.py`). Run on Windows and in Linux (`mcr.microsoft.com/playwright/python:v1.65.0-noble`, Redis 7). Versions: taskiq 0.13.0, taskiq-redis 1.2.4, dramatiq 2.2.1, playwright 1.65.0. The Linux results decide.

| Criterion | Taskiq + RedisStreamBroker | Dramatiq + RedisBroker + AsyncIO |
|---|---|---|
| 1. One persistent Chromium across 20 renders | PASS (1 process, 1 launch) | PASS (1 process, 1 launch) |
| 2. Hard kill (process-group SIGKILL) mid-job, no new traffic | **FAIL**: never redelivered | PASS: redelivered after 12.6 s |
| 2b. Same, after one new message arrives | Redelivered | n/a |
| 3. Queue depth read | 3 to 470 ms (XINFO GROUPS + XPENDING) | 2.2 ms |

Why Taskiq failed criterion 2:
- `RedisStreamBroker.listen()` runs `XAUTOCLAIM` only after `XREADGROUP` returns new messages. On a quiet queue a crashed job is never reclaimed. This was confirmed on both platforms.
- Reclaim is by idle time since delivery, not by worker liveness. So `idle_timeout` would have to exceed the longest job (about 10 min for a reading) or running jobs get executed twice, and crash recovery would then take more than 10 minutes.

Why Dramatiq passes:
- Its Redis broker requeues messages held by a worker whose heartbeat is older than `heartbeat_timeout`. That is independent of job length.
- Requeue runs as probabilistic "maintenance" on every Redis command, and idle consumers keep polling, so it works on a quiet queue.

## Decision (final)
**Dramatiq with the Redis broker and the AsyncIO middleware.** Licence: LGPL-3.0, used unmodified as a library, which is compatible with a closed SaaS.

Settings (`config.py`):
- `WORKER_HEARTBEAT_TIMEOUT_MS=60000` (Dramatiq default)
- `QUEUE_MAINTENANCE_CHANCE=10000` (1% of commands; Dramatiq's default is 0.1%; the spike used 10% to make the test fast)
- Expected crash recovery: about 1 to 2 minutes, well inside NFR-7's 15 minutes. Confirm in the M4 crash test.

Consequences of this choice:
- At-least-once delivery: every actor must be idempotent. The reading graph resumes from its LangGraph checkpoint, and sends use idempotency keys (FR-40).
- Dramatiq has no public queue-depth API (`do_qsize` is internal). FR-17's estimated wait is computed from Postgres (`readings` in `queued` and `running`), which is the source of truth anyway.
- Local development: Playwright can't start inside a Dramatiq worker process on **Windows** (`OSError: [Errno 9] Bad file descriptor` creating the driver subprocess). Run the worker in Docker locally (T7). Production is Linux.
- Actors are registered on an explicit broker (`tasks.register_actors`), never Dramatiq's implicit global default, and enqueued by name (`queue.enqueue`).
