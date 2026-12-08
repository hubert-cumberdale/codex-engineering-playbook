# Platform modernization: development implementation

This document describes unreleased implementation changes. The released contract remains
v1.3.0; the project metadata now matches that baseline. No release tag is created.
The approved design is implemented through TASK-MODERNIZE-0001-platform.

## Local verification

Run `uv sync --locked --dev`, then `.venv/bin/python -m pytest -q`.
Default discovery covers platform, review, evidence, and Detection Strategy Generator suites.
CI runs those suites separately on Python 3.10 and 3.12. Engine runtime validation remains
solution-specific; generated game artifacts do not establish Unreal runtime correctness.
Host sandbox verification: `ORCH_TEST_SANDBOX=1 .venv/bin/python -m pytest -q tests/test_sandbox_integration.py`.
The dedicated CI sandbox job runs these checks without model credentials.
Run `.venv/bin/python -m tools.orchestrator.check_taskpacks` to validate all platform packs.
Solution-local Task Packs retain their separate contracts and acceptance commands.

## Execution and migration

Execution requires a clean Git workspace, a declared workspace and a valid Task Pack.
The orchestrator rejects dirty workspaces, unknown modes, non-Boolean permissions and
empty test commands before branching. Use `ORCH_WORKSPACE=playbook` for the playbook itself.
Registry acceptance is appended for managed repositories; the playbook uses its Task Pack
acceptance. Legacy `must` acceptance commands execute from the Task Pack directory;
legacy named `checks` and section-based commands execute from the workspace.

`MODE=safe` rejects declared network/cloud privileges. Privileged mode still requires
explicit Task Pack permission. Dependency installation requires network permission.
Acceptance commands and plugin import, construction and execution run in Linux bubblewrap
with a cleared environment, isolated namespaces, and writable workspace/evidence mounts.
Network is unavailable unless explicitly permitted. Bubblewrap and working user namespaces
are prerequisites; unsupported hosts fail closed. Plugins are trusted repository code;
the direct Python plugin API is not a sandbox and should not receive untrusted inputs.
The Codex CLI uses its native workspace-write sandbox (review uses read-only); no unrestricted
fallback is allowed. Model-service traffic and GitHub publication are control-plane operations.
Sandbox mounts do not authorize reading secrets stored inside the workspace.

`MAX_ATTEMPTS` defaults to policy.max_attempts_per_phase; repeated identical error tails
stop retries at the policy threshold. `MAX_CHANGED_LINES` defaults to 800 and covers pending,
committed and untracked changes. Binary modifications require a separately reviewed path.
Scope is checked before every orchestrator commit and publication. Git hooks are disabled
for orchestrator Git commands. Concurrent execution against one Git common directory fails;
different repositories may execute independently. Existing changes are never staged at startup.
`OPEN_PR_ON_FAILURE=true` is rejected: failed execution cannot publish partial work.

`ORCH_COMMAND_TIMEOUT` bounds each command (default 900 seconds). Timeout and interruption
kill its process group. Logs stream to disk; timing metadata accompanies command logs.
Run IDs use UUIDs. Manifest writes are atomic and completed runs receive a terminal status.
Failures before workspace/evidence setup can only report to stderr. SIGKILL or host loss cannot
run cleanup; a remaining `started` manifest is incomplete evidence, never success.
Schema-v1 index/report formats remain unchanged; new manifest fields are additive.

## Experimental v2

Select `ORCH_EXECUTION_MODEL=v2-experimental` explicitly. Default `v1` retains its five
phases. V2 executes one bounded implementation session, then independent deterministic
acceptance and an evidence-derived PR body. Set `ORCH_V2_REVIEW=1` for an additional
read-only review. `ORCH_MODEL` selects a model; the selected value is recorded in evidence.
Codex emits JSONL events, which the adapter validates separately from stderr diagnostics.
Explicit CLI configuration pins shell environment inheritance and task network permission. V2 is development-only and not a
promoted v2 release. It must not replace v1 defaults without the evaluation gate below.

## Evaluation and release gate

Collect paired runs against a fixed, reviewed corpus containing at least one task in each
of platform, web, security and game. Use three repetitions per task per model and retain
raw logs, source revisions, model/tool versions and deterministic acceptance results.
Suggested starting corpus: evidence CLI, static site build, CSV validation and headless game
contract tasks. Copy fixtures to disposable clean workspaces for every run.
Agent evaluation runs require an explicit invocation; routine CI uses fake adapters.
Run `python -m tools.benchmark.run_subscription --execute-subscription --evidence <directory>`
from the bootstrapped repository to execute the subscription-only pilot. It creates fresh
Git workspaces, requires defects to fail independent checks before repair, removes API keys
and cloud credentials from the child environment, and forces ChatGPT authentication.
Use `--limit-runs` for a smaller pilot and `--model` to pin a model for both protocols.
The default uses the installed CLI model selection. API authentication has no fallback.
The workflow CLI pin is aligned to the measured local CLI version, 0.174.0.

Evaluate the collected JSON array with
`python -m tools.benchmark.evaluate results.json`.
Each record contains `task`, `domain`, `repeat` (1–3), `model` (`v1` or
`v2-experimental`), Boolean `success` and `safety_pass`, and nonnegative numeric
`duration_seconds` and `cost`. Invalid, incomplete or duplicate runs are rejected.
Promotion requires all safety cases passing, no per-task success regression, and at least
20% median duration or cost improvement. This checker evaluates supplied evidence; reviewers
must verify that its inputs come from retained run artifacts. Synthetic test data is not
promotion evidence. The subscription-only pilot completed on 2026-12-08: 24 measured task runs / 72 agent
sessions, with all independent functional and scope checks passing. V1 median duration
was 153.2 seconds; v2 was 32.0 seconds (79.1% lower), with zero API spending. A separate
five-session harness pilot was excluded after generated bytecode was misclassified as
an out-of-scope change. Full logs and the executed driver are retained under
`.orchestrator_logs/benchmark-subscription-20261208-final/`; the portable
[benchmark report](evidence/benchmarks/subscription-pilot-2026-12-08.json) records all runs,
fixture fingerprints, token usage, and source revision.

This is an exploratory comparison of phase prompts and independent acceptance on four
small repair tasks. It does not measure full GitHub orchestration. The installed CLI's
default model selection was shared by both protocols but was not explicitly pinned.
The numerical gate passes on this corpus; v2 remains experimental pending broader,
model-pinned evaluation and an explicit major-release decision. Hosted CI results are
tracked on the draft PR and apply to the exact tested commit.

Release the enforcement corrections separately from new capabilities where practical.
Review additive capabilities as a minor release. Changes to the execution phase model
require a major release, explicit migration documentation and successful benchmark evidence.
Rollback selects v1 and reverts the development changes; evidence consumers need no migration.
