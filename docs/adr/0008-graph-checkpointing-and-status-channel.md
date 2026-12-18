# ADR-0008: Reading graph checkpointing and status channel
- Status: Accepted (PLAN-003, owner approval of M2 plan 2026-11-28)
- Date: 2026-11-28
- Deciders: Viraj Bulugahapitiya (owner)
- Related: SPEC-001 FR-16, FR-19, FR-22, NFR-7, NFR-8; ADR-0001 (LangGraph), ADR-0003 (Dramatiq)

## Context
- A worker can be killed mid-reading (deploy, OOM, SIGKILL). NFR-7 requires resume or restart
  from the last checkpoint and no reading left `running` for more than 15 minutes.
- Each reading makes about 6 to 10 LLM calls; re-running completed nodes after a crash wastes
  money and budget (NFR-9).
- The client follows status by SSE with polling as a fallback (FR-16). API and worker are
  separate processes.

## Decision
1. **Checkpointer:** LangGraph's `AsyncPostgresSaver` (`langgraph-checkpoint-postgres`) in the
   same Supabase Postgres, its own schema-qualified tables created by the migrator role, thread
   ID = reading ID. It needs `psycopg` (v3); the worker opens a small separate psycopg pool from
   the same DSN. asyncpg stays the driver for everything else.
2. **Redelivery:** Dramatiq redelivers a killed job (ADR-0003). The job re-invokes the graph with
   the same thread ID, so completed nodes are not re-run.
3. **Sweeper:** the scheduler re-enqueues readings `running` longer than
   `READING_STALE_MINUTES` once, then marks them `failed` with a quota refund (FR-22).
4. **Status channel:** the worker writes `status`/`stage` to `app.readings` (source of truth,
   used by polling) and publishes the same event on Redis pub/sub channel
   `reading:<id>`. The SSE endpoint subscribes, sends the current row first (no missed events),
   then streams, with a 15 s heartbeat. SSE authenticates with a single-use, short-lived stream
   ticket stored in Redis (EventSource cannot send headers; no JWT in query strings).

## Amendment (2026-11-28, after the M2 code review)
- The runner no longer deletes the checkpoint on success. The worker purges it only after the
  result is stored, so a failed save resumes from the finished checkpoint instead of paying for
  every LLM call again; a finished checkpoint is reused, not re-run.
- Checkpoints are also purged on every failure path, by the readings sweeper (any checkpoint whose
  reading is not queued or running) and inside account deletion, because they hold the reading
  inputs (including capped free text) and model output.
- One worker runs a reading at a time: the job holds a session-level advisory lock per reading on
  an autocommit connection; a duplicate or requeued message that finds it taken does nothing.

## Options considered
- Custom checkpoint table with JSON state per node: less dependency, but re-implements what
  LangGraph already ships and tests. Rejected.
- In-memory checkpointer: loses state on crash, fails NFR-7. Rejected.
- Postgres LISTEN/NOTIFY for status: works through Supabase's pooler only in session mode;
  Redis is already required. Rejected.

## Consequences
- Positive: crash resume without re-paying for completed LLM calls; SSE and polling show the same
  state.
- Negative / accepted trade-offs: a second Postgres driver (psycopg, LGPL-3.0, used unmodified as
  a library). Checkpoint rows hold graph state (features and model output, no name or email); they
  are deleted when the reading finishes and by account deletion (thread ID = reading ID).
- Revisit if LangGraph changes the checkpointer API, or if checkpoint storage grows beyond 1 GB.
