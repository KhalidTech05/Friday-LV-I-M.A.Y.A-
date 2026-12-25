# Phase 2 Changelog

## Added
- `maya/assistant/` universal orchestration package.
- Typed request, context, plan, and result contracts.
- Conservative request router with no execution authority.
- Bounded model/tool orchestration runtime with duplicate suppression and failure isolation.
- Deterministic unit tests for validation, routing, tool execution, duplicate calls, and execution limits.
- Phase 2 architecture and implementation notes.

## Integrated
- Cloud/Telegram `Brain.run()` delegates to `AssistantRuntime` while retaining the original external return shape.
- Cloud deployment manifest and import-check list include every new assistant module.
- Shared MAYA identity policy now describes routing, bounded multi-step execution, permission boundaries, and consequential-action approval.

## Compatibility
- Existing tool definitions and handlers are unchanged.
- Existing provider/model ladder is unchanged.
- Existing task engine, persistence format, and task APIs are unchanged.
- Existing cloud Brain caller contract remains `(answer_text, turns)`.
- Existing root folder remains `Maya/`.

## Validation status
Recorded after the Phase 2 test run in the implementation log.
