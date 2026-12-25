# Phase 4 — Multi-Agent Runtime Design

## Objective

Add collaborative execution to MAYA's existing background Task Engine without creating multiple user-facing assistants or replacing the existing single-agent and research paths.

## Runtime flow

1. The user or caller selects the internal `team` execution profile.
2. A planner receives the task and the installed profile catalogue. It must return JSON assigning 2–3 distinct, installed specialist profiles to bounded, independent work packages.
3. The coordinator validates every profile name and work-package description. Unknown profiles, duplicate profiles, malformed plans, and plans with fewer than two valid workers are rejected.
4. Up to two workers run concurrently. Each receives the original request, one assigned work package, its own tool allowlist, and a separate task subdirectory.
5. Worker outputs are checkpointed in the parent task record as each worker completes. A restart reuses the saved plan and completed results rather than repeating completed work.
6. MAYA's reviewer/synthesiser examines all outputs, identifies contradictions and unsupported claims, and writes one user-facing result.

## Limits and failure handling

- Maximum 3 child work packages; maximum 2 concurrent workers.
- Maximum 5 worker model rounds and 240 seconds per worker.
- Duplicate tool calls within a worker are suppressed.
- Tool failures remain local to the worker result.
- Transient model failures enter the existing quota-wait state. Completed workers remain checkpointed; unfinished workers resume later.
- User cancellation and finish-now requests are honoured. Finish-now synthesises only work already gathered.
- Team workers cannot select the `team` profile recursively.
- Each worker gets a distinct task folder and profile-based tool allowlist.
- Agent memory retrieval uses `isolated_agent_policy`: shared memory plus that agent's own namespace, never the personal namespace by default.
- Cloud team workers do not receive shared workspace write tools; their files remain in their isolated task folders.

## Integration

- Existing `general` and `researcher` profiles remain available.
- New `team` profile is selectable through the existing Task Engine `agent` parameter and cloud job tool.
- Desktop and cloud use the same `TeamRunner` implementation.
- Cloud deployment manifest and import checks include the team runner and profile.
- Existing task status, reports, notifications, cancellation, scheduler, and persistence contracts remain in place.

## Known limitations

- The planner currently requires at least two distinct installed specialist profiles; it does not create new profiles dynamically.
- Researcher profile work packages run through the bounded worker loop, not the full top-level `ResearchRunner` multi-question citation-audit pipeline.
- The team path is opt-in via `agent="team"`; automatic routing from ordinary chat is not enabled in this phase.
- Desktop UI agent picker and routine configuration have not been comprehensively audited for exposing the new profile. Cloud tool schema includes it.
- Concurrency is bounded per team task; the parent Task Engine separately bounds concurrent top-level tasks.
- This is deterministic orchestration, not proof that model-generated delegation is always correct. The reviewer can identify issues but cannot guarantee factual correctness.
