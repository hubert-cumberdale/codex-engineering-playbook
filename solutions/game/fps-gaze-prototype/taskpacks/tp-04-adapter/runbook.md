# Runbook — TP-04 Adapter (Stage-3)

## Preconditions
- Repository checked out locally.
- Python 3.10+ available.
- Stage-2 artifacts already present at `solutions/game/fps-gaze-prototype/artifacts/stage-2/`.

## Stage-3 Validation (Deterministic, No Unreal Launch)
From repository root:

```bash
python3 -m compileall -q solutions/game/fps-gaze-prototype/taskpacks/tp-04-adapter/tools
python3 solutions/game/fps-gaze-prototype/taskpacks/tp-04-adapter/tools/check_stage3_boundaries.py
python3 solutions/game/fps-gaze-prototype/taskpacks/tp-04-adapter/tools/generate_stage3_artifacts.py
python3 solutions/game/fps-gaze-prototype/taskpacks/tp-04-adapter/tools/check_stage3_artifacts.py
```

Expected artifacts:
- `solutions/game/fps-gaze-prototype/artifacts/stage-3/adapter_runtime.log`
- `solutions/game/fps-gaze-prototype/artifacts/stage-3/adapter_report.json`
- `solutions/game/fps-gaze-prototype/artifacts/stage-3/aim_assist_metrics.json`
- `solutions/game/fps-gaze-prototype/artifacts/stage-3/interaction_metrics.json`
- `solutions/game/fps-gaze-prototype/artifacts/stage-3/ui_state_transitions.json`
- `solutions/game/fps-gaze-prototype/artifacts/stage-3/camera_offset_metrics.json`

## Task Pack Acceptance Commands

```bash
python3 tools/acceptance/check_git_diff_scope.py --allowed solutions/game/fps-gaze-prototype
python3 tools/acceptance/check_no_qualitative_language.py --path solutions/game/fps-gaze-prototype/taskpacks/tp-04-adapter
python3 tools/acceptance/check_artifacts_present.py --path solutions/game/fps-gaze-prototype/artifacts/stage-3
python3 tools/acceptance/check_artifact_contains_any.py --path solutions/game/fps-gaze-prototype/artifacts/stage-3 --any deterministic stage-3 adapter null_output
python3 -m compileall -q .
```

## Notes
- Stage-3 is adapter-only and preserves Stage-2 resolver logic.
- Adapter logs are scenario-level and must not include prohibited raw token patterns.
