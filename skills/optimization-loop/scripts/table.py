#!/usr/bin/env python3
"""Prints Markdown table rows for one bench: each row's cells against a base
tag, as `instructions / heap` (one decimal under 10%, whole percent above;
heap in bytes when the change is under 1%). Paste them under a header row.

Usage: table.py <base-tag> <new-tag> <Bench> [both|inst|heap|heap-first]
"""
import sys
from cmp import load_dir, load
import os

def pct(a, b):
    if a == b: return '0'
    v = (b - a) / a * 100
    s = f'{v:+.1f}' if abs(v) < 9.95 else f'{v:+.0f}'
    return s.replace('-', '−') + '%'

def heap(a, b):
    if a == b: return '0'
    d = b - a
    if abs(d / a) < 0.01: return f'{d:+d} B'.replace('-', '−')
    return pct(a, b)

base, new, bench = sys.argv[1:4]
mode = sys.argv[4] if len(sys.argv) > 4 else 'both'
_, ra = load(os.path.join(load_dir(base), bench + '.bench.json'))
_, rb = load(os.path.join(load_dir(new), bench + '.bench.json'))
for row in rb:
    if row not in ra: continue
    cells = []
    for col, cb in rb[row].items():
        ca = ra[row].get(col)
        if ca is None: cells.append('?'); continue
        i = pct(ca['instructions'], cb['instructions'])
        h = heap(ca['rts_heap_size'], cb['rts_heap_size'])
        cells.append(i if mode == 'inst' else h if mode == 'heap' else f'{h} / {i}' if mode == 'heap-first' else f'{i} / {h}')
    print(f'| {row} | ' + ' | '.join(cells) + ' |')
