#!/usr/bin/env python3
"""The keep/reject gate of the motoko-optimization-loop skill, as code.

Usage: gate.py <parent-tag> <child-tag> [--worse-inst 0.1] [--min-gain 0.3]
               [--wasm-parent BYTES --wasm-child BYTES] [--kb-per-pct 2]

Compares every bench present in both result directories, instructions and
heap, cell by cell. Prints one JSON object and exits with
  0 keep, 1 reject, 2 needs-human (passes on cells, fails on the WASM budget),
  3 cannot decide (missing results or mismatched tool versions).
Tests, planted bugs and compile checks are not its job: the experimenter
runs those before benching.
"""
import argparse
import json
import os
import sys

from cmp import load, load_dir

p = argparse.ArgumentParser()
p.add_argument('parent'); p.add_argument('child')
p.add_argument('--worse-inst', type=float, default=0.1)
p.add_argument('--min-gain', type=float, default=0.3)
p.add_argument('--wasm-parent', type=int); p.add_argument('--wasm-child', type=int)
p.add_argument('--kb-per-pct', type=float, default=2.0)
a = p.parse_args()

da, db = load_dir(a.parent), load_dir(a.child)
benches = sorted(set(os.listdir(da)) & set(os.listdir(db)))
if not benches:
    print(json.dumps({'verdict': 'undecided', 'why': 'no common results'})); sys.exit(3)

worse, better, missing, versions = [], [], [], set()
best = 0.0
for f in benches:
    ma, ra = load(os.path.join(da, f)); mb, rb = load(os.path.join(db, f))
    for m in (ma, mb):
        versions.add((m.get('moc'), m.get('replica'), m.get('replicaVersion')))
    for row, cells in rb.items():
        for col, cb in cells.items():
            ca = ra.get(row, {}).get(col)
            if ca is None:
                missing.append(f'{f}:{row}:{col}'); continue
            cell = f'{f[:-11]} | {row} | {col}'
            i0, i1 = ca['instructions'], cb['instructions']
            h0, h1 = ca['rts_heap_size'], cb['rts_heap_size']
            di = (i1 - i0) / i0 * 100 if i0 else 0.0
            if di > a.worse_inst: worse.append(f'{cell}: instructions {di:+.2f}%')
            if h1 > h0: worse.append(f'{cell}: heap +{h1 - h0} B')
            if -di >= a.min_gain or h1 < h0: better.append(cell)
            best = max(best, -di)

out = {'benches': [b[:-11] for b in benches], 'worse': worse[:20], 'worseCount': len(worse),
       'betterCount': len(better), 'bestGainPct': round(best, 2), 'missing': missing[:5]}
if len(versions) > 1:
    out.update(verdict='undecided', why=f'tool versions differ: {sorted(map(str, versions))}')
    print(json.dumps(out, indent=1)); sys.exit(3)
if worse:
    out.update(verdict='reject', why=f'{len(worse)} cells worse'); code = 1
elif not better:
    out.update(verdict='reject', why='no cell better by the minimum gain'); code = 1
else:
    out.update(verdict='keep', why='no cell worse'); code = 0
    if a.wasm_parent and a.wasm_child:
        grew = (a.wasm_child - a.wasm_parent) / 1024
        allowed = a.kb_per_pct * best
        out['wasmGrowKB'] = round(grew, 1); out['wasmAllowedKB'] = round(allowed, 1)
        if grew > allowed:
            out.update(verdict='needs-human', why=f'WASM +{grew:.1f} KB over a budget of {allowed:.1f} KB'); code = 2
print(json.dumps(out, indent=1))
sys.exit(code)
