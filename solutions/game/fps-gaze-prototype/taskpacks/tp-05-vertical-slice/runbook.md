# Runbook — TP-05 Vertical Slice (Stage-4)

## Preconditions
- Repository checked out locally.
- Python 3.10+ available.
- Stage-3 artifacts already present at `solutions/game/fps-gaze-prototype/artifacts/stage-3/`.

## Stage-4 Validation (Deterministic, No Unreal Launch)
From repository root:

```bash
python3 -m compileall -q solutions/game/fps-gaze-prototype/taskpacks/tp-05-vertical-slice/tools
python3 solutions/game/fps-gaze-prototype/taskpacks/tp-05-vertical-slice/tools/check_stage4_boundaries.py
python3 solutions/game/fps-gaze-prototype/taskpacks/tp-05-vertical-slice/tools/generate_stage4_artifacts.py
python3 solutions/game/fps-gaze-prototype/taskpacks/tp-05-vertical-slice/tools/check_stage4_artifacts.py
```

Expected artifacts:
- `solutions/game/fps-gaze-prototype/artifacts/stage-4/vertical_slice_checklist.txt`
- `solutions/game/fps-gaze-prototype/artifacts/stage-4/validation_output.log`
- `solutions/game/fps-gaze-prototype/artifacts/stage-4/toggle_matrix.json`

## Task Pack Acceptance Commands

```bash
python3 tools/acceptance/check_git_diff_scope.py --allowed solutions/game/fps-gaze-prototype
python3 tools/acceptance/check_no_qualitative_language.py --path solutions/game/fps-gaze-prototype/taskpacks/tp-05-vertical-slice
python3 tools/acceptance/check_artifacts_present.py --path solutions/game/fps-gaze-prototype/artifacts/stage-4
python3 tools/acceptance/check_artifact_contains_any.py --path solutions/game/fps-gaze-prototype/artifacts/stage-4 --any stage-4 vertical_slice toggle_matrix null_provider
python3 -m compileall -q .
```

## Notes
- Stage-4 evidence is deterministic and fixture-driven.
- Binary map and widget authoring remains outside this no-Unreal-launch task.
