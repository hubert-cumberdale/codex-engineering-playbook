"""Plugin subprocess entry point; all import side effects stay inside its sandbox."""
import json
from pathlib import Path
import sys
from .interface import ExecutionContext
from .runner import run_plugin


def main():
    data = json.loads(Path(sys.argv[1]).read_text())
    context = ExecutionContext(**data['context'])
    run_plugin(data['task'], context)


if __name__ == '__main__':
    main()
