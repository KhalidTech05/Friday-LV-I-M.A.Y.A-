# Phase 3 — Shared Memory Engine

## Objective
Move durable assistant memory from a JSON-only document and in-memory lexical scan to a transactional SQLite store with full-text retrieval, while retaining compatibility with existing MAYA integrations.

## Implemented

- `memory/store.py` introduces a standard-library SQLite repository.
- Structured memory payloads are stored in `memory_entries`, keyed by scope, category, and entry key.
- SQLite FTS5 indexes category, key, and searchable value text when the SQLite build provides it. If FTS5 is unavailable, structured storage remains operational and retrieval falls back to a bounded SQL `LIKE` query.
- SQLite uses WAL mode, a busy timeout, explicit connection closure, transactions, and indexes for scope/category and recency. Integrity checks and consistent SQLite backup support are exposed by the repository.
- Existing `memory/long_term.json` is imported once. The source file is not deleted or rewritten during migration.
- `memory/memory_manager.py` preserves the existing dictionary-shaped API and writes a personal-only compatibility JSON mirror for legacy readers, preventing shared/agent data from being re-imported as personal data.
- The background monitor now persists through the memory manager instead of writing JSON directly.
- Session summaries are stored separately, bounded to the newest three, and remain consumable through `pop_last_session()`.
- Scopes include `personal`, `shared`, and isolated `agent:<name>` namespaces.
- `memory/access.py` defines allowlist-based read/write policies; policy-aware facade functions check grants before access or writes.
- Added tests for migration, FTS search/update, scope isolation, deletion/index consistency, bounded session history, and policy enforcement.

## Compatibility and safety boundaries

- Existing calls to `load_memory`, `save_memory`, `update_memory`, `search_memory`, `remember`, and `forget` remain supported.
- Default legacy calls operate on the `personal` scope; callers must explicitly request additional scopes.
- The JSON file remains a compatibility mirror because some existing modules still read it directly.
- Agent scope policy primitives are available, but existing agents have not yet been migrated to policy-aware memory calls. Phase 4 must wire agent identities to these policies before enabling broader memory access.
- This phase does not add embeddings, semantic/vector search, automatic memory extraction, confidence/decay scoring, or user-facing memory-management UI redesign.

## Database

- Default path: `memory/maya_memory.sqlite3`
- Override for tests/deployments: `MAYA_MEMORY_DB`
- Schema version: 1
- No third-party database dependency is required; SQLite and FTS5 are provided through Python's standard library build.

## Validation

- `python -m unittest memory.test_store maya.test_identity maya.assistant.test_runtime -v`: 18 tests passed.
- `python -m compileall -q .`: passed.
- Live multi-process contention, Windows shutdown/backup behavior, and upgrade testing against a populated real user memory file remain unverified.
