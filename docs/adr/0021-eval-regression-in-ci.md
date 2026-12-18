# ADR-0021: Eval regression gates in CI (offline baselines with zero tolerance, weekly live run)
- Status: Proposed (owner to accept with the first weekly live report, PLAN-011 section 10)
- Date: 2026-12-03
- Deciders: Viraj Bulugahapitiya (owner, to accept), implementing agent
- Related: SPEC-006 section 5.7 (FR-L48 to FR-L51, AC-L46 to AC-L49, L-A7), PLAN-011 batch F (T59 to T62), ADR-0004 (judge independence), ADR-0015 (judge calibration), TEST_STRATEGY "AI evaluation", docs/runbooks/evals-live.md, THREAT_MODEL L13 and L14

## Context
Before M9 the pull-request gate ran only the reading golden set offline and failed on hard gates; the coach golden set was not in CI and nothing recorded what the offline run measured, so a change in, for example, the mode decision or the number of critic loops passed silently as long as no hard gate broke. Offline runs use a scripted provider, so they cannot judge prompt quality (L-A7), but every number they produce is deterministic and can be pinned. Real-provider runs cost money, vary from run to run and need secrets.

## Options considered
### Option A: hard gates only (status quo plus the coach set)
Simple. Misses drift that does not breach an absolute threshold (mode mix, critic loops, tokens), and an improvement is never written down.
### Option B: offline metrics pinned in committed baselines, zero tolerance, changelog per change; live metrics weekly against owner-blessed baselines with tolerances
Every offline change becomes a reviewed file diff with a reason. Live noise is handled by tolerances the owner tunes. Costs a little friction (a PR that changes prompts or graph code also updates the baseline).
### Option C: compare against the `main` branch run in each PR
Needs two runs per PR (time) and a stored artefact from `main`; the "why" of a change is never recorded.

## Decision
Option B. `evals.run --metrics-json` writes a `MetricsDoc` (gate results and numbers only, no case text, no latency). `evals.compare` fails on a failed or missing hard gate and on any metric outside its tolerance in either direction; offline tolerances are zero, so an improvement fails until the baseline is updated in the same PR. A baseline change needs a line `- YYYY-MM-DD <name> <hash12>: <reason>` in `docs/evals/baselines/CHANGELOG.md`, where the hash is of the canonical baseline content; this works without git history (shallow checkouts, any runner). `evals-live.yml` runs weekly and on dispatch in environment `evals-live` with a hard `--max-usd` cap split across the reading set, the coach set and the judge drift check, compares with `live-<set>.json` and opens or updates one `eval-regression` issue from a separate job that holds no secrets. A live run without a blessed baseline, or one stopped by its cap, is `incomplete` (exit 3) and opens no issue.

## Consequences
- Positive: drift is visible and explained in review; the coach pipeline, critic and mode code are now gated on every PR; the live job cannot write to the repository and the issue job cannot see provider keys.
- Negative / accepted trade-offs: any change to prompt text changes offline token counts and so needs a baseline update (deliberate, like the frozen-surfaces manifest). Offline gates still say nothing about prompt quality (L-A7); only live runs do. The optional Claude Code review workflow (FR-L51) was cut (PLAN-011 T62).
- Follow-ups and revisit trigger: the owner blesses the first `live-*.json` files from a live report and tunes tolerances after three weekly runs; PLAN-011 T57 (deferred by batch E, SPEC-006 L-A39) adds `--batch` and `--prompt-cache` to the live commands (hook marked in the workflow); revisit the tolerances if more than one false regression issue opens in a month.
