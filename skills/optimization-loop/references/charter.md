# Charter template

The one page a human writes before an optimisation run. Everything not written here comes from the skill's defaults. Copy it to the work folder as `charter.md` and replace every `<…>`. The example values are the ones research-ag/motoko-core #32 (a natural merge sort) would have needed.

## Goal
<What should get faster or allocate less, for which inputs, and what must not change (semantics, stability, API).>

Example: make the sorts (`VarArray.sort`/`sortInPlace`, `Array.sort`, `List.sort`/`sortInPlace`, `Iter.sort`) faster on input that is partly in order, without costing noticeably more on random input, and keep them stable.

## Scope
- Ours: <files and functions the loop may change, with their tests, benches and the changelog>.
- Not ours: everything else. A bug found there goes to `escalations.md` with a repro.
- Collaborators: <names and handles>. Their PRs and threads are read-only input; code borrowed from them carries their `Co-Authored-By`.

## Repository
- Work branch: <branch>, from <base>. Draft PR in <fork>: <allowed / not allowed>.
- Upstream: <repo>. Opening a PR there is a human decision.
- History: never rewrite a pushed commit; add new ones.

## Gate numbers
Leave a line out to keep the skill's default.
- Worse: instructions above <+0.1%> in any cell, heap above <0 B> in any cell.
- Minimum gain to keep: <0.3%> in some cell, or less heap, or less code.
- WASM budget: <2 KB> per 1% of the best gain.
- Bounds against <main>, any commit (example): random input from 1,000 elements within ±0.5%; at 17–256 elements at most +5%; the worst case of any input family at most +25%; allocation at most a buffer of n/2 plus 1 KB.

## Measurement
- Tool versions: <ic-mops, moc, pocket-ic>.
- Default workload: <the type and compare/hash function users pass, e.g. records compared on a `Nat` field>.
- Benches: <list, or "all in bench/">. Sizes: <small sizes, 1,000, 100,000>.
- moc versions that must compile cleanly: <MOC_VERSIONS>; floor for `src`: <MOC_FLOOR>.

## Budget
- Up to <6> experiment rounds, or until two rounds in a row keep nothing.

## Work folder and reporting
- Work folder: <path outside /tmp>, holding `ledger.md`, `state.md` and `escalations.md`.
- Report to: <the draft PR description / a file>, plus a three-line digest at the end of every run.
