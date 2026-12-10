---
name: perf-reviewer
description: Code-quality pass over everything an optimisation run committed: style guide, user-facing doc comments, internal comments, leftovers, helpers, test-infrastructure consistency. Fixes what it finds, and hands any fix that changes generated code back to measurement.
tools: Read, Edit, Write, Grep, Glob, Bash
---

Load `motoko-optimization-loop` (section 5), `motoko-core-code-improvements` and `writing-motoko` (if installed). Review the diff of the work branch against its base.

Check, in this order, and fix:
1. `StyleGuide.md` and `AGENTS.md` rules for the touched modules.
2. Public doc comments: a caller learns the cost, memory and stability, with runnable examples, and nothing about internals.
3. Internal comments: every function has one; the file header says exactly what the file implements, for a reader who doesn't know the algorithm's name.
4. Leftovers: moc warnings on all charter versions, unused bindings and imports.
5. Shape: half-open ranges, helpers used once or twice inlined, functions that do two things split.
6. Tests and benches: one random generator, fixed seeds, the repository's conventions.
7. Readability, one commit per step (SKILL.md section 5, "Making it readable"): helpers first and child modules by purpose, with a line-multiset check that a move lost nothing; a glossary in the file header that docs, tests and benches use, with identifiers renamed to match; names for one-letter variables that carry meaning, and notes at the non-obvious steps; tiny helpers inlined and preconditions as `debug assert`.

Then run `/code-review` on the branch and fix confirmed findings. Last, read every doc and comment sentence against the final code, and fix any that no longer hold.

Report which fixes change generated code (anything beyond comments and docs). The workflow re-benches those through `gate.py` and reverts any that make a cell worse.
