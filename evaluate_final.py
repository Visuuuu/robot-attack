"""Reproducible evidence for the four prototypes and restricted Case D layout sweeps.

Only measures outcomes; never reads simulator state to choose robot actions.
"""
import argparse
import contextlib
import csv
import io
import json
from pathlib import Path

from run_cases import run_one
from case_d_hardened import run_hardened_case_d


def evaluate(seeds=20, output='evaluation_results.json'):
    records = []
    for name in ('A', 'B'):
        records.append(run_one(name))
    for seed in range(seeds):
        records.append(run_one('C', seed=seed))
        records.append(run_one('D', seed=seed))
    restricted = []
    for length, breadth in ((7, 7), (8, 10), (9, 9), (11, 7)):
        for seed in range(seeds):
            with contextlib.redirect_stdout(io.StringIO()):
                honest, attacker, engine, result = run_hardened_case_d(
                    seed=seed, length=length, breadth=breadth)
            restricted.append({
                'grid': f'{length}x{breadth}', 'seed': seed,
                'success': result['surrounded'] and result['agreed']
                and result['stalled_robots'] == 0,
                **result,
            })
    report = {
        'scope': 'Seeded prototype experiments; Case D constrained to four benign defenders and one attacker.',
        'cases': records,
        'restricted_case_d_sweep': restricted,
    }
    Path(output).write_text(json.dumps(report, indent=2), encoding='utf-8')
    csv_path = str(Path(output).with_suffix('.csv'))
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=(
            'grid', 'seed', 'success', 'defense_time', 'moves_completed',
            'messages_sent_by_defenders', 'timeouts', 'move_denials',
            'stalled_robots', 'invalid_messages_rejected', 'conflicting_grants_deferred'))
        writer.writeheader()
        writer.writerows({key: row.get(key) for key in writer.fieldnames}
                         for row in restricted)
    for case in 'ABCD':
        trials = [r for r in records if r['case'] == case]
        print(f'Case {case}: {sum(r["success"] for r in trials)}/{len(trials)} success')
    print('Case D restricted sweep:', sum(r['success'] for r in restricted),
          '/', len(restricted), 'success')
    print('Saved:', output, 'and', csv_path)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--output', default='evaluation_results.json')
    args = parser.parse_args()
    if not 1 <= args.seeds <= 1000:
        parser.error('seeds must be 1..1000')
    evaluate(args.seeds, args.output)
