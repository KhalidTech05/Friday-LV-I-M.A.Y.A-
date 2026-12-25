# MAYA Master Development Roadmap

Official project folder remains `Maya/` (Maya_Assistant project). Assistant identity
is `MAYA`, with a distinct feminine AI personality and general-purpose hybrid
assistant scope.

## Phase sequence
- M0 — Full Technical Audit & Engineering Foundation.
- Phase 1 — MAYA Identity & Female Personality System.
- Phase 2 — Universal Assistant Core and intent/task routing. **Implemented and unit/integration tested; live-service validation remains open.**
- Phase 3 — Shared Memory Engine [IMPLEMENTED — initial SQLite/FTS5 foundation] (SQLite + FTS5 first; semantic retrieval later).
- Phase 4 — Multi-Agent Runtime [IMPLEMENTED — bounded team orchestration;
  deterministic tests pass; live-provider and UI validation remain open].
- Phase 5 — Hybrid Model Router and provider fallback/cost/latency controls.
- Phase 6 — Unified Tool and Action Engine with scoped permissions and approvals.
- Phase 7 — Research and Knowledge System with evidence and citations.
- Phase 8 — Voice and Perception (audio, vision, screen context) [IN PROGRESS — local voice-interruption gate tuning; live microphone/device validation remains open].
- Phase 9 — Unified Device Gateway for Windows, Android and browser.
- Phase 10 — Unified UI and dashboard experience.
- Phase 11 — Configurable proactive assistance.
- Phase 12 — Safe self-evolution and production readiness.

## Engineering rules
Every phase follows Inspect → Design → Implement → Test → Review → Validate →
Checkpoint. Preserve existing working behavior; make incremental changes; keep
permissions centralized; never claim tests passed unless they were run.

## Core product requirements
1. One consistent MAYA identity and feminine AI personality.
2. Help across any legitimate task domain, not coding or research alone.
3. One central assistant that selects direct reasoning, tools, research or agents.
4. Specialist agents remain internal capabilities serving MAYA.
5. Shared but permission-scoped memory and task context.
6. Multi-device access with explicit permissions and secure device boundaries.
7. Consequential actions require appropriate user approval.
8. Self-modification follows proposal, validation, review, approval, backup and
   rollback.

## Implementation status (2026-12-16)
- M0 and Phases 1–7 have implementation checkpoints in `IMPLEMENTATION_LOG.md` and their phase-specific design/changelog documents.
- Phases 8–12 remain: Perception & Voice, Unified Device Gateway, Unified UI & Dashboard, Proactive Intelligence, and Safe Self-Evolution & Production Readiness.
- Phase checkpoints indicate source-level implementation and local tests, not a claim that every device, provider, cloud deployment, or production integration has passed end-to-end acceptance testing.
