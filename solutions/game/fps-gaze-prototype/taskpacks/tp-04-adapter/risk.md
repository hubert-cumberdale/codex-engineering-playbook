# Risk Register — TP-04 Adapter (Stage-3)

## Risk: Adapter diverges from contract mapping
- Impact: Runtime consumers receive incorrect highlight/reticle fields.
- Mitigation: enforce rule table in fixture expectations and deterministic generator checks.
- Evidence: `artifacts/stage-3/adapter_report.json` rows with `expected_match=true`.

## Risk: Stage-2 coupling drift
- Impact: Adapter fixtures reference stale Stage-2 report inputs.
- Mitigation: generator validates Stage-2 report path and sha256 from fixtures.
- Evidence: generator failure on path/hash mismatch and linked hash fields in report inputs.

## Risk: Gameplay execution call leakage
- Impact: Stage-3 adapter performs gameplay side effects.
- Mitigation: boundary checker scans Stage-3 C++ for blocked gameplay call tokens.
- Evidence: `tools/check_stage3_boundaries.py` output.

## Risk: Prohibited raw gaze terms in logs
- Impact: deterministic evidence contract violation.
- Mitigation: generator and artifact checker reject prohibited log tokens.
- Evidence: `tools/check_stage3_artifacts.py` log token checks.

## Risk: Root Stage-3 evidence mismatch
- Impact: local adapter evidence passes while root Stage-3 metric artifacts are missing.
- Mitigation: generator emits the four root Stage-3 metric artifacts and artifact checks validate their schema and row counts.
- Evidence: `aim_assist_metrics.json`, `interaction_metrics.json`, `ui_state_transitions.json`, and `camera_offset_metrics.json`.
