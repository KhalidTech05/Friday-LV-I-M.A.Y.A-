# Legacy Identity Audit — Phase 1

## Canonical identity
MAYA is the only assistant identity. The project directory remains `Maya/`.

## Migrated in Phase 1
- Live, cloud and background task prompts now receive the shared MAYA identity
  and feminine-personality block.
- Assistant-name configuration access resolves to `MAYA`, regardless of stale
  persisted values.
- Desktop customization shows a read-only MAYA identity.
- Built-in agent profiles are framed as internal capabilities serving MAYA.
- Selected UI titles, log labels, notifications and action output now say MAYA.

## Deliberately retained for compatibility
- `MayaUI` Python class and related import references.
- Android package/namespace `com.maya.remote` and `mayaremote` deep-link scheme.
- Existing OS shortcut/task/launch-agent identifiers and user data paths.
- Internal function/tool identifiers such as `shutdown_maya`.
- The pretrained OpenWakeWord model `hey_maya` and phrase `Hey Maya`; a new
  wake phrase requires a compatible model, installation path and device testing.
- Historical test fixtures or explanatory references where they document legacy
  compatibility rather than present MAYA as MAYA.

## Follow-up migration requirements
Before changing any retained identifier, implement dual-read or migration logic
where persisted data or installed shortcuts may exist, and test upgrades from an
existing installation.
