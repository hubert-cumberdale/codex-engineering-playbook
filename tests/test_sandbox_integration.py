"""Host tests: ORCH_TEST_SANDBOX=1 pytest tests/test_sandbox_integration.py.

Require Linux bubblewrap/user namespaces; no external service is contacted.
"""
import json
import os
from pathlib import Path
import sys

import pytest

from tools.orchestrator.runtime import atomic_json, execute
from tools.orchestrator.sandbox import command

pytestmark = pytest.mark.skipif(os.getenv('ORCH_TEST_SANDBOX') != '1', reason='explicit host sandbox verification')
ROOT = Path(__file__).resolve().parents[1]


def test_offline_namespace_and_environment(tmp_path, monkeypatch):
    monkeypatch.setenv('GH_TOKEN', 'synthetic-test-marker')
    script = """
import os, socket
assert 'GH_TOKEN' not in os.environ
assert set(os.listdir('/sys/class/net')) == {'lo'} if os.path.exists('/sys/class/net') else True
s = socket.socket()
s.settimeout(0.2)
assert s.connect_ex(('192.0.2.1', 443)) != 0
print('isolated')
"""
    args = command([sys.executable, '-c', script], workspace=tmp_path,
                   readable=[ROOT], writable=[], allow_network=False)
    result = execute(args, cwd=tmp_path)
    assert result.returncode == 0, result.stdout
    assert 'isolated' in result.stdout


def test_plugin_worker_inside_sandbox(tmp_path):
    request = tmp_path / 'request.json'
    artifacts = tmp_path / 'artifacts'
    artifacts.mkdir()
    constraints = {'allow_network': False, 'allow_cloud_mutations': False}
    atomic_json(request, {'task': {'plugin': 'solutions.security.echo.plugin:EchoPlugin', 'constraints': constraints},
                         'context': {'run_id': 'host-test', 'taskpack_path': str(tmp_path),
                                     'workspace_dir': str(tmp_path), 'artifact_dir': str(artifacts),
                                     'constraints': constraints}})
    args = command([sys.executable, '-m', 'tools.orchestrator.plugins.worker', str(request)],
                   workspace=tmp_path, readable=[ROOT], writable=[], allow_network=False)
    result = execute(args, cwd=tmp_path)
    assert result.returncode == 0, result.stdout
    assert json.loads((artifacts / 'plugin_result.json').read_text())['status'] == 'OK'
