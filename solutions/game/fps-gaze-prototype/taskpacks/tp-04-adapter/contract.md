# Contract — TP-04 Adapter (Stage-3)

## Scope Anchor
This Task Pack implements only Stage-3 from `solutions/game/fps-gaze-prototype/spec.md` and `solutions/game/fps-gaze-prototype/acceptance.yml`.

Global constraints and invariants are inherited from:
- `solutions/game/fps-gaze-prototype/contract.md`
- `solutions/game/fps-gaze-prototype/spec.md`
- `solutions/game/fps-gaze-prototype/acceptance.yml`

## Stage-3 Local Invariants
- Stage-3 consumes Stage-2 resolved intent fields and does not resolve intents.
- Adapter output is a pure mapping with explicit null semantics:
  - UI focus present -> `reticle_mode=ui`, `highlight_target_id=null`
  - else interact target present -> `reticle_mode=world`, `highlight_target_id=interact_intent_target_id`
  - else aim target present -> `reticle_mode=world`, `highlight_target_id=aim_intent_target_id`
  - else -> `reticle_mode=default`, `highlight_target_id=null`
- Aim assist and camera fields remain bounded numeric descriptors and do not apply gameplay effects.
- Interaction and UI fields remain declarative state descriptors.
- `reason_code` and `tie_break` are pass-through metadata.
- Adapter apply hooks return declarative output and do not execute gameplay effects.
- Stage-3 fixtures include `fixtures_sha256` computed from normalized JSON (`fixtures_sha256` blanked before hashing).
- Deterministic Stage-3 artifacts are produced under `solutions/game/fps-gaze-prototype/artifacts/stage-3/`, including the four root Stage-3 metric files.

## Explicit Exclusions
- No Stage-2 resolver logic changes.
- No gaze sample arrays or intent arrays.
- No gameplay execution calls from adapter code.
- No content or map changes.
