#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
REPO_ROOT = ROOT.parents[2]
UNREAL_ROOT = ROOT / "Unreal" / "fps-gaze-prototype" / "Source"
FIXTURE_PATH = ROOT / "taskpacks" / "tp-04-adapter" / "fixtures" / "adapter_fixtures.json"
ARTIFACT_DIR = ROOT / "artifacts" / "stage-3"

LOCKED_PREFIXES = [
    "solutions/game/fps-gaze-prototype/taskpacks/tp-02-provider/",
    "solutions/game/fps-gaze-prototype/taskpacks/tp-03-intent/",
    "solutions/game/fps-gaze-prototype/artifacts/stage-1/",
    "solutions/game/fps-gaze-prototype/artifacts/stage-2/",
]

FORBIDDEN_STAGE_CREEP_TERMS = [
    "dwell",
    "smoothing",
    "hysteresis",
    "history",
    "buffer",
    "time series",
    "calibration",
    "predict",
]

FORBIDDEN_GAMEPLAY_EFFECT_CALLS = [
    "applydamage(",
    "spawnactor(",
    "addtoviewport(",
    "setinputmode(",
    "openlevel(",
]

ALLOWED_STAGE3_CXX = {
    "GazeIntentAdapter.h",
    "GazeIntentAdapter.cpp",
    "GazeIntentAdapterTypes.h",
}

SHA_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")


def _scan_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _prefixed_sha256(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _normalized_fixture_sha256(fixture: dict) -> str:
    canonical = dict(fixture)
    canonical["fixtures_sha256"] = ""
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _prefixed_sha256(payload.encode("utf-8"))


def _git_changed_files() -> list[str]:
    out = subprocess.run(
        ["git", "status", "--porcelain"],
        check=True,
        cwd=REPO_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ).stdout
    changed: list[str] = []
    for line in out.splitlines():
        if not line.strip():
            continue
        changed.append(line[3:].strip())
    return changed


def _scan_forbidden_terms(paths: list[Path], failures: list[str]) -> None:
    for path in paths:
        if not path.exists() or not path.is_file():
            continue
        if path.name in {"check_stage3_boundaries.py", "check_stage3_artifacts.py"}:
            continue
        if path.suffix.lower() not in {".md", ".yml", ".yaml", ".json", ".py", ".h", ".hpp", ".cpp"}:
            continue

        lowered = _scan_text(path).lower()
        for token in FORBIDDEN_STAGE_CREEP_TERMS:
            if token in lowered:
                failures.append(f"forbidden stage-creep term '{token}' in {path.as_posix()}")


def _enforce_fixture_hash(failures: list[str]) -> None:
    if not FIXTURE_PATH.exists():
        failures.append(f"missing fixture: {FIXTURE_PATH.as_posix()}")
        return

    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if fixture.get("schema_version") != "stage3.adapter_fixtures.v1":
        failures.append("fixture schema_version must be stage3.adapter_fixtures.v1")
        return

    declared_sha = fixture.get("fixtures_sha256")
    if not isinstance(declared_sha, str) or SHA_PATTERN.fullmatch(declared_sha) is None:
        failures.append("fixture fixtures_sha256 must be sha256:<64-lowercase-hex>")
        return

    computed_sha = _normalized_fixture_sha256(fixture)
    if declared_sha != computed_sha:
        failures.append(
            "fixture fixtures_sha256 mismatch: "
            f"declared={declared_sha} computed={computed_sha}"
        )


def _enforce_artifact_provenance(failures: list[str]) -> None:
    expected_files = {
        "adapter_report.json",
        "adapter_runtime.log",
        "aim_assist_metrics.json",
        "camera_offset_metrics.json",
        "interaction_metrics.json",
        "ui_state_transitions.json",
    }
    if not ARTIFACT_DIR.exists():
        return

    actual_files = {p.name for p in ARTIFACT_DIR.iterdir() if p.is_file()}
    extras = sorted(actual_files.difference(expected_files))
    if extras:
        failures.append(f"artifacts/stage-3 contains unexpected files: {extras}")

    report_path = ARTIFACT_DIR / "adapter_report.json"
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            failures.append(f"unable to parse {report_path.as_posix()}: {exc}")
            report = None

        if isinstance(report, dict):
            if report.get("generated_by") != "tp-04-adapter/tools/generate_stage3_artifacts.py":
                failures.append(
                    "adapter_report.json missing generated_by=tp-04-adapter/tools/generate_stage3_artifacts.py"
                )

    log_path = ARTIFACT_DIR / "adapter_runtime.log"
    if log_path.exists():
        text = log_path.read_text(encoding="utf-8", errors="ignore")
        if "generated_by=tp-04-adapter/tools/generate_stage3_artifacts.py" not in text:
            failures.append(
                "adapter_runtime.log missing generated_by=tp-04-adapter/tools/generate_stage3_artifacts.py"
            )


def main() -> int:
    failures: list[str] = []

    changed_files = _git_changed_files()

    for changed in changed_files:
        for locked in LOCKED_PREFIXES:
            if changed.startswith(locked):
                failures.append(f"locked path modified: {changed}")

        if changed.startswith("solutions/game/fps-gaze-prototype/Unreal/fps-gaze-prototype/Content/"):
            failures.append(f"content change outside Stage-3 scope: {changed}")
        if "/Maps/" in changed or changed.endswith(".umap"):
            failures.append(f"maps change outside Stage-3 scope: {changed}")

    tp04_files = [p for p in (ROOT / "taskpacks" / "tp-04-adapter").rglob("*") if p.is_file()]
    _scan_forbidden_terms(tp04_files, failures)

    source_files = [p for p in UNREAL_ROOT.rglob("*") if p.suffix.lower() in {".h", ".hpp", ".cpp"}]
    stage3_cxx_files = [
        p for p in source_files if p.name in ALLOWED_STAGE3_CXX
    ]

    _scan_forbidden_terms(stage3_cxx_files, failures)

    for path in stage3_cxx_files:
        lowered = _scan_text(path).lower()
        for token in FORBIDDEN_GAMEPLAY_EFFECT_CALLS:
            if token in lowered:
                failures.append(f"forbidden gameplay effect call '{token}' in {path.as_posix()}")

    _enforce_fixture_hash(failures)
    _enforce_artifact_provenance(failures)

    if failures:
        print("FAIL stage-3 boundary check")
        for entry in failures:
            print(f" - {entry}")
        return 3

    print("STAGE3_BOUNDARY_CHECK_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
