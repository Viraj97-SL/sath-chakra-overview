# How we build

Sath-Chakra is built by one owner working with AI coding agents, under a written set of rules. The rules matter more than the tools.

## Spec-driven gates

Work moves through gates:

1. **Spec**: every requirement gets an ID and testable acceptance criteria.
2. **Plan**: affected modules, data and API changes, tasks under half a day each, risks, and a test plan mapped to requirement IDs. Significant decisions get an Architecture Decision Record.
3. **Implement**: one task at a time, failing test first.
4. **Verify**: lint, type check, tests and security scans, with the real command output.
5. **Document**: changelog, decisions, and notes on anything that surprised us.
6. **Review** against a definition of done.

## Standards

- Full type hints with strict type checking; schema models at every boundary (API, configuration, model output, external data).
- A test pyramid with coverage thresholds; property-based tests for parsers; a golden evaluation set for AI output, run offline in CI.
- Secrets only in the environment or a secret manager; dependency and secret scans on every change.
- Model-specific rules: all user and retrieved content is treated as untrusted; output is validated against schemas; tokens and cost are capped per request.

## Design process

Visual changes start as a standalone demo that the owner approves before anything is built. Art is generated, then reviewed and approved by the owner before it can appear on a card; nothing unreviewed reaches production.

## Marketing

A small team of AI agents (planning, content, video) drafts posts from approved art with a fixed brand template. Everything is a draft until the owner approves it.
