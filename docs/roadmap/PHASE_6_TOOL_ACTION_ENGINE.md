# Phase 6 — Tool & Action Engine

## Delivered
- Added `maya/actions/policy.py`: explicit action rules, risk tiers, trusted permission context, and fail-closed dispatch.
- Model-provided arguments cannot grant permissions or count as user approval.
- Added an approval callback boundary intended to be connected to the real UI confirmation surface.
- Added optional authorization hook to `AssistantRuntime`; existing hosts remain compatible when no hook is supplied.
- Existing action-specific confirmation and undo systems remain in place and were not bypassed or replaced.

## Validation
- Unit tests cover unknown-action denial, missing permission, model self-approval rejection, trusted approval, and ensuring denied handlers never run.

## Remaining
- Migrate legacy action registration to explicit `ActionRule` metadata incrementally.
- Bind approval callback to desktop HUD and remote dashboard with authenticated, expiring approvals.
- Add per-device grants, audit log persistence, and policy migration tests before making this the mandatory global dispatcher.
