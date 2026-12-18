# ADR-0028: Deterministic consistency checks before LLM judges; Grafana as the quality source of truth
- Status: Accepted (owner approved SPEC-009 on 2026-12-12)
- Date: 2026-12-12
- Deciders: owner, Claude Code
- Related: SPEC-009, ADR-0015 (judge calibration), ADR-0021 (eval regression), ADR-0024 (LangSmith)

## Context
Readings cite transit facts but the critic did not check that the sentence agrees with the fact,
and nothing compared readings with the user's inputs. LLM judges exist but are uncalibrated
(0 of 80 items labelled). LangSmith's free plan keeps 5,000 traces a month for 14 days.

## Decision
Measure hallucinations first with deterministic lexicon checks (astrology fact consistency, gating;
profile consistency, shadow then gating) run on every reading at no token cost. Record results as
events and OTel metrics; Grafana dashboards and Telegram alerts are the source of truth. Attach the
same results to sampled LangSmith traces as feedback without extending retention, and use LangSmith
only as a free trace viewer and manual review queue. No LangSmith online judge for now.

## Options considered
- Claim-level LLM judge: catches more, but costs tokens and needs calibration first (deferred).
- LangSmith online evaluators and rules: retention upgrades by default and plan availability unclear.
- Lexicon checks (chosen): free, fast, testable, explainable; they miss paraphrases, so the measured rate is a floor.

## Consequences
New critic codes and a lexicon to maintain (versioned with the prompt registry). False positives
are controlled by seeded clean cases in the golden set and by shadow mode for the profile check.
