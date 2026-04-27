# Design — TP-04 Adapter (Stage-3)

## Engine Target
- Unreal Engine 4.27, Win64 Development Editor.

## Stage-3 Architecture
- Module: `FPSGazeCore`
  - Stage-2 resolver (`FGazeIntentResolver`) remains unchanged and authoritative for intent output.
  - Stage-3 adds a runtime adapter (`FGazeIntentAdapter`) and adapter types.
  - Adapter does not invoke gameplay APIs; it emits declarative output that gameplay systems can consume.

## Runtime Data Flow
1. Stage-2 provides resolved intent fields (`FGazeIntentOutput`).
2. Stage-3 adapter receives resolved intent plus metadata (`reason_code`, `tie_break`).
3. Adapter emits `FGazeAdapterOutput`:
   - `aim_target_id`
   - `highlight_target_id`
   - `ui_focus_zone_id`
   - `reticle_mode` (`default|ui|world`)
   - bounded aim blend and camera bias fields
   - interaction confirm and HUD visibility fields
   - `tie_break`
4. Caller may cache one `FGazeAdapterIntentState` via `UpdateCurrentIntent` and query via `GetCurrentIntent`.

## Deterministic Mapping Rules
- If `ui_focus_zone_id` is non-empty:
  - `reticle_mode = ui`
  - `highlight_target_id = null`
- Else if `interact_intent_target_id` is non-empty:
  - `reticle_mode = world`
  - `highlight_target_id = interact_intent_target_id`
- Else if `aim_intent_target_id` is non-empty:
  - `reticle_mode = world`
  - `highlight_target_id = aim_intent_target_id`
- Else:
  - `reticle_mode = default`
  - `highlight_target_id = null`

## Fixture and Artifact Contracts
- Fixture file: `taskpacks/tp-04-adapter/fixtures/adapter_fixtures.json`
- Generator validates:
  - fixture `fixtures_sha256`
  - referenced Stage-2 report path and sha256
- Artifacts:
  - `artifacts/stage-3/adapter_report.json`
  - `artifacts/stage-3/adapter_runtime.log`
  - `artifacts/stage-3/aim_assist_metrics.json`
  - `artifacts/stage-3/interaction_metrics.json`
  - `artifacts/stage-3/ui_state_transitions.json`
  - `artifacts/stage-3/camera_offset_metrics.json`
- Artifact JSON uses sorted keys for deterministic output.
- Artifact log contains scenario-level lines only and no prohibited raw gaze tokens.

## Boundary Rules
- Locked paths cannot change:
  - `taskpacks/tp-02-provider/**`
  - `taskpacks/tp-03-intent/**`
  - `artifacts/stage-1/**`
  - `artifacts/stage-2/**`
- Content and map changes are disallowed.
- Adapter-related C++ must not contain gameplay execution calls.
