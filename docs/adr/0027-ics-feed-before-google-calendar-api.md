# ADR-0027: Private ICS calendar feed before the Google Calendar API
- Status: Accepted (owner approved SPEC-008 on 2026-12-12)
- Date: 2026-12-12
- Deciders: owner, Claude Code
- Related: SPEC-008 FR-T13 to FR-T16, ADR-0026

## Context
Users want plan tasks in their own calendar, with done status. Writing into Google Calendar through the API
needs OAuth scopes; `calendar.events` is a sensitive scope that needs Google verification (verified domain,
privacy policy, demo video, up to weeks) and caps unverified apps at 100 users.

## Decision
A per-user secret ICS (webcal) feed of all-day VEVENTs, done tasks titled with ✅. One-tap add links for
Google, Apple and Outlook. Revisit the Google Calendar API (preferably the narrower `calendar.app.created`
scope, if the console shows it as non-sensitive) when users ask for live sync.

## Consequences
No OAuth, no Google review, works in every calendar app. Trade-off: Google refreshes subscribed calendars
slowly (reported 12 to 24 hours), so ✅ shows late there; the UI says so, and Telegram and the site are the
live views. The feed URL is a bearer capability: titles and dates only, resettable.
