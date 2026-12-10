---
name: motoko-optimization-loop
description: "Run a measured optimisation of a Motoko function family with little human input: a one-page charter, an idea ledger, measurement rules, a scripted keep/reject gate, twelve lenses that generate ideas, a quality pass, and reporting. Use when asked to make library or canister code faster or allocate less, to try optimisation ideas, or to run optimisation autonomously."
compatibility: "mops with bench-helper benches (see motoko-benchmarks-generation), PocketIC pinned in mops.toml, Python 3, bash, git; wabt (npx wasm2wat) for the wasm lens"
metadata:
  title: "Motoko Optimization Loop"
  category: Performance
  internal: false
---

# Motoko Optimization Loop

## What This Is

A process for optimising Motoko code that an agent can run end to end. A human writes a short charter, and the loop does the rest:
- finds ideas through fixed lenses;
- tries each one against its parent commit;
- lets a script decide keep or reject from the bench JSON;
- cleans up and reports.

It stops only for the decisions listed in [What goes to a human](#7-what-goes-to-a-human).

The process comes from optimising the sorts in research-ag/motoko-core (#32, a natural merge sort). The questions and checks that steered that work are written down here as lenses, measurement rules and a gate.

Related skills: `motoko-performance-optimizations` (techniques for a hot loop), `motoko-benchmarks-generation` (writing bench files), `motoko-general-style-guidelines` and `motoko-core-code-improvements` (the quality pass).

## Prerequisites

- The repository has `bench/*.bench.mo` files using `bench-helper`, and `mops.toml` pins `moc` and `pocket-ic` under `[toolchain]`.
- An ic-mops version that saves bench JSON (`mops bench --save`). Before 3.5.1, ic-mops started cells during a GC cycle, which inflated results, so don't compare across that boundary.
- The scripts in `scripts/` (below). Set `PERF_REPO` (default: the git checkout you are in) and optionally `PERF_WORK`, the bench data folder (default `~/.cache/motoko-optimization-loop/<repo>`, on disk).

| Script | Does |
| :-- | :-- |
| `tree.sh <name> <git-ref\|->` | Copies the repo's mops setup and benches into `$PERF_WORK/trees/<name>`, with `src` from a ref or from the working tree (`-`). Benches never run in the checkout. |
| `bench.sh <tag> <tree> <bench>...` | Runs benches in a tree and saves the JSON to `$PERF_WORK/results/<tag>/`. PocketIC state goes to disk; at most 2 at once. |
| `cmp.py <a> <b> [bench...]` | Changed cells between two tags, instructions and heap. Warns when tool versions differ. |
| `gate.py <parent> <child> [--wasm-parent N --wasm-child M]` | The gate as code: exit 0 keep, 1 reject, 2 needs-human, 3 undecided. |
| `table.py <base> <new> <Bench> [both\|inst\|heap\|heap-first]` | Markdown table rows for a PR description. |
| `mocs.sh <file.mo>...` | Checks files on every moc in `MOC_VERSIONS` (default: the pin), and `src` on `MOC_FLOOR` if set. |

## How It Works

```
charter.md (human, once)
  Recon ───── code map · what collaborators and upstream did · tool trust
  Baseline ── the benches the measurement rules require, measured on main and the branch
  ┌ Ideate ── every lens proposes ideas with evidence → merged, ranked, deduplicated against the ledger
  │ Experiment ─ one idea at a time: implement, prove correct, bench against the parent, gate.py decides
  └ repeat until two rounds keep nothing or the charter's round budget runs out
  Quality ─── style, docs, comments, leftovers, code review → re-gate whatever changed code
  Report ──── tables from JSON, PR description, changelog, state.md, escalations digest
```

Any agent can run this as a sequence of steps. In Claude Code, `references/claude-code/` has four subagents (`perf-lens`, `perf-experimenter`, `perf-reviewer`, `perf-reporter`). It also has `optimize.js`, a Workflow script that runs the lenses in parallel and the experiments in order. Copy the agents to `.claude/agents/`, and pass the script to the Workflow tool with `args: { work, repo, rounds, date }`.

### 1. State lives in files, not in context

A run spans days, context compactions and machine restarts. Keep it in a work folder named in the charter, outside `/tmp`:

| File | Holds | Who writes |
| :-- | :-- | :-- |
| `charter.md` | goal, scope, collaborators, gate numbers, what may be pushed or posted ([template](references/charter.md)) | human, once |
| `ledger.md` | every idea, with a stable id, status, numbers and reasons | every step |
| `state.md` | how the code works now, results, measured-and-not-taken | reporter |
| `escalations.md` | decisions waiting for a human | any step |

Bench JSON stays in `$PERF_WORK/results/<tag>/`, and `state.md` names the tags behind every figure.

Ledger entry:

```
## A-piece-bits — one array for the pieces instead of two
status: proposed | trying | kept <commit> | rejected | needs-human | parked
lens: allocation
estimate: −160 B per sort that keeps a run; instructions ±0
result: −160 B (−64 to −96 B at 64–128 elements), up to −0.7% instructions, nothing worse (x2 vs iter)
decided: 2026-12-08, gate
reasons: …
```

### 2. Measurement rules

- **Trust the tool first.** Record the ic-mops, moc and PocketIC versions with every result, and never compare across versions. Run one bench twice on the same tree: if the results differ by more than 0.05%, find out why before measuring anything.
- **Realistic workload by default.** Use the data and functions users pass, such as records compared on a `Nat` field. The cheapest case (`Nat32` keys) and the costliest (`Text`) are extra columns, not the default.
- **Sizes users hit:** small sizes get their own bench next to 1,000 and 100,000. Most sorts are of a few dozen elements.
- **Every bench, every cell, instructions and heap.** Compare each change against its parent commit, not against main.
- **Input shapes:** random, sorted, reversed, all equal, ties, partly ordered, ordered with a few elements appended or changed, and blocks.
- **Adversarial rows:** the old algorithm's worst case, and inputs built against the new one. Do the same for allocation.
- **Cross-check with counts.** Tests that count calls (for example, comparisons) explain an instruction change.
- **Timeouts are tool bugs.** A bench that runs more than 3× its usual time is a problem with the tools, not a result: stop, reproduce, and report it upstream.
- **Know what is compiled.** `mops bench` runs `wasm-opt` only when `mops.toml` has an `[optimize]` section. Without it, the benches measure unoptimised WASM. Record which one in the charter, and never compare across it.
- **Tables are generated** with `table.py` and `cmp.py`. Never type a number by hand.

### 3. The gate

`gate.py` decides; no agent judges its own experiment. An experiment is **kept** only when all of these hold:

1. Tests pass, including counting and stability tests.
2. A bug planted in the new code makes a test fail. If none does, add the test first, in its own commit.
3. No cell is worse: instructions above the charter's threshold (default +0.1%), or heap above +0 B.
4. Some cell is better by the charter's minimum (default 0.3%), or less heap.
5. WASM grows by no more than the charter's budget (default 2 KB per 1% of the best gain). Build a canister that calls the functions in scope, before and after.
6. Every moc version in the charter compiles without new warnings (`mocs.sh`), and the repo's format, API and bench checks pass.

Otherwise the experiment is **rejected**, and the ledger records the numbers and the cause. When 1–3 and 6 hold but 4 or 5 does not, `gate.py` returns **needs-human** for the WASM budget; the experimenter also escalates any trade-off between shapes or kept memory. Save the diff as a patch either way.

An experiment never edits an existing bench and never loosens a test: a better number from a changed bench is not a result. Benches change only in their own commit, measured before and after on the same code. Never weaken a gate number during a run; propose the change in `escalations.md`.

### 4. Lenses: where ideas come from

Run every lens each round. Each is a question that turned up an improvement or a problem on #32.

| Lens | Question | #32 example |
| :-- | :-- | :-- |
| prior-art | How do Rust, Python, Java, Swift and Go do it, and what do papers say? | natural runs, powersort order |
| from-scratch | What would we build with no existing code? Does the current design still win? | top-down vs bottom-up merge sort |
| small-inputs | What sizes do users actually pass? Is the code for those sizes optimal? | unrolled insertion sort up to 8 |
| wasm | What does `moc --release` emit for every function in scope? | masked `Nat32` parameters, `Nat` calls per element |
| arithmetic | What does index and counter arithmetic cost per element? | `k + 1` computed twice per element |
| full-result | Is every result of `compare` used, including `#equal`? | descending runs with ties |
| allocation | What does a call allocate, and can an input make it allocate more? | a closure (72 B) and a bound tuple (40 B) per sort |
| adversary | Which input makes the new code slowest relative to main? | runs one element shorter than kept |
| environment | Did the GC, moc, PocketIC or main change since the last measurement? | GC change, #35 |
| neighbours | Do callers pay for copies the core function could avoid? | `Iter.sort` collection array, `List.sortInPlace` copy-back |
| left-alone | What did earlier passes decide not to change, and does that still hold? | reversed copy, masked loop parameters |
| other-work | What did collaborators and upstream do meanwhile? | a teammate's `Iter.sort`, upstream caffeinelabs#583 |

A lens returns ideas with evidence: the WAT lines and their count per element, a citation, or a constructed input and the bench row that would show it. It also gives an estimate in bench units (percent of instructions, bytes per call) and a cost (lines, WASM, review difficulty).

Read the ledger before proposing. A rejected idea comes back only with a new fact that answers every recorded reason.

### 5. Quality pass

Run it after the experiments and before reporting. Experiments leave code that is fast but written for the person who just measured it; this pass makes it readable for a reviewer who wasn't there.

**Checks:**
- the repository's style guide and agent rules;
- public doc comments that say what a caller can rely on (cost, memory, stability), with runnable examples, and never mention internals;
- a comment on every internal function, and a file header that says exactly what the file implements, for a reader who doesn't know the algorithm's name;
- no leftovers: warnings on every moc version, unused bindings and imports (moving code leaves them, e.g. M0194);
- half-open ranges `[from, to)`, no helper used only once or twice, one random generator with fixed seeds in tests and benches;
- a code review of the whole branch.

**Making it readable** (what #32's last pass did, in this order, one commit each):
1. **Order and group.** Helpers come before the functions that use them. A file of 20+ functions splits into child modules by purpose (#32: `Merge`, `Runs`, `Pieces`), each with private helpers and a small public surface. In moc, a call into a nested module is a direct `call`, with no cost; confirm with `wasm2wat --enable-all`. A pure move is checked by comparing the sorted multiset of lines before and after, which shows nothing was lost.
2. **A glossary.** Put the terms of the algorithm (run, piece, stretch, tie, …) in the file header, one definition each, and have docs, comments, tests and bench descriptions use them and point to it. Rename identifiers to match: a variant named `#descending` for what is really "non-increasing with ties" misleads.
3. **Names.** One-letter variables that carry meaning get names (`low`/`high` for the merge sides, `cursor`, `read`/`written`); a loop index that is obvious stays. Explain the non-obvious steps inside a function where they happen, not only in its header.
4. **Small decisions moc doesn't make for you.** moc doesn't inline: a `min`/`max` called in the code you measure costs a call (+0.46% at 17–32 elements on #32), so inline it. Preconditions become `debug assert`, which `--release` (and so `mops bench`) drops and the tests still check.

**Then re-gate.** Renames, moves and restructuring are code changes: bench them against the commit before the pass, through `gate.py`. On #32 a cleaner `naturalSort` cost 1.3% at 17–32 elements, and one more parameter cost again; the fix was to make the same decision at the call site.

**Then check every claim.** After the code settles, read each doc and comment sentence against the code, ideally by a reviewer that didn't write it (a fresh session, a bot). #32's final pass still found three wrong sentences: a buffer said to be released that is kept in one case, a rule stated without its condition, and "two arrays" after a change to one.

**Review bots.** Triage each finding: what it claims, whether it's true, what the fix costs. A "fix" that costs instructions can often be a doc fix instead (#32: releasing `Iter.sort`'s array early cost 0.2–1.3%, so the docs now say when it is kept). A doc-level finding can hide a real defect: CodeRabbit's wording comment on ties led to an input where the sort lost the order already present (288 comparisons, 212 after the fix); fix it with a test that counts.

### 6. Reporting

- The PR description describes the final state: tables first, then the cost of the change, inputs built against it, allocations, and a short "measured and not taken" list. The step-by-step history belongs in `state.md`.
- Changelog entries give the user-visible effect with figures, under the repository's format and with real PR numbers.
- Before updating a PR description, diff the live body against the copy you last wrote, so a human's edits aren't overwritten.

### 7. What goes to a human

The loop may, without asking: branch, commit, run anything local, push to the fork branch the charter names, and edit that draft PR's description.

It stops and writes to `escalations.md` for:
- anything outside the charter's scope, such as another module, someone else's code, or an upstream bug;
- needs-human gate results and trade-offs between input shapes;
- opening, closing, merging or retargeting a PR, posting an issue or comment, messaging a person;
- rewriting pushed history;
- a decision that contradicts one a human recorded.

## Common Pitfalls

1. **Benchmarking the cheap case.** `Nat32` keys made comparisons look free, and the gains moved once benches used records. Bench what users pass.
2. **Gating on instructions only.** A closure, a bound tuple or a boxed captured `var` costs heap on every call, and no instruction count shows it. Heap is a gate column.
3. **Numbering ideas by position.** "Idea 1" pointed at two different ideas in two lists, and the wrong one was skipped. Use stable ids.
4. **Forgetting why an idea was rejected.** The same idea was proposed again after three rejections for three different reasons. The ledger keeps the reasons.
5. **Trusting a tool you haven't checked.** An old ic-mops inflated results, and three parallel benches wedged PocketIC on a full tmpfs `/tmp`. Check versions and repeatability first, and keep state on disk.
6. **A closure in the hot path.** Moving the last merge of `Array.sort` into the `Array_tabulate` generator cost 1.3–21% more instructions: each captured `var` is boxed, and the call per element costs more than the copy it saved. Read the WAT before assuming a pass is saved.
7. **Code size has no column.** A variant that saved 1.5% added 40 KB of WASM. Measure a canister's size before and after, and let the charter's budget decide.
8. **Hand-typed tables.** A number typed into a table can be wrong or stale. Generate tables from the saved JSON and name the tag.
9. **Cleanup treated as free.** A readability refactor changes the generated code: re-bench it. And docs drift from code during a run: re-check every sentence at the end.
