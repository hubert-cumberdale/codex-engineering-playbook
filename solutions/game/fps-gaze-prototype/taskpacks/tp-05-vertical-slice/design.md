# Design — TP-05 Vertical Slice (Stage-4)

## Engine Target
- Unreal Engine 4.27, Win64 Development Editor.

## Stage-4 Architecture
- Stage-4 assembles evidence from prior stages without modifying runtime code.
- Stage-3 adapter artifacts remain authoritative for mechanic descriptors.
- Stage-4 fixture declares:
  - arena map path,
  - required targets and interactables,
  - HUD zones,
  - mechanic-to-artifact links,
  - runtime toggle cases.

## Runtime Coverage Model
1. Provider settings define `Gaze.Enabled` and `Gaze.Provider`.
2. Toggle cases cover:
   - Tobii provider enabled,
   - Tobii provider disabled,
   - Null provider enabled,
   - Null provider disabled.
3. Expected results distinguish gaze-mechanic activation from non-gaze control availability.
4. Critical HUD visibility must remain true for every toggle case.

## Artifact Contracts
- Fixture file: `taskpacks/tp-05-vertical-slice/fixtures/vertical_slice_fixture.json`
- Generator validates:
  - fixture `fixtures_sha256`,
  - Stage-3 artifact paths and sha256 values,
  - mechanic coverage,
  - toggle matrix completeness.
- Artifacts:
  - `artifacts/stage-4/vertical_slice_checklist.txt`
  - `artifacts/stage-4/validation_output.log`
  - `artifacts/stage-4/toggle_matrix.json`

## Boundary Rules
- Locked paths cannot change:
  - `taskpacks/tp-02-provider/**`
  - `taskpacks/tp-03-intent/**`
  - `taskpacks/tp-04-adapter/**`
  - `artifacts/stage-1/**`
  - `artifacts/stage-2/**`
  - `artifacts/stage-3/**`
- Source, Content, and Maps changes are disallowed in this deterministic evidence task.
