#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = ROOT / "taskpacks" / "tp-04-adapter" / "fixtures" / "adapter_fixtures.json"
ARTIFACT_DIR = ROOT / "artifacts" / "stage-3"
GENERATOR_ID = "tp-04-adapter/tools/generate_stage3_artifacts.py"

SHA_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")
AIM_BLEND_LIMIT = 0.18
CAMERA_YAW_LIMIT_DEGREES = 0.35
CAMERA_PITCH_LIMIT_DEGREES = 0.08


def _prefixed_sha256(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _normalized_fixture_sha256(fixture: dict) -> str:
    canonical = dict(fixture)
    canonical["fixtures_sha256"] = ""
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _prefixed_sha256(payload.encode("utf-8"))


def _load_fixture() -> dict:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    if fixture.get("schema_version") != "stage3.adapter_fixtures.v1":
        raise ValueError("fixture schema_version must be stage3.adapter_fixtures.v1")

    declared_sha = fixture.get("fixtures_sha256")
    computed_sha = _normalized_fixture_sha256(fixture)
    if not isinstance(declared_sha, str):
        raise ValueError("fixture must include string fixtures_sha256")
    if SHA_PATTERN.fullmatch(declared_sha) is None:
        raise ValueError("fixture fixtures_sha256 must be sha256:<64-lowercase-hex>")
    if declared_sha != computed_sha:
        raise ValueError(f"fixture fixtures_sha256 mismatch: declared={declared_sha} computed={computed_sha}")

    return fixture


def _map_adapter_output(stage2_intents: dict) -> dict:
    ui_focus_zone_id = stage2_intents["ui_focus_zone_id"]
    interact_target_id = stage2_intents["interact_intent_target_id"]
    aim_target_id = stage2_intents["aim_intent_target_id"]
    tie_break = stage2_intents["tie_break"]
    ui_active = ui_focus_zone_id is not None
    aim_active = aim_target_id is not None and not ui_active
    interact_active = interact_target_id is not None and not ui_active
    hud_visibility_state = _hud_visibility_state(ui_focus_zone_id)
    camera_active = aim_active
    common_output = {
        "aim_blend_weight": AIM_BLEND_LIMIT if aim_active else 0.0,
        "aim_target_id": aim_target_id if aim_active else None,
        "camera_pitch_bias_degrees": CAMERA_PITCH_LIMIT_DEGREES if camera_active else 0.0,
        "camera_yaw_bias_degrees": CAMERA_YAW_LIMIT_DEGREES if camera_active else 0.0,
        "critical_hud_visible": True,
        "hud_visibility_state": hud_visibility_state,
        "interaction_confirm_enabled": interact_active,
        "tie_break": tie_break,
    }

    if ui_focus_zone_id is not None:
        return common_output | {
            "highlight_target_id": None,
            "ui_focus_zone_id": ui_focus_zone_id,
            "reticle_mode": "ui",
        }

    if interact_target_id is not None:
        return common_output | {
            "highlight_target_id": interact_target_id,
            "ui_focus_zone_id": None,
            "reticle_mode": "world",
        }

    if aim_target_id is not None:
        return common_output | {
            "highlight_target_id": aim_target_id,
            "ui_focus_zone_id": None,
            "reticle_mode": "world",
        }

    return common_output | {
        "highlight_target_id": None,
        "ui_focus_zone_id": None,
        "reticle_mode": "default",
    }


def _hud_visibility_state(ui_focus_zone_id: str | None) -> str:
    if ui_focus_zone_id == "HUD.CenterReticle":
        return "reticle_focus"
    if ui_focus_zone_id == "HUD.NavBar":
        return "navigation_focus"
    if ui_focus_zone_id is not None:
        return "hud_focus"
    return "standard"


def _aim_error_degrees(row: dict) -> float:
    return 6.0 if row["adapter_output"]["aim_target_id"] is not None else 0.0


def _build_aim_assist_metrics(rows: list[dict]) -> dict:
    metric_rows = []
    for row in rows:
        adapter_output = row["adapter_output"]
        input_error = _aim_error_degrees(row)
        blend_weight = float(adapter_output["aim_blend_weight"])
        output_error = round(input_error * (1.0 - blend_weight), 3)
        metric_rows.append(
            {
                "aim_assist_active": adapter_output["aim_target_id"] is not None,
                "aim_blend_weight": blend_weight,
                "aim_intent_target_id": adapter_output["aim_target_id"],
                "blend_delta_degrees": round(input_error - output_error, 3),
                "case_id": row["case_id"],
                "input_error_degrees": input_error,
                "output_error_degrees": output_error,
                "ui_focus_zone_id": adapter_output["ui_focus_zone_id"],
            }
        )

    return {
        "schema_version": "stage3.aim_assist_metrics.v1",
        "stage": "stage-3",
        "deterministic": True,
        "generated_by": GENERATOR_ID,
        "aim_blend_limit": AIM_BLEND_LIMIT,
        "case_count": len(metric_rows),
        "rows": metric_rows,
    }


def _build_interaction_metrics(rows: list[dict]) -> dict:
    metric_rows = []
    previous_highlight: str | None = None
    for row in rows:
        adapter_output = row["adapter_output"]
        highlight_target = adapter_output["highlight_target_id"]
        metric_rows.append(
            {
                "case_id": row["case_id"],
                "confirm_enabled": bool(adapter_output["interaction_confirm_enabled"]),
                "highlight_changed": previous_highlight != highlight_target,
                "highlight_target_id": highlight_target,
                "previous_highlight_target_id": previous_highlight,
                "state_transition": "{previous}->{current}".format(
                    previous=previous_highlight if previous_highlight is not None else "null",
                    current=highlight_target if highlight_target is not None else "null",
                ),
            }
        )
        previous_highlight = highlight_target

    return {
        "schema_version": "stage3.interaction_metrics.v1",
        "stage": "stage-3",
        "deterministic": True,
        "generated_by": GENERATOR_ID,
        "case_count": len(metric_rows),
        "rows": metric_rows,
    }


def _build_ui_state_transitions(rows: list[dict]) -> dict:
    metric_rows = []
    previous_state = "standard"
    for row in rows:
        adapter_output = row["adapter_output"]
        current_state = adapter_output["hud_visibility_state"]
        metric_rows.append(
            {
                "case_id": row["case_id"],
                "critical_hud_visible": bool(adapter_output["critical_hud_visible"]),
                "previous_visibility_state": previous_state,
                "state_changed": previous_state != current_state,
                "ui_focus_zone_id": adapter_output["ui_focus_zone_id"],
                "visibility_state": current_state,
            }
        )
        previous_state = current_state

    return {
        "schema_version": "stage3.ui_state_transitions.v1",
        "stage": "stage-3",
        "deterministic": True,
        "generated_by": GENERATOR_ID,
        "case_count": len(metric_rows),
        "rows": metric_rows,
    }


def _build_camera_offset_metrics(rows: list[dict]) -> dict:
    metric_rows = []
    for row in rows:
        adapter_output = row["adapter_output"]
        yaw_delta = float(adapter_output["camera_yaw_bias_degrees"])
        pitch_delta = float(adapter_output["camera_pitch_bias_degrees"])
        metric_rows.append(
            {
                "aim_intent_target_id": adapter_output["aim_target_id"],
                "camera_bias_active": yaw_delta != 0.0 or pitch_delta != 0.0,
                "case_id": row["case_id"],
                "pitch_delta_degrees": pitch_delta,
                "within_bounds": (
                    abs(yaw_delta) <= CAMERA_YAW_LIMIT_DEGREES
                    and abs(pitch_delta) <= CAMERA_PITCH_LIMIT_DEGREES
                ),
                "yaw_delta_degrees": yaw_delta,
            }
        )

    return {
        "schema_version": "stage3.camera_offset_metrics.v1",
        "stage": "stage-3",
        "deterministic": True,
        "generated_by": GENERATOR_ID,
        "camera_pitch_limit_degrees": CAMERA_PITCH_LIMIT_DEGREES,
        "camera_yaw_limit_degrees": CAMERA_YAW_LIMIT_DEGREES,
        "case_count": len(metric_rows),
        "rows": metric_rows,
    }


def main() -> int:
    fixture = _load_fixture()
    inputs = fixture.get("inputs")
    if not isinstance(inputs, dict):
        raise ValueError("fixture inputs must be an object")

    stage2_report_path_raw = inputs.get("stage2_report_path")
    stage2_report_sha_declared = inputs.get("stage2_report_sha256")
    if not isinstance(stage2_report_path_raw, str):
        raise ValueError("fixture inputs.stage2_report_path must be string")
    if not isinstance(stage2_report_sha_declared, str) or SHA_PATTERN.fullmatch(stage2_report_sha_declared) is None:
        raise ValueError("fixture inputs.stage2_report_sha256 must be sha256:<64-lowercase-hex>")

    stage2_report_path = Path(stage2_report_path_raw)
    if not stage2_report_path.is_absolute():
        stage2_report_path = Path.cwd() / stage2_report_path
    if not stage2_report_path.exists():
        raise ValueError(f"missing stage-2 report path: {stage2_report_path}")

    stage2_report_bytes = stage2_report_path.read_bytes()
    stage2_report_sha_computed = _prefixed_sha256(stage2_report_bytes)
    if stage2_report_sha_declared != stage2_report_sha_computed:
        raise ValueError(
            "stage-2 report sha mismatch: "
            f"declared={stage2_report_sha_declared} computed={stage2_report_sha_computed}"
        )

    stage2_report = json.loads(stage2_report_bytes.decode("utf-8"))
    stage2_rows = stage2_report.get("rows")
    if not isinstance(stage2_rows, list):
        raise ValueError("stage-2 report rows must be a list")
    stage2_case_ids = {str(row.get("case_id")) for row in stage2_rows}

    cases = fixture.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("fixture cases must be a non-empty list")

    rows = []
    failures: list[str] = []

    for case in sorted(cases, key=lambda c: str(c["case_id"])):
        case_id = str(case["case_id"])
        source_stage2_case_id = case.get("source_stage2_case_id")
        if source_stage2_case_id is not None and str(source_stage2_case_id) not in stage2_case_ids:
            raise ValueError(f"case {case_id} references unknown source_stage2_case_id={source_stage2_case_id}")

        stage2_intents = case.get("stage2_intents")
        expect = case.get("expect_adapter_output")
        if not isinstance(stage2_intents, dict):
            raise ValueError(f"case {case_id} missing object stage2_intents")
        if not isinstance(expect, dict):
            raise ValueError(f"case {case_id} missing object expect_adapter_output")

        required_input_keys = {
            "ui_focus_zone_id",
            "aim_intent_target_id",
            "interact_intent_target_id",
            "reason_code",
            "tie_break",
        }
        missing_input = sorted(required_input_keys.difference(stage2_intents.keys()))
        if missing_input:
            raise ValueError(f"case {case_id} stage2_intents missing keys: {missing_input}")

        adapter_output = _map_adapter_output(stage2_intents)
        expected_match = (
            adapter_output["highlight_target_id"] == expect.get("highlight_target_id")
            and adapter_output["ui_focus_zone_id"] == expect.get("ui_focus_zone_id")
            and adapter_output["reticle_mode"] == expect.get("reticle_mode")
            and adapter_output["tie_break"] == expect.get("tie_break")
        )

        if not expected_match:
            failures.append(case_id)

        rows.append(
            {
                "case_id": case_id,
                "source_stage2_case_id": source_stage2_case_id,
                "stage2_intents": {
                    "ui_focus_zone_id": stage2_intents["ui_focus_zone_id"],
                    "aim_intent_target_id": stage2_intents["aim_intent_target_id"],
                    "interact_intent_target_id": stage2_intents["interact_intent_target_id"],
                    "reason_code": stage2_intents["reason_code"],
                    "tie_break": stage2_intents["tie_break"],
                },
                "adapter_output": adapter_output,
                "expected_match": expected_match,
            }
        )

    if failures:
        raise ValueError("fixture expected output mismatch for cases: " + ", ".join(failures))

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    report = {
        "schema_version": "stage3.adapter_report.v1",
        "stage": "stage-3",
        "deterministic": True,
        "generated_by": GENERATOR_ID,
        "inputs": {
            "fixtures_path": FIXTURE_PATH.as_posix(),
            "fixtures_sha256": fixture["fixtures_sha256"],
            "stage2_report_path": stage2_report_path_raw,
            "stage2_report_sha256": stage2_report_sha_computed,
        },
        "mapping_rules": {
            "aim_assist": "bounded_blend_when_aim_target_and_no_ui_focus",
            "camera": "bounded_bias_when_aim_target_and_no_ui_focus",
            "interaction": "confirm_enabled_when_interact_target_and_no_ui_focus",
            "ui_priority": "ui_focus_over_world",
            "world_priority": "interact_then_aim",
            "default_mode": "reticle_default_when_all_null",
        },
        "case_count": len(rows),
        "rows": rows,
        "all_expected_matched": True,
    }

    log_lines = [
        "stage-3 adapter deterministic",
        f"generated_by={GENERATOR_ID}",
        "null_output=true",
    ]

    for row in rows:
        adapter_output = row["adapter_output"]
        stage2_intents = row["stage2_intents"]
        log_lines.append(
            "case={case_id} source_stage2_case_id={source} reticle_mode={reticle_mode} highlight={highlight} ui_focus={ui_focus} tie_break={tie_break} reason_code={reason_code} expected_match={expected_match}".format(
                case_id=row["case_id"],
                source=row["source_stage2_case_id"] if row["source_stage2_case_id"] is not None else "null",
                reticle_mode=adapter_output["reticle_mode"],
                highlight=adapter_output["highlight_target_id"] if adapter_output["highlight_target_id"] is not None else "null",
                ui_focus=adapter_output["ui_focus_zone_id"] if adapter_output["ui_focus_zone_id"] is not None else "null",
                tie_break=adapter_output["tie_break"],
                reason_code=stage2_intents["reason_code"],
                expected_match=str(row["expected_match"]).lower(),
            )
        )

    runtime_log = "\n".join(log_lines) + "\n"
    lowered = runtime_log.lower()
    prohibited = ["gaze_x=", "gaze_y=", "samples[", "time_series", "raw"]
    for token in prohibited:
        if token in lowered:
            raise ValueError(f"adapter_runtime.log contains prohibited token: {token}")

    (ARTIFACT_DIR / "adapter_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (ARTIFACT_DIR / "adapter_runtime.log").write_text(runtime_log, encoding="utf-8")

    metric_artifacts = {
        "aim_assist_metrics.json": _build_aim_assist_metrics(rows),
        "camera_offset_metrics.json": _build_camera_offset_metrics(rows),
        "interaction_metrics.json": _build_interaction_metrics(rows),
        "ui_state_transitions.json": _build_ui_state_transitions(rows),
    }
    for filename, payload in metric_artifacts.items():
        (ARTIFACT_DIR / filename).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    print("STAGE3_ARTIFACTS_WRITTEN")
    print(str(ARTIFACT_DIR / "adapter_report.json"))
    print(str(ARTIFACT_DIR / "adapter_runtime.log"))
    for filename in sorted(metric_artifacts):
        print(str(ARTIFACT_DIR / filename))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
