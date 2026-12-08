"""Bounded processes, atomic evidence and workspace exclusion (POSIX hosts)."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time


def atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f'.{path.name}.')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(data, stream, indent=2)
            stream.write('\n')
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@contextlib.contextmanager
def workspace_lock(root: Path):
    # Git common-dir coordinates linked worktrees too. Never unlink a lock inode.
    common = subprocess.check_output(['git', 'rev-parse', '--git-common-dir'], cwd=root, text=True).strip()
    lock_path = (root / common).resolve() / 'orchestrator.lock'
    with lock_path.open('a') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f'Workspace already executing: {root}') from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def execute(cmd, *, cwd: Path, timeout: int = 900, log_path: Path | None = None, stderr_path: Path | None = None):
    """Stream to disk; kill the process group on timeout or interruption."""
    if timeout <= 0:
        raise ValueError("Command timeout must be positive")
    proc = None
    started = time.monotonic()
    with contextlib.ExitStack() as files, tempfile.TemporaryFile(mode='w+') as temporary:
        stream = log_path.open('w+') if log_path else temporary
        diagnostics = files.enter_context(stderr_path.open('w')) if stderr_path else subprocess.STDOUT
        try:
            proc = subprocess.Popen(cmd, cwd=cwd, shell=isinstance(cmd, str), text=True,
                                    stdout=stream, stderr=diagnostics, start_new_session=True)
            try:
                proc.wait(timeout=timeout)
            except BaseException:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass  # The process may exit at the timeout boundary.
                proc.wait()
                raise
            stream.seek(0)
            output = stream.read()
            return subprocess.CompletedProcess(cmd, proc.returncode, output)
        finally:
            if log_path:
                stream.close()
            # Timings sit beside command logs without changing existing log consumers.
            if log_path:
                atomic_json(log_path.with_suffix('.metadata.json'),
                            {'duration_seconds': time.monotonic() - started,
                             'exit_code': proc.returncode if proc is not None else None})
