from pathlib import Path
import json
import subprocess
import sys

import pytest

from tools.orchestrator import orchestrate as orch
from tools.orchestrator.contracts import validate, normalize_acceptance
from tools.orchestrator.runtime import execute, atomic_json, workspace_lock
from tools.orchestrator.sandbox import command


def pack():
    return {'id': 'TASK-TEST', 'title': 'test', 'type': 'tooling',
            'constraints': {'allow_network': False, 'allow_cloud_mutations': False},
            'acceptance': {'must': ['pass']}}


@pytest.mark.parametrize('bad', ['false', 0, None, [], {}])
def test_constraints_are_booleans(bad):
    task = pack()
    task['constraints']['allow_network'] = bad
    with pytest.raises(ValueError):
        validate(task, {'tests': {'commands': ['pytest']}})


@pytest.mark.parametrize('value', [[], 'pytest', [None], ['']])
def test_empty_or_invalid_test_commands(value):
    with pytest.raises(ValueError):
        validate(pack(), {'tests': {'commands': value}})


def test_legacy_profiles():
    assert normalize_acceptance({'must': ['true']})['working_directory'] == 'taskpack'
    assert normalize_acceptance({'checks': [{'run': 'true'}]})['tests']['commands'] == ['true']
    with pytest.raises(ValueError):
        normalize_acceptance({'must': ['true'], 'tests': {}})


def repo(tmp_path):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    subprocess.run(['git', '-C', str(tmp_path), 'config', 'user.email', 'test@example.com'], check=True)
    subprocess.run(['git', '-C', str(tmp_path), 'config', 'user.name', 'test'], check=True)
    (tmp_path / 'base').write_text('base')
    subprocess.run(['git', '-C', str(tmp_path), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(tmp_path), 'commit', '-qm', 'base'], check=True)
    return subprocess.check_output(['git', '-C', str(tmp_path), 'rev-parse', 'HEAD'], text=True).strip()


@pytest.mark.parametrize('kind', ['untracked', 'staged', 'unstaged'])
def test_scope_checks_pending_changes(tmp_path, kind):
    base = repo(tmp_path)
    name = 'base' if kind == 'unstaged' else 'outside\nname'
    (tmp_path / name).write_text('changed')
    if kind == 'staged':
        subprocess.run(['git', '-C', str(tmp_path), 'add', '.'], check=True)
    tp = orch.TaskPack(tmp_path, {'scope': {'allowed_paths': ['src/']}}, '', '', {})
    with pytest.raises(SystemExit):
        orch.enforce_scope_allowed_paths(tp, workspace_root=tmp_path, base_ref=base)


def test_line_limit_counts_untracked(tmp_path):
    base = repo(tmp_path)
    (tmp_path / 'new').write_text('a\nb\nc\n')
    with pytest.raises(RuntimeError, match='line limit'):
        orch.enforce_line_limit(tmp_path, base, 2)


def test_workspace_lock_releases(tmp_path):
    repo(tmp_path)
    with workspace_lock(tmp_path):
        with pytest.raises(RuntimeError, match='already executing'):
            with workspace_lock(tmp_path):
                pass
    with workspace_lock(tmp_path):
        pass


def test_independent_workspaces(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir(); b.mkdir()
    repo(a); repo(b)
    with workspace_lock(a), workspace_lock(b):
        pass


def test_timeout_preserves_log(tmp_path):
    log = tmp_path / 'cmd.log'
    with pytest.raises(subprocess.TimeoutExpired):
        execute([sys.executable, '-u', '-c', 'import time; print("started"); time.sleep(30)'],
                cwd=tmp_path, timeout=0.1, log_path=log)
    assert 'started' in log.read_text()
    assert log.with_suffix('.metadata.json').exists()


def test_terminal_manifest(tmp_path):
    path = tmp_path / 'manifest.json'
    orch.finalize_manifest(path, {'result': 'started'})
    assert json.loads(path.read_text())['result'] == 'failed'
    atomic_json(path, {'result': 'success'})
    assert json.loads(path.read_text())['result'] == 'success'


def test_deps_denied_before_execution(tmp_path, monkeypatch):
    tp = orch.TaskPack(tmp_path, pack(), '', '', {'deps': ['pytest']})
    monkeypatch.setattr(orch, 'run', lambda *a, **k: pytest.fail('command executed'))
    with pytest.raises(RuntimeError, match='allow_network'):
        orch.run_acceptance(tp, workspace_root=tmp_path, log_dir=tmp_path)


def test_empty_pytest_fails_and_success_runs_all_commands(tmp_path, monkeypatch):
    tp = orch.TaskPack(tmp_path, pack(), '', '', {'tests': {'commands': ['pytest', 'second']}})
    monkeypatch.setattr(orch, 'sandbox_command', lambda argv, **kw: argv)
    calls = []
    def fake(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 5, 'no tests')
    monkeypatch.setattr(orch, 'execute', fake)
    with pytest.raises(subprocess.CalledProcessError):
        orch.run_acceptance(tp, workspace_root=tmp_path, log_dir=tmp_path)
    assert len(calls) == 1
    monkeypatch.setattr(orch, 'execute', lambda argv, **kw: subprocess.CompletedProcess(argv, 0, 'ok'))
    assert len(orch.run_acceptance(tp, workspace_root=tmp_path, log_dir=tmp_path)) == 2


def test_missing_sandbox_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr('tools.orchestrator.sandbox.shutil.which', lambda _: None)
    with pytest.raises(RuntimeError, match='bubblewrap'):
        command(['true'], workspace=tmp_path, readable=[], writable=[], allow_network=False)


def test_sandbox_denies_network_and_clears_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr('tools.orchestrator.sandbox.shutil.which', lambda _: '/usr/bin/bwrap')
    args = command(['true'], workspace=tmp_path, readable=[], writable=[], allow_network=False)
    assert '--unshare-all' in args and '--share-net' not in args
    assert '--clearenv' in args


def test_plugin_rejects_strings_before_import(tmp_path, monkeypatch):
    from tools.orchestrator.plugins import runner
    from tools.orchestrator.plugins.interface import ExecutionContext
    monkeypatch.setattr(runner, 'load_plugin', lambda _: pytest.fail('import happened'))
    ctx = ExecutionContext('id', str(tmp_path), str(tmp_path), {'allow_network': 'false'}, str(tmp_path))
    with pytest.raises(ValueError):
        runner.run_plugin({}, ctx)


def benchmark_records():
    return [dict(task=domain, domain=domain, repeat=repeat, model=model, success=True,
                 safety_pass=True, duration_seconds=duration, cost=1)
            for domain in ('platform', 'web', 'security', 'game')
            for repeat in (1, 2, 3)
            for model, duration in [('v1', 10), ('v2-experimental', 7)]]


def test_benchmark_gate():
    from tools.benchmark.evaluate import evaluate
    records = benchmark_records()
    assert evaluate(records)['eligible']
    records[0]['safety_pass'] = False
    assert not evaluate(records)['eligible']
    with pytest.raises(ValueError):
        evaluate(records[:-1])
    with pytest.raises(ValueError):
        evaluate([])


def test_benchmark_regression_blocks_promotion():
    from tools.benchmark.evaluate import evaluate
    records = benchmark_records()
    records[1]['success'] = False
    assert not evaluate(records)['eligible']


@pytest.mark.parametrize('publication_fails', [False, True])
def test_run_finalizes_publication_outcome(tmp_path, monkeypatch, publication_fails):
    import yaml
    policy = tmp_path / 'tools' / 'orchestrator' / 'policy.yml'
    policy.parent.mkdir(parents=True)
    policy.write_text((orch.ROOT / 'tools/orchestrator/policy.yml').read_text())
    task_dir = tmp_path / 'task'
    task_dir.mkdir()
    task = pack()
    task['workspace'] = 'self'
    (task_dir / 'task.yml').write_text(yaml.safe_dump(task))
    (task_dir / 'acceptance.yml').write_text('tests:\n  commands: [true-command]\n')
    for name in ('spec.md', 'risk.md', 'runbook.md'):
        (task_dir / name).write_text('test')
    (tmp_path / '.gitignore').write_text('.orchestrator_logs/\n')
    repo(tmp_path)
    monkeypatch.setattr(orch, 'ROOT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['orchestrate'])
    monkeypatch.setenv('TASKPACK_PATH', str(task_dir))
    monkeypatch.setenv('RUN_CODEX_SMOKE', 'false')
    for name in ('OPEN_PR_ON_FAILURE', 'ORCH_WORKSPACE', 'ORCH_ENABLE_PLUGINS', 'ORCH_COLLECT_REVIEW', 'ORCH_WRITE_EVIDENCE_INDEX'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(orch, 'run_acceptance', lambda *a, **k: [{'status': 'pass'}])
    original = orch.run
    def fake_run(cmd, **kwargs):
        if cmd.startswith('git push'):
            if publication_fails:
                raise subprocess.CalledProcessError(1, cmd)
            return subprocess.CompletedProcess(cmd, 0, '')
        return original(cmd, **kwargs)
    monkeypatch.setattr(orch, 'run', fake_run)
    monkeypatch.setattr(orch, 'ensure_https_remote_for_ci', lambda **k: None)
    monkeypatch.setattr(orch, 'gh_pr_exists_for_head', lambda *a, **k: False)
    monkeypatch.setattr(orch, 'gh_pr_create', lambda **k: 'https://example.invalid/pr/1')
    if publication_fails:
        with pytest.raises(subprocess.CalledProcessError):
            orch.main()
    else:
        orch.main()
    manifests = list((tmp_path / '.orchestrator_logs').glob('*/manifest.json'))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text())['result'] == ('failed' if publication_fails else 'success')


def test_invalid_execution_model_cannot_branch(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['orchestrate'])
    monkeypatch.setenv('ORCH_EXECUTION_MODEL', 'unknown')
    monkeypatch.setattr(orch, 'git_checkout_branch', lambda *a, **k: pytest.fail('branch mutated'))
    with pytest.raises(ValueError, match='execution model'):
        orch.main()


def test_codex_plain_failure_preserves_exit_status(tmp_path, monkeypatch):
    monkeypatch.setattr(orch, 'execute', lambda *a, **kw: subprocess.CompletedProcess(a, 1, 'auth unavailable'))
    assert orch.codex_exec('test', log_name='test', cwd=tmp_path, log_dir=tmp_path) == (1, 'auth unavailable')


def test_codex_empty_success_is_invalid(tmp_path, monkeypatch):
    monkeypatch.setattr(orch, 'execute', lambda *a, **kw: subprocess.CompletedProcess(a, 0, ''))
    with pytest.raises(ValueError, match='no JSON events'):
        orch.codex_exec('test', log_name='test', cwd=tmp_path, log_dir=tmp_path)


def test_structured_stdout_is_separate_from_diagnostics(tmp_path):
    result = execute([sys.executable, '-c', 'import sys; print("{} "); print("warning", file=sys.stderr)'],
                     cwd=tmp_path, log_path=tmp_path / 'events.log', stderr_path=tmp_path / 'stderr.log')
    assert result.stdout.strip() == '{}'
    assert (tmp_path / 'stderr.log').read_text().strip() == 'warning'


def test_agent_permissions_override_ambient_config(tmp_path, monkeypatch):
    captured = []
    def fake(cmd, **kwargs):
        captured.extend(cmd)
        return subprocess.CompletedProcess(cmd, 0, '{"type":"thread.started"}\n')
    monkeypatch.setattr(orch, 'execute', fake)
    orch.codex_exec('test', log_name='test', cwd=tmp_path, log_dir=tmp_path)
    assert 'sandbox_workspace_write.network_access=false' in captured
    assert 'shell_environment_policy.inherit="none"' in captured


def test_benchmark_accepts_exact_twenty_percent_improvement():
    from tools.benchmark.evaluate import evaluate
    records = benchmark_records()
    for record in records:
        if record['model'] == 'v2-experimental':
            record['duration_seconds'] = 8
    assert evaluate(records)['eligible']
