# ADR-0015: Judge calibration against owner labels
- Status: Accepted
- Date: 2026-12-01
- Deciders: Viraj Bulugahapitiya (plan accepted), implementing agent
- Related: SPEC-006 (FR-L1 to FR-L10), PLAN-011 batch A, ADR-0004 (LLM gateway, judge independence), docs/runbooks/judge-labelling.md

## Context
The coach critic checks structure, script ratio, banned claims, dates and counts. It cannot tell whether a Sinhala message is warm, natural, specific or feasible. An LLM judge can score those, but a judge nobody has compared with a person is a number without a meaning, and it can be biased towards text from its own model family. The prompt optimiser (batch C) and the weekly live eval (batch F) want to use the judge as a gate, so the question is how far it may be trusted, per quality, and what closes the gate when something changes.

## Options considered
### Option A: trust the judge as is
Pros: no labelling work. Cons: no evidence of validity; a silent model update changes every score; self-preference risk. Rejected.
### Option B: calibrate against 50 to 100 owner labels, bind the result to the judge's identity (chosen)
Pros: a measured trust level per rubric; staleness is detectable; the labels double as a regression set for the judge. Cons: about 80 items of owner time, a second pass for label noise.
### Option C: replace the judge with human review of every optimiser run
Pros: highest validity. Cons: does not scale to the optimiser's trial count; kept as the final human read in batch C, not as the metric.

## Decision
Option B, with these rules.
- **Closed rubrics, binary labels.** `tone_kind`, `sinhala_natural`, `specific_feasible`, `plan_quality` (the existing 1 to 5 plan judge binarised at 4). The list is in `sath_chakra.judgelabels.catalogue` (the labelling API needs it, and the runtime never imports `evals`) and re-exported by `evals/rubrics.py`.
- **Agreement, not accuracy.** Percent agreement, Cohen's kappa, a seeded 2,000-resample bootstrap interval, the confusion matrix, prevalence and the owner's intra-rater kappa on a relabelled 20% subset (the ceiling of label noise). A single class gives `insufficient_data`, never "perfect".
- **Trust levels computed by code** from `docs/evals/judge_thresholds.toml`: `gating` needs kappa at least 0.60, agreement at least 0.80 and a lower interval bound at least 0.40; `advisory` needs kappa at least 0.40; below that `disabled`. An intra-rater kappa under 0.60 caps a rubric at `advisory`. The stored level in the report is checked against the recomputed one, so a hand-edited level fails.
- **Identity binding.** A report records `(judge_provider, judge_model, rubric_version, judge_prompt_hash, labels_file_hash)`. Any difference from the code or the file makes it stale, and a stale report reads as every rubric `disabled`. The CI step `python -m evals.calibration_gate` runs offline on every PR; labels without a report, a stale report, an invalid labels file, PII-like strings, or a rubric that other code uses as a gate (`GATE_RUBRICS`, empty in batch A) that is not `gating` fail the build. With no labels and no report the state is `uncalibrated` and passes, because nothing is gated yet.
- **Family independence per item.** Each item records its writer provider; provider names map to model families (`gemini` is `google`, `anthropic` is `anthropic`; unknown is refused). The judge only scores items from another family, the rest are excluded and counted, and a judge that could score nothing raises before any call. The calibration gateway uses the judge as primary and fallback so a fallback never crosses families.
- **Synthetic items and blind labels.** Items are generated (agent-authored good text plus deliberately degraded variants), never taken from user rows. The labelling page shows no writer, origin, prompt version or verdict, serves items in a hash order, and re-serves a fixed 20% subset three days after the first label. Labels are append-only in `app.judge_labels`; export uses the latest first label and the latest relabel.
- **Offline only.** The judge never runs in a request, worker job, coach graph or digest. An import-lint test asserts that nothing under `src/` imports `evals` or the optimiser packages.

## Consequences
- Positive: each quality has a measured trust level; a model, prompt or label change cannot silently keep a gate open; the same labels support the weekly drift check (kappa drop above 0.10 or a pass-rate shift above 15 points).
- Negative / accepted trade-offs: the owner labels about 80 items once and relabels about 16; agent-authored items sit in a narrow style range, so kappa on them may not carry over to live coach text (the runbook adds owner-run live items by both writer providers); a Gemini judge only scores the anthropic-authored items, so a judge swap needs recalibration.
- Anthropic's SDK in this repo exposes no sampling temperature on `messages.create`, so `temperature=0` is enforced for a Gemini judge only; for an Anthropic judge the calibration itself measures any resulting noise (intra-rater and drift checks).
- Follow-ups and revisit trigger: revisit thresholds after the first real report; add live-generated items; extend `GATE_RUBRICS` when batch C uses a rubric as a gate.
