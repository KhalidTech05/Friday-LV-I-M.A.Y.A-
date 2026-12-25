# Phase 3 Changelog

- Added SQLite + FTS5 memory repository and one-time JSON import.
- Preserved the legacy memory manager API and JSON compatibility mirror.
- Added explicit memory namespaces and allowlist policy helpers.
- Migrated background monitor writes through the repository facade.
- Moved bounded session summaries into a dedicated SQLite table.
- Added eight memory-store tests; full selected suite currently passes 18 tests.
