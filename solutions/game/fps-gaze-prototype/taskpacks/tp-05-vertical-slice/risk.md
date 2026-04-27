# Risk Register — TP-05 Vertical Slice (Stage-4)

## Risk: Stage-4 evidence drifts from Stage-3 adapter outputs
- Impact: vertical slice evidence no longer reflects runtime-facing adapter descriptors.
- Mitigation: generator validates Stage-3 artifact sha256 values from the fixture.
- Evidence: `toggle_matrix.json` includes Stage-3 source artifact hashes.

## Risk: Null-provider path blocks controls
- Impact: eye tracking absence could block mouse and keyboard paths.
- Mitigation: toggle matrix requires non-gaze controls to remain active for every provider and toggle case.
- Evidence: `toggle_matrix.json` rows with `non_gaze_controls_active=true`.

## Risk: HUD focus hides critical information
- Impact: required HUD state becomes inaccessible in a focus mode.
- Mitigation: every toggle case requires `critical_hud_visible=true`.
- Evidence: `vertical_slice_checklist.txt` and `toggle_matrix.json`.

## Risk: Binary asset claims without deterministic validation
- Impact: CI cannot reproduce asset authoring assertions.
- Mitigation: this task records deterministic assembly evidence only and explicitly excludes binary Content or Maps edits.
- Evidence: `tools/check_stage4_boundaries.py`.
