# Phase 7 — Research & Knowledge System

## Delivered
- Added `maya/knowledge/ledger.py`, a task-scoped SQLite evidence ledger.
- Stores canonical source URLs, titles, content hashes, claims, exact quotes, quote-verification status, stance, and dates.
- Deduplicates source records, exposes verified-only findings, summarizes evidence coverage, and identifies same-claim support/contradiction groups when both sides have verified quotes.
- Integrated the ledger additively into `ResearchRunner`; existing `sources.json` and `findings.jsonl` remain authoritative compatibility artifacts. A ledger indexing error does not discard a recorded finding.
- Added modules to the cloud deployment manifest and import checks.

## Validation
- Unit tests cover URL canonicalization/rejection, source deduplication, verified/unverified accounting, and contradiction grouping.
- Existing research runner was not exercised against live web sources or model providers in this validation pass.

## Remaining
- Build a user-facing knowledge browser, cross-task deduplication, configurable retention, source reputation signals, and semantic retrieval only after evaluation.
- Conflict detection currently groups normalized identical claim wording; it does not infer semantic contradictions between differently worded claims.
