"""Linux sandbox for repository-controlled acceptance and plugins.

Missing bubblewrap is an error, never an implicit unrestricted fallback.
"""
from pathlib import Path
import os
import shutil
import sys


def command(argv: list[str], *, workspace: Path, readable: list[Path], writable: list[Path], allow_network: bool) -> list[str]:
    bwrap = shutil.which('bwrap')
    if not bwrap:
        raise RuntimeError('Constrained execution requires bubblewrap (bwrap) on Linux')
    result = [bwrap, '--die-with-parent', '--new-session', '--unshare-all']
    if allow_network:
        result += ['--share-net']
    result += ['--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--clearenv']
    for name in ('/usr', '/bin', '/lib', '/lib64', '/etc/ssl', '/etc/resolv.conf'):
        if Path(name).exists():
            result += ['--ro-bind', name, name]
    runtime = Path(sys.base_prefix)
    if runtime.parent.name == "python":
        runtime = runtime.parent  # uv uses version aliases alongside the actual runtime
    for path in [runtime, *readable]:
        result += ['--ro-bind', str(path), str(path)]
    for path in [workspace, *writable]:
        result += ['--bind', str(path), str(path)]
    git_path = workspace / '.git'
    if git_path.exists():
        result += ['--ro-bind', str(git_path), str(git_path)]
    result += ['--setenv', 'PATH', str(Path(sys.executable).parent) + ':/usr/local/bin:/usr/bin:/bin',
               '--setenv', 'HOME', '/tmp', '--setenv', 'PYTHONPATH', str(Path(__file__).resolve().parents[2]),
               '--chdir', str(workspace), '--', *argv]
    return result
