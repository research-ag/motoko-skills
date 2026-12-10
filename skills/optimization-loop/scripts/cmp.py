#!/usr/bin/env python3
"""Compares two bench runs saved by bench.sh (`mops bench --save` JSON).

Usage: cmp.py <tag-a> <tag-b> [bench...] [--all] [--metric instructions,rts_heap_size]

<tag> is a directory under $PERF_WORK/results/ (or any path) holding <Bench>.bench.json
files. Without bench names, every file present in both is compared. One line
per bench, metric and row: each column as change in percent from a to b, heap
also with the byte difference. Rows whose cells are all unchanged are left
out unless --all is given.
"""
import json
import os
import sys

W = os.environ.get('PERF_WORK') or os.path.join(
    os.environ.get('XDG_CACHE_HOME', os.path.expanduser('~/.cache')),
    'motoko-optimization-loop',
    os.path.basename(os.environ.get('PERF_REPO') or os.getcwd()))
SHORT = {'instructions': 'Inst', 'rts_heap_size': 'Heap'}


def load_dir(tag):
    d = tag if os.path.isdir(tag) else os.path.join(W, 'results', tag)
    if not os.path.isdir(d):
        sys.exit(f'no results directory {d}')
    return d


def load(path):
    with open(path) as f:
        data = json.load(f)
    rows = {}
    for key, cell in data['results']:
        row, col = key.rsplit(':', 1)
        rows.setdefault(row, {})[col] = cell
    return data, rows


def fmt(metric, a, b):
    if a == b:
        return '0%'
    pct = f'{(b - a) / a * 100:+.1f}%' if a else 'new'
    if metric == 'instructions':
        return pct
    return f'{pct}({b - a:+d}B)'


def main(argv):
    flags = [x for x in argv if x.startswith('--')]
    args = [x for x in argv if not x.startswith('--')]
    show_all = '--all' in flags
    metrics = ['instructions', 'rts_heap_size']
    for i, x in enumerate(argv):
        if x == '--metric':
            metrics = argv[i + 1].split(',')
            args.remove(argv[i + 1])
    if len(args) < 2:
        sys.exit(__doc__)
    da, db = load_dir(args[0]), load_dir(args[1])
    wanted = args[2:]
    names = sorted(set(os.listdir(da)) & set(os.listdir(db)))
    names = [n for n in names if n.endswith('.json')]
    if wanted:
        names = [n for n in names if n.removesuffix('.bench.json') in wanted]
        missing = set(wanted) - {n.removesuffix('.bench.json') for n in names}
        if missing:
            sys.exit(f'not in both runs: {", ".join(sorted(missing))}')
    for name in names:
        bench = name.removesuffix('.bench.json')
        ja, ra = load(os.path.join(da, name))
        jb, rb = load(os.path.join(db, name))
        for k in ('moc', 'replicaVersion', 'gc'):
            if ja.get(k) != jb.get(k):
                print(f'WARNING {bench}: {k} differs: {ja.get(k)} vs {jb.get(k)}')
        for metric in metrics:
            for row, cols in rb.items():
                if row not in ra:
                    print(f'{bench} {SHORT.get(metric, metric)} {row}: only in b')
                    continue
                cells = []
                changed = False
                for col, cell in cols.items():
                    if col not in ra[row]:
                        cells.append(f'{col}:only in b')
                        continue
                    a, b = ra[row][col][metric], cell[metric]
                    changed |= a != b
                    cells.append(f'{col}:{fmt(metric, a, b)}')
                if changed or show_all:
                    print(f'{bench} {SHORT.get(metric, metric)} {row} ' + ' '.join(cells))


if __name__ == '__main__':
    main(sys.argv[1:])
