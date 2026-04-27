#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
REPO_ROOT = ROOT.parents[2]
FIXTURE_PATH = ROOT / "taskpacks" / "tp-05-vertical-slice" / "fixtures" / "vertical_slice_fixture.json"
ARTIFACT_DIR = ROOT / "artifacts" / "stage-4"

LOCKED_PREFIXES = [
    "solutions/game/fps-gaze-prototype/taskpacks/tp-02-provider/",
    "solutions/game/fps-gaze-prototype/taskpacks/tp-03-intent/",
    "solutions/game/fps-gaze-prototype/taskpacks/tp-04-adapter/",
    "solutions/game/fps-gaze-prototype/artifacts/stage-1/",
    "solutions/game/fps-gaze-prototype/artifacts/stage-2/",
    "solutions/game/fps-gaze-prototype/artifacts/stage-3/",
]

FORBIDDEN_SOURCE_PREFIX = "solutions/game/fps-gaze-prototype/Unreal/fps-gaze-prototype/Source/"
FORBIDDEN_CONTENT_PREFIX = "solutions/game/fps-gaze-prototype/Unreal/fps-gaze-prototype/Content/"
EXPECTED_STAGE4_FILES = {
    "toggle_matrix.json",
    "validation_output.log",
    "vertical_slice_checklist.txt",
}
SHA_PATTERN = re.compile(r"sha256:[0-9a-f]{64}")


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


def _enforce_fixture_hash(failures: list[str]) -> None:
    if not FIXTURE_PATH.exists():
        failures.append(f"missing fixture: {FIXTURE_PATH.as_posix()}")
        return
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if fixture.get("schema_version") != "stage4.vertical_slice_fixture.v1":
        failures.append("fixture schema_version must be stage4.vertical_slice_fixture.v1")
        return
    declared_sha = fixture.get("fixtures_sha256")
    if not isinstance(declared_sha, str) or SHA_PATTERN.fullmatch(declared_sha) is None:
        failures.append("fixture fixtures_sha256 must be sha256:<64-lowercase-hex>")
        return
    computed_sha = _normalized_fixture_sha256(fixture)
    if declared_sha != computed_sha:
        failures.append(f"fixture fixtures_sha256 mismatch: declared={declared_sha} computed={computed_sha}")


def _enforce_artifact_set(failures: list[str]) -> None:
    if not ARTIFACT_DIR.exists():
        return
    actual_files = {p.name for p in ARTIFACT_DIR.iterdir() if p.is_file()}
    extras = sorted(actual_files.difference(EXPECTED_STAGE4_FILES))
    if extras:
        failures.append(f"artifacts/stage-4 contains unexpected files: {extras}")


def main() -> int:
    failures: list[str] = []
    changed_files = _git_changed_files()

    for changed in changed_files:
        for locked in LOCKED_PREFIXES:
            if changed.startswith(locked):
                failures.append(f"locked prior-stage path modified: {changed}")
        if changed.startswith(FORBIDDEN_SOURCE_PREFIX):
            failures.append(f"source change outside Stage-4 evidence scope: {changed}")
        if changed.startswith(FORBIDDEN_CONTENT_PREFIX) or "/Maps/" in changed or changed.endswith(".umap"):
            failures.append(f"content or map change outside deterministic Stage-4 evidence scope: {changed}")

    _enforce_fixture_hash(failures)
    _enforce_artifact_set(failures)

    if failures:
        print("FAIL stage-4 boundary check")
        for entry in failures:
            print(f" - {entry}")
        return 3

    print("STAGE4_BOUNDARY_CHECK_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
