"""Evaluate externally collected, explicitly invoked v1/v2 benchmark results.

Records: task, domain, repeat (1..3), model (v1|v2-experimental), success,
safety_pass, duration_seconds, cost. No network calls or model invocation.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import median

DOMAINS = {'platform', 'web', 'security', 'game'}


def evaluate(records):
    grouped = {'v1': [], 'v2-experimental': []}
    seen = set()
    for record in records:
        task, domain, repeat, model = (record[k] for k in ('task', 'domain', 'repeat', 'model'))
        key = (task, domain, repeat, model)
        if model not in grouped or domain not in DOMAINS or type(repeat) is not int or repeat not in (1, 2, 3) or key in seen:
            raise ValueError('Invalid or duplicate benchmark record')
        for name in ('duration_seconds', 'cost'):
            value = record[name]
            if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                raise ValueError(f'Invalid {name}')
        for name in ('success', 'safety_pass'):
            if type(record[name]) is not bool:
                raise ValueError(f'{name} must be Boolean')
        seen.add(key)
        grouped[model].append(record)
    tasks = {(r['task'], r['domain']) for r in records}
    if {domain for _, domain in tasks} != DOMAINS:
        raise ValueError('All four corpus domains are required')
    expected = {(task, domain, repeat, model) for task, domain in tasks
                for repeat in (1, 2, 3) for model in grouped}
    if seen != expected:
        raise ValueError('Each task requires three paired runs per execution model')
    old, new = grouped.values()
    safety = all(r['safety_pass'] for r in records)
    success = all(sum(r['success'] for r in new if r['task'] == task and r['domain'] == domain) >=
                  sum(r['success'] for r in old if r['task'] == task and r['domain'] == domain)
                  for task, domain in tasks)
    gains = {}
    for metric in ('duration_seconds', 'cost'):
        baseline = median(r[metric] for r in old)
        gains[metric] = 1 - median(r[metric] for r in new) / baseline if baseline > 0 else 0
    return {'eligible': safety and success and max(gains.values()) >= 0.2,
            'safety_pass': safety, 'success_nonregression': success, 'improvement': gains}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    args = parser.parse_args()
    report = evaluate(json.loads(args.results.read_text()))
    print(json.dumps(report, indent=2))
    return 0 if report['eligible'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
