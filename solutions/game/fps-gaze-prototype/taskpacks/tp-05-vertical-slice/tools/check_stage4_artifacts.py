#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = ROOT / "taskpacks" / "tp-05-vertical-slice" / "fixtures" / "vertical_slice_fixture.json"
ARTIFACT_DIR = ROOT / "artifacts" / "stage-4"
GENERATOR_ID = "tp-05-vertical-slice/tools/generate_stage4_artifacts.py"

SHA_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")
REQUIRED_MECHANICS = {
    "aim_assist",
    "gaze_interaction",
    "ui_focus_visibility",
    "camera_bias",
}
REQUIRED_STAGE3_TYPES = {
    "adapter_report",
    "aim_assist_metrics",
    "interaction_metrics",
    "ui_state_transitions",
    "camera_offset_metrics",
}
ARTIFACT_DENYLIST = [
    "gaze_x=",
    "gaze_y=",
    "samples[",
    "time_series",
    "time series",
    "raw",
]


def _prefixed_sha256(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _normalized_fixture_sha256(fixture: dict) -> str:
    canonical = dict(fixture)
    canonical["fixtures_sha256"] = ""
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _prefixed_sha256(payload.encode("utf-8"))


def _fail(message: str, code: int) -> int:
    print(f"FAIL {message}")
    return code


def main() -> int:
    checklist_path = ARTIFACT_DIR / "vertical_slice_checklist.txt"
    log_path = ARTIFACT_DIR / "validation_output.log"
    matrix_path = ARTIFACT_DIR / "toggle_matrix.json"
    for path in [checklist_path, log_path, matrix_path]:
        if not path.exists():
            return _fail(f"missing {path}", 2)

    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    fixture_declared_sha = fixture.get("fixtures_sha256")
    fixture_computed_sha = _normalized_fixture_sha256(fixture)
    if not isinstance(fixture_declared_sha, str) or SHA_PATTERN.fullmatch(fixture_declared_sha) is None:
        return _fail("fixture fixtures_sha256 must be sha256:<64-lowercase-hex>", 3)
    if fixture_declared_sha != fixture_computed_sha:
        return _fail(
            f"fixture fixtures_sha256 mismatch declared={fixture_declared_sha} computed={fixture_computed_sha}",
            3,
        )

    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    if matrix.get("schema_version") != "stage4.toggle_matrix.v1":
        return _fail("toggle_matrix.json schema_version must be stage4.toggle_matrix.v1", 4)
    if matrix.get("stage") != "stage-4":
        return _fail("toggle_matrix.json stage must be stage-4", 4)
    if not bool(matrix.get("deterministic")):
        return _fail("toggle_matrix.json deterministic must be true", 4)
    if matrix.get("generated_by") != GENERATOR_ID:
        return _fail("toggle_matrix.json generated_by mismatch", 4)

    rows = matrix.get("rows")
    if not isinstance(rows, list) or len(rows) != 4:
        return _fail("toggle_matrix.json rows must contain four cases", 5)
    if int(matrix.get("case_count", -1)) != len(rows):
        return _fail("toggle_matrix.json case_count mismatch", 5)
    if not bool(matrix.get("all_expected_matched")):
        return _fail("toggle_matrix.json all_expected_matched must be true", 5)

    providers = {row.get("provider") for row in rows}
    enabled_states = {bool(row.get("gaze_enabled")) for row in rows}
    if providers != {"Tobii", "Null"}:
        return _fail(f"toggle_matrix.json provider coverage mismatch: {sorted(providers)}", 6)
    if enabled_states != {True, False}:
        return _fail("toggle_matrix.json must include enabled and disabled states", 6)

    for row in rows:
        if not bool(row.get("expected_match")):
            return _fail(f"toggle row expected_match false: {row.get('case_id')}", 7)
        if not bool(row.get("non_gaze_controls_active")):
            return _fail(f"toggle row missing non-gaze controls: {row.get('case_id')}", 7)
        if not bool(row.get("critical_hud_visible")):
            return _fail(f"toggle row missing critical HUD: {row.get('case_id')}", 7)
        if row.get("provider") == "Null" and bool(row.get("gaze_mechanics_active")):
            return _fail(f"Null provider row has active gaze mechanics: {row.get('case_id')}", 7)

    mechanics = matrix.get("mechanics")
    if not isinstance(mechanics, list):
        return _fail("toggle_matrix.json mechanics must be a list", 8)
    mechanic_ids = {entry.get("id") for entry in mechanics if isinstance(entry, dict)}
    if mechanic_ids != REQUIRED_MECHANICS:
        return _fail(f"mechanic set mismatch: {sorted(mechanic_ids)}", 8)

    stage3_artifacts = matrix.get("inputs", {}).get("stage3_artifacts")
    if not isinstance(stage3_artifacts, dict):
        return _fail("toggle_matrix.json inputs.stage3_artifacts must be object", 9)
    if set(stage3_artifacts) != REQUIRED_STAGE3_TYPES:
        return _fail(f"stage3 artifact types mismatch: {sorted(stage3_artifacts)}", 9)
    for artifact_type, artifact in stage3_artifacts.items():
        path_raw = artifact.get("path")
        sha_declared = artifact.get("sha256")
        if not isinstance(path_raw, str) or not isinstance(sha_declared, str):
            return _fail(f"invalid stage3 artifact entry: {artifact_type}", 9)
        path = Path(path_raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        if not path.exists():
            return _fail(f"missing stage3 artifact path: {path}", 9)
        sha_computed = _prefixed_sha256(path.read_bytes())
        if sha_declared != sha_computed:
            return _fail(
                f"stage3 artifact {artifact_type} sha mismatch declared={sha_declared} computed={sha_computed}",
                9,
            )

    checklist = checklist_path.read_text(encoding="utf-8")
    log_text = log_path.read_text(encoding="utf-8")
    for token in ["stage-4", "vertical_slice", "toggle_matrix", "null_provider"]:
        if token not in (checklist + "\n" + log_text + "\n" + matrix_path.read_text(encoding="utf-8")).lower():
            return _fail(f"stage-4 artifacts missing token: {token}", 10)

    for artifact_path in [checklist_path, log_path, matrix_path]:
        artifact_text = artifact_path.read_text(encoding="utf-8", errors="ignore").lower()
        for token in ARTIFACT_DENYLIST:
            if token in artifact_text:
                return _fail(f"{artifact_path.name} contains denylist token: {token}", 11)

    print("STAGE4_ARTIFACT_CHECK_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
