#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = ROOT / "taskpacks" / "tp-04-adapter" / "fixtures" / "adapter_fixtures.json"
ARTIFACT_DIR = ROOT / "artifacts" / "stage-3"

REQUIRED_REPORT_KEYS = {
    "schema_version",
    "stage",
    "deterministic",
    "generated_by",
    "inputs",
    "mapping_rules",
    "case_count",
    "rows",
    "all_expected_matched",
}

REQUIRED_ROW_KEYS = {
    "case_id",
    "source_stage2_case_id",
    "stage2_intents",
    "adapter_output",
    "expected_match",
}

REQUIRED_LOG_KEYWORDS = ["stage-3", "deterministic", "adapter", "null_output"]
PROHIBITED_LOG_PATTERNS = ["gaze_x=", "gaze_y=", "samples[", "time_series", "raw"]
SHA_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")
ARTIFACT_DENYLIST = [
    "gaze_x=",
    "gaze_y=",
    "samples[",
    "time_series",
    "time series",
    "raw",
]
REQUIRED_ARTIFACT_SCHEMAS = {
    "adapter_report.json": "stage3.adapter_report.v1",
    "aim_assist_metrics.json": "stage3.aim_assist_metrics.v1",
    "camera_offset_metrics.json": "stage3.camera_offset_metrics.v1",
    "interaction_metrics.json": "stage3.interaction_metrics.v1",
    "ui_state_transitions.json": "stage3.ui_state_transitions.v1",
}


def _prefixed_sha256(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _normalized_fixture_sha256(fixture: dict) -> str:
    canonical = dict(fixture)
    canonical["fixtures_sha256"] = ""
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _prefixed_sha256(payload.encode("utf-8"))


def main() -> int:
    report_path = ARTIFACT_DIR / "adapter_report.json"
    log_path = ARTIFACT_DIR / "adapter_runtime.log"

    required_paths = [ARTIFACT_DIR / name for name in REQUIRED_ARTIFACT_SCHEMAS] + [log_path]
    for p in required_paths:
        if not p.exists():
            print(f"FAIL missing {p}")
            return 2

    report = json.loads(report_path.read_text(encoding="utf-8"))
    missing = REQUIRED_REPORT_KEYS.difference(report.keys())
    if missing:
        print(f"FAIL adapter_report.json missing keys: {sorted(missing)}")
        return 3

    if report["schema_version"] != "stage3.adapter_report.v1":
        print("FAIL adapter_report.json schema_version must be stage3.adapter_report.v1")
        return 3

    if report["stage"] != "stage-3":
        print("FAIL adapter_report.json stage must be stage-3")
        return 3

    if not bool(report["deterministic"]):
        print("FAIL adapter_report.json deterministic must be true")
        return 3

    rows = report["rows"]
    if not isinstance(rows, list) or not rows:
        print("FAIL adapter_report.json rows must be a non-empty list")
        return 4

    for idx, row in enumerate(rows):
        if not REQUIRED_ROW_KEYS.issubset(row.keys()):
            print(f"FAIL row {idx} missing required keys")
            return 5

    if int(report["case_count"]) != len(rows):
        print("FAIL case_count does not match rows length")
        return 6

    for filename, schema_version in REQUIRED_ARTIFACT_SCHEMAS.items():
        artifact_path = ARTIFACT_DIR / filename
        payload = json.loads(artifact_path.read_text(encoding="utf-8"))
        if payload.get("schema_version") != schema_version:
            print(f"FAIL {filename} schema_version must be {schema_version}")
            return 6
        if payload.get("stage") != "stage-3":
            print(f"FAIL {filename} stage must be stage-3")
            return 6
        if not bool(payload.get("deterministic")):
            print(f"FAIL {filename} deterministic must be true")
            return 6
        if payload.get("generated_by") != "tp-04-adapter/tools/generate_stage3_artifacts.py":
            print(f"FAIL {filename} generated_by mismatch")
            return 6
        metric_rows = payload.get("rows")
        if not isinstance(metric_rows, list) or len(metric_rows) != len(rows):
            print(f"FAIL {filename} rows must match adapter_report row count")
            return 6

    aim_metrics = json.loads((ARTIFACT_DIR / "aim_assist_metrics.json").read_text(encoding="utf-8"))
    if any(float(row["aim_blend_weight"]) > float(aim_metrics["aim_blend_limit"]) for row in aim_metrics["rows"]):
        print("FAIL aim_assist_metrics.json contains blend weight above limit")
        return 6

    camera_metrics = json.loads((ARTIFACT_DIR / "camera_offset_metrics.json").read_text(encoding="utf-8"))
    if any(not bool(row["within_bounds"]) for row in camera_metrics["rows"]):
        print("FAIL camera_offset_metrics.json contains out-of-bounds offset")
        return 6

    ui_metrics = json.loads((ARTIFACT_DIR / "ui_state_transitions.json").read_text(encoding="utf-8"))
    if any(not bool(row["critical_hud_visible"]) for row in ui_metrics["rows"]):
        print("FAIL ui_state_transitions.json marks critical HUD not visible")
        return 6

    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    fixture_declared_sha = fixture.get("fixtures_sha256")
    fixture_computed_sha = _normalized_fixture_sha256(fixture)
    fixture_inputs = fixture.get("inputs")
    fixture_cases = fixture.get("cases")

    if not isinstance(fixture_declared_sha, str) or SHA_PATTERN.fullmatch(fixture_declared_sha) is None:
        print("FAIL fixture fixtures_sha256 must be sha256:<64-lowercase-hex>")
        return 7

    if fixture_declared_sha != fixture_computed_sha:
        print(
            "FAIL fixture fixtures_sha256 mismatch "
            f"declared={fixture_declared_sha} computed={fixture_computed_sha}"
        )
        return 7

    if not isinstance(fixture_inputs, dict):
        print("FAIL fixture inputs must be object")
        return 7
    if not isinstance(fixture_cases, list) or not fixture_cases:
        print("FAIL fixture cases must be a non-empty list")
        return 7

    inputs = report["inputs"]
    if not isinstance(inputs, dict):
        print("FAIL adapter_report.json inputs must be object")
        return 8

    if inputs.get("fixtures_sha256") != fixture_declared_sha:
        print("FAIL adapter_report.json inputs.fixtures_sha256 does not match fixtures file")
        return 8

    fixture_stage2_sha = fixture_inputs.get("stage2_report_sha256")
    if not isinstance(fixture_stage2_sha, str) or SHA_PATTERN.fullmatch(fixture_stage2_sha) is None:
        print("FAIL fixture inputs.stage2_report_sha256 must be sha256:<64-lowercase-hex>")
        return 8
    if inputs.get("stage2_report_sha256") != fixture_stage2_sha:
        print(
            "FAIL adapter_report.json inputs.stage2_report_sha256 does not match fixture inputs.stage2_report_sha256"
        )
        return 8

    stage2_report_path_raw = inputs.get("stage2_report_path")
    if not isinstance(stage2_report_path_raw, str):
        print("FAIL adapter_report.json inputs.stage2_report_path must be string")
        return 8

    stage2_report_path = Path(stage2_report_path_raw)
    if not stage2_report_path.is_absolute():
        stage2_report_path = Path.cwd() / stage2_report_path
    if not stage2_report_path.exists():
        print(f"FAIL missing stage-2 report path: {stage2_report_path}")
        return 8

    stage2_sha_computed = _prefixed_sha256(stage2_report_path.read_bytes())
    if inputs.get("stage2_report_sha256") != stage2_sha_computed:
        print(
            "FAIL adapter_report.json inputs.stage2_report_sha256 mismatch "
            f"declared={inputs.get('stage2_report_sha256')} computed={stage2_sha_computed}"
        )
        return 8

    if int(report["case_count"]) != len(fixture_cases):
        print("FAIL adapter_report.json case_count must equal len(fixtures.cases)")
        return 8

    fixture_case_ids: list[str] = []
    for idx, case in enumerate(fixture_cases):
        if not isinstance(case, dict):
            print(f"FAIL fixture case at index {idx} must be object")
            return 8
        case_id = case.get("case_id")
        if not isinstance(case_id, str) or not case_id:
            print(f"FAIL fixture case at index {idx} must define non-empty string case_id")
            return 8
        fixture_case_ids.append(case_id)

    if len(set(fixture_case_ids)) != len(fixture_case_ids):
        print("FAIL fixture cases contain duplicate case_id values")
        return 8

    report_case_ids: list[str] = []
    for idx, row in enumerate(rows):
        case_id = row.get("case_id")
        if not isinstance(case_id, str) or not case_id:
            print(f"FAIL row {idx} case_id must be non-empty string")
            return 8
        report_case_ids.append(case_id)

    if len(set(report_case_ids)) != len(report_case_ids):
        print("FAIL adapter_report.json rows contain duplicate case_id values")
        return 8

    missing_from_report = sorted(set(fixture_case_ids).difference(report_case_ids))
    extra_in_report = sorted(set(report_case_ids).difference(fixture_case_ids))
    if missing_from_report or extra_in_report:
        print("FAIL adapter_report.json case_id set must match fixtures case_id set exactly")
        print(f"missing_from_report={missing_from_report}")
        print(f"extra_in_report={extra_in_report}")
        return 8

    log_text = log_path.read_text(encoding="utf-8")
    lowered = log_text.lower()

    for keyword in REQUIRED_LOG_KEYWORDS:
        if keyword not in lowered:
            print(f"FAIL adapter_runtime.log missing keyword: {keyword}")
            return 9

    for token in PROHIBITED_LOG_PATTERNS:
        if token in lowered:
            print(f"FAIL adapter_runtime.log contains prohibited token: {token}")
            return 10

    # Enforce denylist directly in artifact checks so CI catches violations without external scans.
    for artifact_path in required_paths:
        artifact_text = artifact_path.read_text(encoding="utf-8", errors="ignore").lower()
        for token in ARTIFACT_DENYLIST:
            if token in artifact_text:
                print(f"FAIL {artifact_path.name} contains denylist token: {token}")
                return 11

    print("STAGE3_ARTIFACT_CHECK_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
