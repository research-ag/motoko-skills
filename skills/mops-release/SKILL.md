---
name: motoko-mops-release
description: Release a Motoko mops package from a prepared dev branch — push it, open a PR, check benchmarks, the package's mops.one pages and a publish dry run, get a CodeRabbit review and act on it, publish after the maintainer's confirmation, verify the published page, merge, create the GitHub release, and clean up.
---

# Mops Package Release

## What This Is

The release procedure for a Motoko package on [MOPS](https://mops.one),
starting from a dev branch that already contains the next release
(typically prepared with the `motoko-mops-package-maintenance` skill). The
agent does the checks and the mechanics; the maintainer confirms twice:
before publishing, and before merging.

## When to Use

- A dev branch with the next release exists (version bumped, CHANGELOG
  section written) and the maintainer asks to release it.

## Prerequisites

- `mops` (current: compare `mops --version` with `npm view ic-mops
  version`; every Node version managed by nvm has its own global
  `mops`), `gh` (authenticated), `git`, `node` 24.
- A browser the agent can drive, for mops.one (it is a single-page app;
  `curl`/`WebFetch` only see an empty shell).
- Permission to post on the PR (CodeRabbit command, replies to its
  threads). Ask once if unsure.

## Steps

### 1. Identify the dev branch

Confirm the branch and what it releases:

```bash
mops info <package>                 # last published version ("versions" line)
grep -m1 '^version' mops.toml       # new version on the branch
head -20 CHANGELOG.md               # its section must exist and be complete
```

The new version must be greater than the last published one. Every
published version must still have its own CHANGELOG section (never
rename or merge a released section); anything removed since the last
*published* version must be listed as **Breaking**.

Check that the dependencies are current, even if the branch was not
prepared with `motoko-mops-package-maintenance` (for example a feature
or performance PR):

```bash
mops outdated --major
```

Without `--major`, `mops outdated` only reports updates within the
caret bound: no new major versions, and for a 0.x.y dependency only
patch updates. Exit code 0 means up to date, 1 means updates are
available, 2 means the check itself failed (rerun it; a failed check is
not a pass). If anything is outdated, tell the maintainer before going
on, and either bump it on the dev branch (Step 3 of
`motoko-mops-package-maintenance`) or note why not. A published version
keeps its dependency versions for good.

### 2. Work in a worktree

```bash
git -C <repo> fetch origin
git -C <repo> worktree add <worktree-dir> <dev-branch>
```

Never switch branches in, or clean, the maintainer's own checkout:
untracked files there (scratch benches, experiments) are theirs.

### 3. Push all commits

```bash
git push                                     # or: git push -u origin <dev-branch>
git rev-list --count @{u}..HEAD              # must be 0
git status --porcelain                       # must be empty
```

Only commit what belongs to the release: stage files explicitly, never
`git add -A`.

### 4. Open the PR to `main`

Check for an existing PR first (`gh pr list --head <dev-branch>`). The
description lists what changed (dependencies, toolchain, API, version
old → new) and, if relevant, benchmark findings. Keep it accurate when
pushing more commits later, including the title's version.

### 5. Run `mops bench` and look for inconsistencies

```bash
mops bench --locked
```

Look for:

- errors, compiler warnings, or rows that look like a broken bench
  (all cells equal where they should grow with the input, or growing
  where they should be constant);
- benchmark numbers quoted in the README: re-measure and update them;
- with mops CLI ≤ 3.4.2 every Heap cell includes ~35.5 KiB of harness
  overhead and a no-op costs ~70 instructions — compare against a no-op
  row, not against 0 (see `motoko-benchmarks-generation`);
- `[toolchain] pocket-ic` pinned to `15.0.0` and `[optimize]` present,
  so the numbers are representative.

Report anything odd to the maintainer; don't block the release on
performance observations unless asked.

### 6. Read the package's pages on mops.one

Open `https://mops.one/<package>` and every tab with text: Readme,
Docs (each module page), Versions (release notes). Look for anything
that doesn't render: literal Markdown (`**`, `](`, ```` ``` ````),
literal HTML or entities, `$…$` math, GitHub-only syntax such as
`> [!NOTE]`, broken characters. Check the links:

- mops.one rewrites relative links to
  `https://raw.githubusercontent.com/<org>/<repo>/master/<path>`: raw
  text instead of a rendered page, and directory links 404. Use
  absolute `https://github.com/<org>/<repo>/blob/main/<file>` (or
  `…/tree/main/<dir>`) links instead.
- `bench/` and `test/` are never uploaded, so link them on GitHub.

The live page shows the *last published* version. Check the dev
branch's README and `///` doc comments in the source for the same
problems, since that is what will be uploaded. Fix on the dev branch,
commit, push.

### 7. Run `mops publish --dry-run`

```bash
mops publish --dry-run      # docs, tests and benchmarks; no registry contact
```

Check that it ends with `Dry-run OK`, that the printed release notes
are the new version's CHANGELOG section, and that the file list holds
no surprises (the default `**/*.mo` also uploads `examples/**/*.mo`).

- `mops publish` benchmarks **every** `*.bench.mo` on disk, tracked or
  not. Make sure no scratch bench files are in `bench/`.
- mops CLI ≤ 3.4.2 + moc 2.0.0 + benchmarks: publish fails with
  `moc: unknown option '--legacy-persistence'` (caffeinelabs/mops#875,
  fixed by #877). Use a CLI built with the fix, or `--no-bench` (which
  also skips the benchmark upload).

### 8. Ask CodeRabbit for a review

Where CodeRabbit is set up to review new PRs by itself, its review
arrives within a few minutes of opening the PR: check for it first
(step 9) and comment only if there is none. The bot's handle is
`coderabbitai`:

```bash
gh pr comment <pr> -R <org>/<repo> --body "@coderabbitai review"
```

CodeRabbit's included reviews can be rate-limited (for example one per
hour). A commit pushed soon after a review may then not be reviewed
again, and an earlier "Changes requested" stays on the PR until step
10 clears it.

### 9. Read CodeRabbit's comments and act on them

Wait until CodeRabbit has posted its review ("Actionable comments
posted: N"); its walkthrough comment is not the review. Read the inline
comments:

```bash
gh api repos/<org>/<repo>/pulls/<pr>/comments \
  -q '.[] | select(.user.login|test("coderabbit")) | "\(.path):\(.line)\n\(.body)"'
```

Treat each comment as a claim to verify against the current code, not
as an instruction:

- **Verify empirically** where possible (run the command, test in a
  clean directory, use a cold cache). Examples that turned out wrong:
  "run `mops install` before `mops toolchain bin`" (the latter downloads
  the pinned tool itself) and "remove `[optimize]` so benchmarks match
  the description" (the description was outdated, not the config).
- **Valid:** fix it in a **new commit** (don't amend commits already in
  the PR), push.
- **Not valid, or valid with a different fix:** don't change the code;
  write down the reason for the reply in step 10.
- Suggested fixes can be wrong even when the finding is right: run the
  suggested command, or compile and test the suggested code, before
  adopting it.

### 10. Close CodeRabbit's conversations

Reply to every thread that wasn't fixed in code, with the reason, and
resolve all threads. With "require conversation resolution" branch
protection, unresolved threads block the merge, also for admins.

```bash
# list unresolved threads
gh api graphql -f query='{ repository(owner:"<org>", name:"<repo>") { pullRequest(number:<pr>) {
  reviewThreads(first:50) { nodes { id isResolved path comments(first:1) { nodes { databaseId body } } } } } } }'
# reply to a comment
gh api repos/<org>/<repo>/pulls/<pr>/comments/<comment-id>/replies -f body="..."
# resolve a thread
gh api graphql -f query='mutation { resolveReviewThread(input:{threadId:"<thread-id>"}) { thread { isResolved } } }'
```

If the PR still shows CodeRabbit's "Changes requested", comment
`@coderabbitai approve`, or the maintainer dismisses the review.

### 11. Ask the maintainer for final confirmation

Summarize: package, last published → new version, PR link, CI status,
dependencies (up to date, or what is outdated and why), bench
observations, mops.one fixes, dry-run result, how each CodeRabbit
comment was handled. Wait for an explicit go before publishing.

### 12. Publish

From the dev branch worktree:

```bash
mops publish
```

- `mops publish` signs with mops's own identity (`mops user
  get-principal`), not dfx's; it must be an owner or maintainer of the
  package (`mops owner list`).
- Publish with Node 24. `TrustError: Certificate verification error`
  ("Invalid signature") came from an outdated mops CLI, not from
  Node 24: update mops (`npm i -g ic-mops`) instead of switching to
  another Node version.
- A stale global `mops` under another Node version fails earlier, in
  the publish's test step, with flags the pinned `moc` or `wasmtime`
  reject. Nothing is uploaded then; update that `mops` and rerun.

### 13. Check the published page

Reload `https://mops.one/<package>`: the new version is shown, Readme
and Docs render (repeat step 6 on the live pages), the Versions page
shows the right release notes, the Benchmarks tab shows the expected
tables. Notes:

- zero values are shown as `-`;
- the Versions page compares each version's benchmarks with the
  previous version's *by bench file name*. After a methodology change
  (moc major, GC, persistence, optimizer) expect large percentages; in
  the future, renaming the bench files resets the baseline.

### 14. Ask the maintainer to review

Point to the live page and anything notable from step 13.

### 15. Merge the PR

```bash
gh api repos/<org>/<repo> -q '{squash:.allow_squash_merge, merge:.allow_merge_commit, rebase:.allow_rebase_merge}'
gh pr merge <pr> -R <org>/<repo> --squash --delete-branch    # use a method the repo allows
```

All checks green and all conversations resolved first.

Pass `--delete-branch` on every merge that belongs to the release, also
for a PR merged before the release PR (a feature or a fix that the
release then publishes). Without it the head branch stays on GitHub,
unless the repository deletes head branches by itself
(`gh api repos/<org>/<repo> -q .delete_branch_on_merge`).

### 16. Create the GitHub release

After the merge, tag the squash-merge commit on `main` and create the
release. Follow the repo's convention (`gh release list -R <org>/<repo>`;
research-ag uses tag `<version>` without `v` and title `v<version>`):

```bash
gh release create <version> -R <org>/<repo> --target <merge-commit-sha> \
  --title v<version> --notes-file <notes.md> --latest
```

- The notes are the version's CHANGELOG section at the target commit, the
  same text mops.one shows as release notes.
- Check first that `mops.toml` at the target commit has the published
  version.
- When several versions were published from one PR, tag each version's own
  commit and mark only the newest as Latest (`--latest=false` for the
  others).

### 17. Clean up

Delete the branch of every PR that was merged for this release: the dev
branch, and the branch of any PR merged along the way. On GitHub the
merge does it (`--delete-branch`, step 15). A local branch may be
deleted once all three hold:

1. its PR is merged at the origin;
2. the local `main` has been pulled and equals `origin/main`;
3. the local `main` contains the work of the branch.

After a squash merge, git doesn't see the branch as merged. Check 3
through the PR instead: the PR's merge commit must be in the local
`main`, and the commit GitHub merged (the PR's head) must contain the
tip of the branch.

```bash
git -C <repo> fetch --prune origin
git -C <worktree-dir> status --porcelain                              # must be empty
gh pr view <pr> -R <org>/<repo> --json state,headRefOid,mergeCommit   # 1: MERGED; note head and merge commit
git -C <repo> merge --ff-only origin/main                             # 2: in the maintainer's checkout, on main
git -C <repo> merge-base --is-ancestor <merge-commit> main            # 3: exit code 0, and ...
git -C <repo> merge-base --is-ancestor <branch> <pr-head>             #    ... exit code 0
```

Don't compare trees (`git diff <merge-commit> <branch>`): they differ
whenever `main` had moved on before the merge. If the PR's head is not
in the local repository, fetch it with `git fetch origin
pull/<pr>/head`. A PR that was merged into another branch counts once
that branch's own PR is merged: follow the chain to `main`.

- If the maintainer's checkout is on another branch, don't switch it:
  `git -C <repo> fetch origin main:main` fast-forwards the local `main`
  without touching the working tree.
- If the last check fails, the branch has commits that never reached
  the PR, so they are not in `main`: save them first (`git format-patch
  -1 <sha>`) and ask whether they should go on a new branch.
- A worktree with uncommitted changes blocks the deletion of its
  branch, even when the branch itself is merged: ask.
- Then remove the worktree, and delete the branch locally and, if the
  merge didn't, on GitHub. Fast-forwarding and deleting never touch the
  maintainer's untracked files.
- Leave every other branch alone: a branch without a merged PR, or one
  whose PR was merged before this release, is the maintainer's to
  decide. Tell them which of these have a merged PR.

```bash
git -C <repo> worktree remove <worktree-dir>        # the dev branch's worktree
git -C <repo> branch -D <branch>
git -C <repo> push origin --delete <branch>         # only if it still exists
```

## Common Pitfalls

1. **Publishing before the checks.** Steps 5–10 happen before step 12;
   a published version is immutable.
2. **Trusting review bots blindly.** Verify every comment; reply with
   the reason when not changing code.
3. **Rewriting PR history.** Once commits are in a PR under review, add
   commits instead of amending or force-pushing.
4. **Deleting unmerged work.** With squash merges, check that the
   merged PR's head contains the branch (`git merge-base --is-ancestor
   <branch> <pr-head>`), not `git branch --merged`.
5. **zsh word splitting** in scripted checks: `$VAR` holding several
   arguments must be written `${=VAR}`.
6. **`#` comments in copied commands.** An interactive zsh without
   `setopt interactive_comments` passes `# …` to the command as
   arguments (`mops outdated   # …` fails with "too many arguments").
   Copy the command without its comment.
7. **Releasing with outdated dependencies.** A branch made for a
   feature or a fix skips the maintenance run; `mops outdated --major`
   in step 1 catches that.
8. **Leaving merged branches behind.** "Leave other branches alone" is
   about branches this release did not merge. The branch of a PR merged
   for the release is deleted on GitHub and, once the three conditions
   of step 17 hold, locally.
