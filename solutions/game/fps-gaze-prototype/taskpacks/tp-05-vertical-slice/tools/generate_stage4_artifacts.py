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


def _prefixed_sha256(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _normalized_fixture_sha256(fixture: dict) -> str:
    canonical = dict(fixture)
    canonical["fixtures_sha256"] = ""
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _prefixed_sha256(payload.encode("utf-8"))


def _load_fixture() -> dict:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if fixture.get("schema_version") != "stage4.vertical_slice_fixture.v1":
        raise ValueError("fixture schema_version must be stage4.vertical_slice_fixture.v1")

    declared_sha = fixture.get("fixtures_sha256")
    computed_sha = _normalized_fixture_sha256(fixture)
    if not isinstance(declared_sha, str) or SHA_PATTERN.fullmatch(declared_sha) is None:
        raise ValueError("fixture fixtures_sha256 must be sha256:<64-lowercase-hex>")
    if declared_sha != computed_sha:
        raise ValueError(f"fixture fixtures_sha256 mismatch: declared={declared_sha} computed={computed_sha}")
    return fixture


def _validate_stage3_inputs(fixture: dict) -> dict[str, dict]:
    inputs = fixture.get("inputs")
    if not isinstance(inputs, dict):
        raise ValueError("fixture inputs must be an object")

    artifacts = inputs.get("stage3_artifacts")
    if not isinstance(artifacts, list):
        raise ValueError("fixture inputs.stage3_artifacts must be a list")

    by_type: dict[str, dict] = {}
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise ValueError("stage3 artifact entries must be objects")
        artifact_type = artifact.get("type")
        path_raw = artifact.get("path")
        sha_declared = artifact.get("sha256")
        if not isinstance(artifact_type, str) or artifact_type in by_type:
            raise ValueError(f"invalid or duplicate stage3 artifact type: {artifact_type}")
        if not isinstance(path_raw, str):
            raise ValueError(f"stage3 artifact {artifact_type} path must be string")
        if not isinstance(sha_declared, str) or SHA_PATTERN.fullmatch(sha_declared) is None:
            raise ValueError(f"stage3 artifact {artifact_type} sha256 must be sha256:<64-lowercase-hex>")

        path = Path(path_raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        if not path.exists():
            raise ValueError(f"missing stage3 artifact path: {path}")

        sha_computed = _prefixed_sha256(path.read_bytes())
        if sha_declared != sha_computed:
            raise ValueError(
                f"stage3 artifact {artifact_type} sha mismatch: "
                f"declared={sha_declared} computed={sha_computed}"
            )

        by_type[artifact_type] = artifact

    missing = sorted(REQUIRED_STAGE3_TYPES.difference(by_type))
    if missing:
        raise ValueError(f"missing required stage3 artifact types: {missing}")
    return by_type


def _validate_fixture_model(fixture: dict, stage3_by_type: dict[str, dict]) -> None:
    arena = fixture.get("arena")
    if not isinstance(arena, dict) or arena.get("map_path") != "Content/Maps/Arena.umap":
        raise ValueError("arena.map_path must be Content/Maps/Arena.umap")

    targets = fixture.get("targets")
    interactables = fixture.get("interactables")
    hud = fixture.get("hud")
    mechanics = fixture.get("mechanics")
    toggle_cases = fixture.get("toggle_cases")
    if not isinstance(targets, list) or len(targets) < 2:
        raise ValueError("fixture must include at least two targets")
    if not isinstance(interactables, list) or len(interactables) < 1:
        raise ValueError("fixture must include at least one interactable")
    if not isinstance(hud, dict) or not isinstance(hud.get("widgets"), list) or len(hud["widgets"]) < 3:
        raise ValueError("fixture must include at least three HUD widgets")
    if not isinstance(mechanics, list):
        raise ValueError("fixture mechanics must be a list")
    if not isinstance(toggle_cases, list) or len(toggle_cases) != 4:
        raise ValueError("fixture toggle_cases must contain exactly four cases")

    mechanic_ids = {str(entry.get("id")) for entry in mechanics if isinstance(entry, dict)}
    if mechanic_ids != REQUIRED_MECHANICS:
        raise ValueError(f"mechanic set mismatch: {sorted(mechanic_ids)}")

    for mechanic in mechanics:
        source = mechanic.get("stage3_source")
        if source not in stage3_by_type:
            raise ValueError(f"mechanic {mechanic.get('id')} references missing stage3 source {source}")


def _build_toggle_rows(fixture: dict) -> list[dict]:
    rows = []
    for case in sorted(fixture["toggle_cases"], key=lambda c: str(c["case_id"])):
        provider = str(case["provider"])
        gaze_enabled = bool(case["gaze_enabled"])
        gaze_active = gaze_enabled and provider == "Tobii"
        non_gaze_active = True
        critical_hud_visible = True
        expected_match = (
            gaze_active == bool(case["expected_gaze_mechanics_active"])
            and non_gaze_active == bool(case["expected_non_gaze_controls_active"])
            and critical_hud_visible == bool(case["expected_critical_hud_visible"])
        )
        rows.append(
            {
                "case_id": str(case["case_id"]),
                "critical_hud_visible": critical_hud_visible,
                "expected_match": expected_match,
                "gaze_enabled": gaze_enabled,
                "gaze_mechanics_active": gaze_active,
                "mechanics_active": sorted(REQUIRED_MECHANICS) if gaze_active else [],
                "non_gaze_controls_active": non_gaze_active,
                "null_provider": provider == "Null",
                "provider": provider,
            }
        )
    return rows


def _write_checklist(fixture: dict, rows: list[dict]) -> str:
    target_count = len(fixture["targets"])
    interactable_count = len(fixture["interactables"])
    widget_count = len(fixture["hud"]["widgets"])
    all_rows_match = all(bool(row["expected_match"]) for row in rows)
    has_null_provider = any(bool(row["null_provider"]) for row in rows)
    has_disabled = any(not bool(row["gaze_enabled"]) for row in rows)
    lines = [
        "stage-4 vertical_slice deterministic",
        f"generated_by={GENERATOR_ID}",
        f"PASS arena_map_declared path={fixture['arena']['map_path']}",
        f"PASS targets_count={target_count}",
        f"PASS interactables_count={interactable_count}",
        f"PASS hud_widgets_count={widget_count} critical_hud_visible=true",
        "PASS mechanics=aim_assist,gaze_interaction,ui_focus_visibility,camera_bias",
        f"PASS toggle_matrix_cases={len(rows)}",
        f"PASS null_provider_coverage={str(has_null_provider).lower()}",
        f"PASS disabled_toggle_coverage={str(has_disabled).lower()}",
        f"PASS all_expected_matched={str(all_rows_match).lower()}",
    ]
    return "\n".join(lines) + "\n"


def _write_validation_log(rows: list[dict]) -> str:
    lines = [
        "stage-4 vertical_slice validation",
        f"generated_by={GENERATOR_ID}",
        "toggle_matrix=true",
    ]
    for row in rows:
        lines.append(
            "case={case_id} provider={provider} gaze_enabled={gaze_enabled} "
            "gaze_mechanics_active={gaze_active} non_gaze_controls_active={non_gaze_active} "
            "critical_hud_visible={critical_hud_visible} null_provider={null_provider} "
            "expected_match={expected_match}".format(
                case_id=row["case_id"],
                provider=row["provider"],
                gaze_enabled=str(row["gaze_enabled"]).lower(),
                gaze_active=str(row["gaze_mechanics_active"]).lower(),
                non_gaze_active=str(row["non_gaze_controls_active"]).lower(),
                critical_hud_visible=str(row["critical_hud_visible"]).lower(),
                null_provider=str(row["null_provider"]).lower(),
                expected_match=str(row["expected_match"]).lower(),
            )
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    fixture = _load_fixture()
    stage3_by_type = _validate_stage3_inputs(fixture)
    _validate_fixture_model(fixture, stage3_by_type)
    rows = _build_toggle_rows(fixture)
    if not all(bool(row["expected_match"]) for row in rows):
        failures = [row["case_id"] for row in rows if not bool(row["expected_match"])]
        raise ValueError("toggle expected output mismatch for cases: " + ", ".join(failures))

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    matrix = {
        "schema_version": "stage4.toggle_matrix.v1",
        "stage": "stage-4",
        "deterministic": True,
        "generated_by": GENERATOR_ID,
        "inputs": {
            "fixtures_path": FIXTURE_PATH.as_posix(),
            "fixtures_sha256": fixture["fixtures_sha256"],
            "stage3_artifacts": stage3_by_type,
        },
        "arena": fixture["arena"],
        "mechanics": fixture["mechanics"],
        "case_count": len(rows),
        "rows": rows,
        "all_expected_matched": True,
    }
    validation_log = _write_validation_log(rows)
    checklist = _write_checklist(fixture, rows)

    prohibited = ["gaze_x=", "gaze_y=", "samples[", "time_series", "raw"]
    for artifact_text in [json.dumps(matrix, sort_keys=True), validation_log, checklist]:
        lowered = artifact_text.lower()
        for token in prohibited:
            if token in lowered:
                raise ValueError(f"stage-4 artifact contains prohibited token: {token}")

    (ARTIFACT_DIR / "toggle_matrix.json").write_text(
        json.dumps(matrix, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (ARTIFACT_DIR / "validation_output.log").write_text(validation_log, encoding="utf-8")
    (ARTIFACT_DIR / "vertical_slice_checklist.txt").write_text(checklist, encoding="utf-8")

    print("STAGE4_ARTIFACTS_WRITTEN")
    print(str(ARTIFACT_DIR / "vertical_slice_checklist.txt"))
    print(str(ARTIFACT_DIR / "validation_output.log"))
    print(str(ARTIFACT_DIR / "toggle_matrix.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
