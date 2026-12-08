"""Shared platform Task Pack validation; solution profiles remain independent."""
from __future__ import annotations
import re


def validate(task: dict, acceptance: dict) -> None:
    if not isinstance(task, dict) or not isinstance(acceptance, dict):
        raise ValueError('task and acceptance must be mappings')
    if not isinstance(task.get('id'), str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', task['id']):
        raise ValueError('task.id must be a safe identifier')
    for field in ('title', 'type'):
        if not isinstance(task.get(field), str) or not task[field].strip():
            raise ValueError(f'task.{field} must be a non-empty string')
    constraints = task.get('constraints')
    if not isinstance(constraints, dict):
        raise ValueError('constraints must be a mapping')
    for key in ('allow_network', 'allow_cloud_mutations'):
        if type(constraints.get(key)) is not bool:
            raise ValueError(f'constraints.{key} must be a Boolean')
    if not isinstance(task.get('acceptance'), dict) or not task['acceptance'].get('must'):
        raise ValueError('task.acceptance.must is required')
    for key in ('deps',):
        strings(acceptance.get(key, []), key)
    count = 0
    for section in ('format', 'lint', 'tests'):
        value = acceptance.get(section, {})
        if not isinstance(value, dict):
            raise ValueError(f'{section} must be a mapping')
        commands = value.get('commands', [])
        strings(commands, f'{section}.commands')
        count += len(commands)
    if not count or not acceptance.get('tests', {}).get('commands'):
        raise ValueError('required test commands must not be empty')
    for parent, key in (('scope', 'allowed_paths'), ('docs', 'required')):
        value = task.get(parent, {})
        if not isinstance(value, dict):
            raise ValueError(f'{parent} must be a mapping')
        paths = value.get(key, [])
        strings(paths, f'{parent}.{key}')
        for path in paths:
            if path.startswith('/') or '..' in path.split('/') or '\\' in path:
                raise ValueError(f'{parent}.{key} requires repository-relative paths')


def strings(value, label):
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError(f'{label} must be a list of non-empty strings')


def normalize_acceptance(data: dict) -> dict:
    """Legacy packs declare executable `must` or named `checks` explicitly."""
    if not isinstance(data, dict):
        raise ValueError('acceptance must be a mapping')
    if 'must' in data:
        if any(k in data for k in ('checks', 'tests', 'format', 'lint')):
            raise ValueError('Ambiguous acceptance profiles')
        strings(data['must'], 'must')
        return {'tests': {'commands': data['must']}, 'working_directory': 'taskpack'}
    if 'checks' in data:
        if any(k in data for k in ('tests', 'format', 'lint')):
            raise ValueError('Ambiguous acceptance profiles')
        if not isinstance(data['checks'], list) or any(not isinstance(c, dict) for c in data['checks']):
            raise ValueError('checks must be a list of mappings')
        commands = [c.get('run') for c in data['checks']]
        strings(commands, 'checks.run')
        return {'tests': {'commands': commands}}
    return data
