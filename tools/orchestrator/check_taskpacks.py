"""Validate every platform pack; solution profiles have their own acceptance."""
from pathlib import Path
from tools.orchestrator.orchestrate import load_taskpack


def main():
    root = Path(__file__).resolve().parents[2]
    failures = []
    for task in sorted((root / 'taskpacks').glob('*/task.yml')):
        if task.parent.name == 'templates':
            continue
        try:
            load_taskpack(task.parent)
        except (ValueError, SystemExit, TypeError) as exc:
            failures.append(f'{task.parent.relative_to(root)}: {exc}')
    if failures:
        raise SystemExit('\n'.join(failures))
    print('All platform Task Packs validated')


if __name__ == '__main__':
    main()
