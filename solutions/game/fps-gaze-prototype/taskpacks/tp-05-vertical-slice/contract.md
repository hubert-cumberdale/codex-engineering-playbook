# Contract — TP-05 Vertical Slice (Stage-4)

## Scope Anchor
This Task Pack implements only Stage-4 evidence from `solutions/game/fps-gaze-prototype/spec.md` and `solutions/game/fps-gaze-prototype/acceptance.yml`.

Global constraints and invariants are inherited from:
- `solutions/game/fps-gaze-prototype/contract.md`
- `solutions/game/fps-gaze-prototype/spec.md`
- `solutions/game/fps-gaze-prototype/acceptance.yml`

## Stage-4 Local Invariants
- Stage-4 consumes Stage-3 adapter artifacts and does not alter provider, intent, or adapter logic.
- Arena, target, interactable, and HUD requirements are represented as deterministic assembly fixture entries.
- All four mechanics are present:
  - aim assist
  - gaze interaction
  - UI focus visibility
  - camera bias
- Each mechanic has:
  - a Stage-3 evidence source,
  - an enabled-provider path,
  - a disabled-toggle path,
  - and a Null-provider fallback path.
- Stage-4 artifacts are produced under `solutions/game/fps-gaze-prototype/artifacts/stage-4/`.

## Explicit Exclusions
- No binary Unreal Content or Maps authoring in this Task Pack.
- No Stage-1, Stage-2, or Stage-3 artifact edits.
- No provider, resolver, or adapter C++ changes.
- No raw gaze samples or gaze time-series artifacts.
