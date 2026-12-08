"""Benchmark harness checks never invoke a model or require authentication."""
import os
import subprocess
import sys

import pytest

from tools.benchmark import run_subscription as benchmark


def test_subscription_environment_excludes_api_and_cloud_keys(monkeypatch):
    for key in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'GH_TOKEN', 'AWS_ACCESS_KEY_ID', 'CODEX_ACCESS_TOKEN'):
        monkeypatch.setenv(key, 'synthetic-test-marker')
    environment = benchmark.subscription_environment()
    assert not any(key in environment for key in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'GH_TOKEN', 'AWS_ACCESS_KEY_ID', 'CODEX_ACCESS_TOKEN'))
    assert environment['PATH'] == os.environ['PATH']


def test_subscription_execution_requires_explicit_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['benchmark', '--evidence', str(tmp_path / 'evidence')])
    monkeypatch.setattr(benchmark.subprocess, 'run', lambda *a, **k: pytest.fail('authentication or model call attempted'))
    with pytest.raises(SystemExit) as error:
        benchmark.main()
    assert error.value.code == 2
    assert not (tmp_path / 'evidence').exists()


@pytest.mark.parametrize('limit', ['0', '25'])
def test_invalid_run_limit_precedes_authentication(tmp_path, monkeypatch, limit):
    monkeypatch.setattr(sys, 'argv', ['benchmark', '--execute-subscription', '--evidence', str(tmp_path), '--limit-runs', limit])
    monkeypatch.setattr(benchmark.subprocess, 'run', lambda *a, **k: pytest.fail('authentication or model call attempted'))
    with pytest.raises(SystemExit) as error:
        benchmark.main()
    assert error.value.code == 2


@pytest.mark.parametrize('domain', sorted(benchmark.TASKS))
def test_each_corpus_defect_is_observable(tmp_path, domain):
    task, protected = benchmark.materialize(tmp_path / 'workspace', domain)
    assert 'tests/check.py' in protected
    environment = {'PATH': os.environ['PATH'], 'PYTHONPATH': str(task.path.parents[1] / 'src')}
    result = subprocess.run([sys.executable, 'tests/check.py'], cwd=task.path.parents[1], env=environment, capture_output=True, text=True)
    assert result.returncode != 0
    assert 'AssertionError' in result.stderr or 'TypeError' in result.stderr
