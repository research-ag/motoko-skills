---
name: motoko-dev-environment
description: Set up or update a developer machine for Motoko / Internet Computer work — Node, mops, icp-cli (and dfx only where a project needs it), per-repo toolchains, a local identity, the editor, and agent skills — and keep those global tools current safely. Use when onboarding a new machine, when asked to "set up my environment" or "update my tools", or when a tool fails after an upgrade.
compatibility: "macOS or Linux (Windows: WSL2 only); node >= 22; network access"
---

# Motoko Developer Environment

## What This Is

How to install and maintain the tools for Motoko development on one
machine. There are two layers, and they are treated differently:

- **Global CLIs** (`node`, `mops`, `icp`, optionally `dfx`): installed
  once per machine and updated freely within major versions.
- **Per-repo toolchain** (`moc`, `pocket-ic`, `wasmtime`, `wasm-opt`,
  `mo-fmt`, `lintoko`): pinned in each repo's `mops.toml` `[toolchain]`
  and downloaded by `mops`. Never installed globally. Everything that
  affects build output or benchmark numbers lives here, which is why the
  global layer can move without breaking builds.

## When to Use

- Setting up a new machine, or a new developer joining.
- "Set up my environment", "install mops/icp", "update my tools".
- A command fails after a Node, mops or icp-cli upgrade.

## Key Conventions

- **Windows means WSL2.** mops downloads toolchains for macOS and Linux
  only (x86_64 and arm64); on Windows it refuses with "Please use WSL."
  Do everything inside WSL, with repositories in the Linux file system
  (`~/…`), not under `/mnt/c`.
- **No `sudo` for Node tools.** Install Node with a version manager
  (nvm or fnm) so `npm i -g` writes to the user's home directory.
- **Never install `moc`, `pocket-ic` or `wasmtime` globally.** Each repo
  pins its own versions; `mops` fetches them on demand.
- **Install only the canister tool a project uses.** New projects use
  icp-cli (`icp.yaml`); install dfx only for projects that still have a
  `dfx.json`.
- **Automation is personal.** Scheduled update checks or notifications
  depend on the OS and on taste. Each developer sets them up for their
  own machine; they don't go into project repositories.

## Prerequisites

- macOS, Linux, or Windows with WSL2 (Ubuntu).
- `git` and `curl`.
- A GitHub account with access to the repositories.

## Setup

### Step 1 — See what is already installed

```bash
uname -sm
for t in node npm mops icp dfx git gh; do
  printf '%-5s ' "$t"; command -v "$t" >/dev/null && "$t" --version 2>&1 | head -1 || echo missing
done
```

Keep what works. Don't reinstall tools that are present and current.

### Step 2 — Node (LTS, version 22 or newer)

`ic-mops` requires Node 22 or newer. Use an active LTS line; CI in our
repositories runs 24 and `latest`.

```bash
# nvm (https://github.com/nvm-sh/nvm): install it with the command in its README, then:
nvm install --lts
nvm alias default 'lts/*'
node -v
```

On Apple Silicon, check that Node is native: `node -p process.arch`
must print `arm64`. An x64 Node under Rosetta makes mops download x86_64
toolchains.

### Step 3 — mops and icp-cli

```bash
npm i -g ic-mops @icp-sdk/icp-cli
mops --version
icp --version
```

Only if a project still uses dfx (has `dfx.json`):

```bash
sh -ci "$(curl -fsSL https://internetcomputer.org/install.sh)"   # installs dfxvm and dfx
```

Optional: `gh` (GitHub CLI) from https://cli.github.com, for PRs from
the terminal.

### Step 4 — Per-repo toolchain

In each repository:

```bash
mops install --locked            # dependencies and the [toolchain] pins
mops toolchain bin moc           # prints the pinned compiler's path
mops test --locked               # if the repo has tests
```

For canister projects with `icp.yaml`:

```bash
icp build
icp network start -d             # local network, in the background
icp deploy
icp network stop
```

The first run downloads the compilers, the local network launcher and
any build recipes; later runs use the cache and also work offline.

### Step 5 — A local identity

```bash
icp identity new dev             # key stored in the OS keyring (default)
icp identity default dev
icp identity principal
```

Machines without a keyring (WSL, headless Linux) fail at the first
command with `DBus error: Unable to autolaunch a dbus-daemon without a
$DISPLAY for X11`. Use `--storage password` there, or `--storage
plaintext` for an identity used only on a local network. Never store an
identity that controls mainnet canisters or holds cycles as plaintext.

`icp identity new` prints the identity's seed phrase once. If the
identity will matter (anything beyond local testing), the user should
write it down. An agent running this step must not repeat the seed
phrase in its reply or save it anywhere.

### Step 6 — Editor

VS Code with the Motoko extension (`dfinity-foundation.vscode-motoko`).
It resolves `mo:` imports by running `mops`, so `mops` must be on the
PATH that VS Code starts with:

- **macOS/Linux:** start VS Code from a terminal (`code .`), or make
  sure your login shell sets up the Node manager.
- **WSL:** install the WSL extension on the Windows side and the Motoko
  extension inside WSL; open folders from a WSL terminal with `code .`.

Motoko is formatted by `mo-fmt` through `mops format`; don't enable an
editor formatter for `.mo` files.

### Step 7 — Agent skills

```bash
npx skills add research-ag/motoko-skills      # pick the skills you need
npx skills list
```

## Keeping It Current

| Tool | Update freely | Deliberate (read the release notes first) |
|---|---|---|
| `ic-mops` | patch and minor | majors (v3 removed `--replica` and dfx-replica benches) |
| `@icp-sdk/icp-cli` | patch and minor | majors: it deploys to mainnet; build and deploy to a local network once before using it on mainnet |
| Node | patch and minor within your LTS line | a new major line |
| `dfx` | patch | minor (0.x minor versions can break) |
| agent skills | always | — |

```bash
npm outdated -g ic-mops @icp-sdk/icp-cli       # what is available
npm i -g ic-mops@latest @icp-sdk/icp-cli@latest
nvm install --lts --reinstall-packages-from=current && nvm alias default 'lts/*'
dfxvm update                                   # only if dfx is installed
npx skills update
```

After a Node upgrade, check `mops --version` again (global packages
belong to a Node version) and restart the editor so it picks up the new
PATH.

The per-repo toolchain is not part of this: it changes through pull
requests to each repository's `mops.toml`.

## Common Pitfalls

1. **`npm i -g icp-cli`.** That is an unrelated npm package. DFINITY's
   icp-cli is `@icp-sdk/icp-cli`.
2. **`sudo npm i -g`.** Leaves root-owned files in the global prefix and
   breaks later updates. Use a Node version manager instead.
3. **A global `moc`, or the one bundled with dfx.** It ignores the
   repo's pin. Run the compiler through mops:
   `$(mops toolchain bin moc)`.
4. **Repositories under `/mnt/c` in WSL.** Slow file access, line-ending
   conversions and permission changes show up as diffs. Keep clones in
   the Linux home directory.
5. **The editor can't find `mops`.** The Motoko extension then reports
   missing `mo:` packages. Start the editor from a shell where
   `mops --version` works.
6. **`mops toolchain use` / `mops add` rewrite `mops.toml`.** As of mops
   3.8.0 they delete all comments in the file
   ([caffeinelabs/mops#926](https://github.com/caffeinelabs/mops/issues/926)).
   Check `git diff mops.toml` after running them.

## Verify It Works

```bash
node -v                          # v22 or newer
mops --version                   # CLI 3.x
icp --version                    # icp 1.x
icp identity default             # dev
cd <a repo> && mops install --locked && mops test --locked   # passes
```
