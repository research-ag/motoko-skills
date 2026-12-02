---
name: motoko-github-ci-workflow
description: "Add a GitHub CI workflow for PRs to a Motoko repository, including mops tests, benchmarks, formatting checks, and building canisters or examples."
compatibility: "mops >= 3.7.0, node 24"
metadata:
   title: "Motoko GitHub CI Workflow"
   category: DevOps
   internal: false
---

# Motoko GitHub CI Workflow

## What This Is

This skill provides a comprehensive playbook for adding or updating a GitHub Actions CI workflow for Motoko projects. It covers automated testing, benchmarking, code formatting, and building (canisters or examples) using `mops`, `moc`, `prettier`, `icp-cli`, and `dfx`. It is a perfect companion to the `mops-package-maintenance` skill.

For general information on GitHub Actions, refer to the [GitHub Actions Documentation](https://docs.github.com/en/actions). For Motoko-specific examples, you can explore public repositories in the [research-ag](https://github.com/research-ag) organization.

## Prerequisites

- `mops` CLI (local: `npm i -g ic-mops`, CI: `caffeinelabs/setup-mops@v1`)
- `node` 24, locally and in CI (`node-version: 24`)
- `mo-fmt` for the Motoko formatting check, pinned via `[toolchain] mo-fmt = "<version>"` in `mops.toml` (e.g. `mops toolchain use mo-fmt 0.5.0`) and run with `mops format`. mops CLI v3.7.0 deprecated the Prettier plugin for Motoko; without the pin `mops format` falls back to that deprecated plugin. Plain Prettier, without a plugin, still checks Markdown and JSON.
- `pocket-ic` for running `mops bench`. As of mops CLI v3.0.0, dfx-replica support is gone — PocketIC is the only runtime `mops bench` (and replica tests / `--check-deploy`) can use, and it must be **explicitly pinned** via `[toolchain] pocket-ic = "<version>"` in `mops.toml` (e.g. `mops toolchain use pocket-ic 15.0.0`). Without that pin, `mops bench` errors outright. CI installs the pinned binary via `mops toolchain bin pocket-ic` (see Step 1).
- `wasm-opt` for benchmarks that should reflect optimized (production-representative) Wasm. `mops bench`/`mops build` only run Binaryen's `wasm-opt` when `mops.toml` has an `[optimize]` section — and that section requires an explicit `[toolchain] wasm-opt = "<version>"` pin, same as `pocket-ic` (see Step 1).

## How It Works

1. **Analyze the Repository**:
   - Determine if it's a Motoko package (has `[package]` in `mops.toml`) or a canister project (has `[canister]` in `mops.toml` or `dfx.json`).
   - **Check for tests**: Look for a `test/` directory and `*.test.mo` files. If none are found, do NOT include the `mops test` step.
   - **Check for benchmarks**: Look for a `bench/` directory and `*.bench.mo` files. If none are found, do NOT include the `mops bench` step.
2. **Analyze Existing CI**:
   - If `.github/workflows/` already contains CI files, analyze them to see which tools are used (`dfx` vs `icp-cli` or none).
   - If tests/benchmarks exist in the repo but are missing from the CI, add them.
3. **Select Canister Build Tool**:
   - If the project is a library package (no canisters, and no examples requiring a canister build tool), skip `dfx` or `icp-cli` installation entirely. Note that `moc` (the Motoko compiler) is still required for tests and benchmarks, and is usually managed by `mops`.
   - For new projects with canisters/examples, prefer `icp-cli` as it is newer and lighter.
   - For existing projects, maintain the existing toolset (`dfx` or `icp-cli`).
   - **CRITICAL**: Do not install `dfx` and `icp-cli` simultaneously.
4. **Inspect `mops.toml`**: Read the existing `[toolchain]` section. Unlike `moc`, `pocket-ic` is not optional when the package has benchmarks (or replica tests / `--check-deploy`) — `mops bench` requires it to be pinned. If `[toolchain] pocket-ic` is missing and the package has benchmarks, flag it to the user and add the pin (`mops toolchain use pocket-ic <version>`, e.g. `15.0.0`) rather than letting CI fail later. Also check for `[optimize]` — if the package has benchmarks and it's missing, add it (with a `[toolchain] wasm-opt` pin) so bench numbers reflect optimized Wasm; if the `mops-package-maintenance` skill already ran, this is usually already done. Likewise check for `[toolchain] mo-fmt`: if it is missing, `mops format` falls back to the deprecated Prettier plugin, so pin it (`mops toolchain use mo-fmt <version>`, e.g. `0.5.0`), run `mops format` once and commit the result before adding the `fmt` job (the `mops-package-maintenance` skill does this in its Step 9). Other `[toolchain]` entries and the `files` field stay hands-off (see Step 1).
5. **Create or Update Workflow File**: Identify existing workflow files in `.github/workflows/` (e.g., `pull_request_build.yml`, `test.yml`, `ci.yml`). If none exist, create `.github/workflows/ci.yml`. Ensure parallel jobs are used for efficiency.
6. **Configure Parallel Jobs**:
   - **`test` job**: Handles dependency installation, `mops test`, and `mops bench`.
   - **`fmt` job**: Handles the formatting checks: `mops format --check` (mo-fmt) for Motoko, plain `prettier` for Markdown and JSON.
7. **Add Build Steps**: If examples or canisters are present, add steps to build them using the selected canister build tool.

## Implementation

### Step 1 — Inspect `mops.toml` and pin `pocket-ic`/`wasm-opt` if needed

Before adding the CI, **read** `mops.toml`. Leave `[toolchain] moc` and other entries as-is.

**`pocket-ic` is mandatory for benchmarks (mops CLI v3.0.0+):** dfx-replica support was removed from `mops bench` entirely — PocketIC is now the only runtime, and it must be pinned in `[toolchain]` or `mops bench` fails immediately with an error naming the fix (`mops toolchain use pocket-ic <version>`). `mops test` still does **not** need `pocket-ic` (it runs via the Motoko interpreter or WASI) — the pin only matters when the package has benchmarks, replica tests, or uses `--check-deploy`.

Determine which CI strategy to use based on the current `[toolchain]` content:

- **Package has benchmarks and `pocket-ic` is already pinned in `[toolchain]`**: install it in CI via `mops toolchain bin pocket-ic` and run `mops bench`. See Step 2 template and Pitfall #2 for the exact snippet.
- **Package has benchmarks and `pocket-ic` is absent from `[toolchain]`**: tell the user `mops bench` will fail in CI without a pin, and add one (`mops toolchain use pocket-ic <version>` — mops's own error message names a concrete version, e.g. `15.0.0`). Unlike the `files` field, this is not something to leave hands-off — an unpinned package cannot run `mops bench` at all.
- **No benchmarks**: Nothing to do — `mops test` does not need `pocket-ic` and no benchmark runtime is required.

**`[optimize]` + `wasm-opt` — benchmarks should reflect optimized Wasm.** `mops bench` only runs Binaryen's `wasm-opt` if `mops.toml` has an `[optimize]` section (even an empty one, defaulting to `level = "O3"`); without it, benchmarks silently measure unoptimized code. Like `pocket-ic`, once `[optimize]` is present it needs a `[toolchain] wasm-opt` pin or the build fails before compiling.

- **Package has benchmarks and `[optimize]` is already configured**: install `wasm-opt` in CI via `mops toolchain bin wasm-opt` alongside `pocket-ic`, before `mops bench`.
- **Package has benchmarks and `[optimize]` is missing**: add it (with a `[toolchain] wasm-opt` pin, e.g. `mops toolchain use wasm-opt <version>`) the same way as the `pocket-ic` pin above — this is normally handled by the `mops-package-maintenance` skill during a maintenance pass, but add it here too if that hasn't happened yet, so CI doesn't ship benchmarks that measure unoptimized code.
- **No benchmarks**: Nothing to do.

Also, check if `mops.toml` contains a `files` field under `[package]`. If it does, do NOT modify it. Trying to be smart about the `files` field can lead to unintended side effects. Instead, report its current configuration to the user and warn them if it seems to be missing important directories (like `examples/`) or if it includes unsupported extensions (only `.mo`, `.did`, `.md`, and `.toml` are allowed for `mops publish`).

### Step 2 — Create or Update the GitHub CI Workflow

Identify existing workflow files in `.github/workflows/`. If one exists, update it. Otherwise, create `.github/workflows/ci.yml`. Use the latest versions of actions (e.g., `actions/checkout@v6`, `actions/setup-node@v6`) and parallelize the tasks.

*Note: Using the latest major versions of actions ensures you get the latest features and security updates.*

```yaml
name: CI

on:
  push:
    branches: [main, master]
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

# Read-only token: the jobs only check out and run tools. Without this,
# the token inherits the repository default (often write), and that
# token is exposed to third-party actions and npm packages.
permissions:
  contents: read

jobs:
  test:
    name: Tests and Benchmarks
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v6
        with:
          persist-credentials: false  # no job pushes; keep the token out of .git/config

      - name: Setup Node.js
        uses: actions/setup-node@v6
        with:
          node-version: 24

      - name: Install mops
        uses: caffeinelabs/setup-mops@v1

      - name: Make sure moc is installed
        run: mops toolchain bin moc

      - name: Show versions
        run: |
          mops --version
          $(mops toolchain bin moc) --version

      # --locked fails if mops.lock is missing or doesn't match mops.toml,
      # instead of silently regenerating it (commit mops.lock; see the
      # mops-package-maintenance skill).
      - name: Install dependencies
        run: mops install --locked

      # Bench runtime: PocketIC is the only runtime `mops bench` supports
      # (dfx-replica support was removed in mops CLI v3.0.0). `[toolchain]
      # pocket-ic` must already be pinned in mops.toml (see Step 1) —
      # `mops toolchain bin pocket-ic` downloads that pinned version.
      # `mops bench` starts (and stops) PocketIC itself, so there is no
      # separate "start" step. Omit both steps if the package has no
      # benchmarks.
      - name: Make sure pocket-ic is installed
        run: mops toolchain bin pocket-ic

      # Only if mops.toml has an [optimize] section (see Step 1) — it
      # requires a [toolchain] wasm-opt pin, downloaded the same way.
      # Omit this step if the package has no [optimize] section.
      - name: Make sure wasm-opt is installed
        run: mops toolchain bin wasm-opt

      - name: Run tests
        run: mops test --locked  # Omit this step if the package has no tests. Note: `mops test` does not use pocket-ic.

      - name: Run benchmarks
        run: mops bench --locked  # Omit this step if the package has no benchmarks.

  fmt:
    name: Formatting Check
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v6
        with:
          persist-credentials: false  # no job pushes; keep the token out of .git/config

      - name: Setup Node.js
        uses: actions/setup-node@v6
        with:
          node-version: 24

      - name: Install mops
        uses: caffeinelabs/setup-mops@v1

      - name: Make sure mo-fmt is installed
        run: mops toolchain bin mo-fmt

      - name: Check Motoko formatting
        run: mops format --check

      - name: Check Markdown and JSON formatting
        run: npx -y prettier --check '**/*.{json,md}'
```

If `.prettierrc` still lists `"plugins": ["prettier-plugin-motoko"]`, remove that entry and keep the rest: plain Prettier would otherwise try to load the plugin. When switching a package from the plugin to `mo-fmt`, carry its settings over in `mo-fmt.toml` (for two-space indentation and `"trailingComma": "es5"`: `indent-width = 2` and `trailing-commas = "multiline"`).

### Step 3 — Handle Examples and Canisters (Optional)

#### If the repo has examples (or example) that are canisters:
Add a step to the `test` job (or a new job) to build examples. Use the tool already present in the project or `icp-cli` for new ones. Omit this section if no examples/canisters need building.

```yaml
      - name: Build examples
        run: |
          # Detect and build examples/example
          EXAMPLES_DIR=""
          if [ -d "examples" ]; then
            EXAMPLES_DIR="examples"
          elif [ -d "example" ]; then
            EXAMPLES_DIR="example"
          fi

          if [ -n "$EXAMPLES_DIR" ]; then
            cd "$EXAMPLES_DIR"
            if [ -f "mops.toml" ]; then
              mops install
            fi
            
            # Use icp if it exists, otherwise fallback to dfx if dfx.json is present
            if [ -f "icp.yaml" ] && command -v icp >/dev/null; then
              icp build --all
            elif [ -f "dfx.json" ]; then
              # Only run dfx build if dfx is already installed in this job
              if command -v dfx >/dev/null; then
                dfx build
              fi
            fi
            cd ..
          fi
```

#### If the repo is a Canister (not a package):
If the project is a canister, you should build the canisters and optionally compare `.did` files.

**Install tools (Choose ONE):**
```yaml
      # Option A: For new projects or those already using icp
      - name: Install icp-cli
        run: npm i -g icp-cli

      # Option B: For existing projects already using dfx
      - name: Install dfx
        uses: dfinity/setup-dfx@main
```

**Build and Compare DID:**
Comparing `.did` files often requires `didc` to check the latest interface.

```yaml
      - name: Build canisters
        run: |
          if [ -f "icp.yaml" ] && command -v icp >/dev/null; then
            icp build
          else
            dfx build
          fi

      - name: Get didc
        # Pin a didc-vX.Y.Z release; candid's "latest" release has no didc.
        env:
          DIDC_VERSION: didc-v0.6.2
        run: |
          mkdir -p /home/runner/bin
          tmpdir=$(mktemp -d)
          base="https://github.com/dfinity/candid/releases/download/$DIDC_VERSION/didc-x86_64-unknown-linux-gnu.tar.xz"
          curl -fsSL "$base" -o "$tmpdir/didc.tar.xz"
          curl -fsSL "$base.sha256" | awk 'NF { print $1 "  didc.tar.xz" }' > "$tmpdir/didc.tar.xz.sha256"
          (cd "$tmpdir" && sha256sum -c didc.tar.xz.sha256)
          tar -xJf "$tmpdir/didc.tar.xz" -C "$tmpdir"
          find "$tmpdir" -type f -name didc -exec cp {} /home/runner/bin/didc \;
          chmod +x /home/runner/bin/didc
          echo "/home/runner/bin" >> $GITHUB_PATH

      - name: Check Candid interface
        run: |
          # Compare generated .did with tracked .did
          # e.g., didc check -s did/my_canister.did .dfx/local/canisters/my_canister/my_canister.did
          didc check -s did/backend.did .dfx/local/canisters/backend/backend.did
```

**Why didc is pinned.** Until 2025-12-18, dfinity/candid published didc
together with the Candid UI on date-tagged releases (`YYYY-MM-DD`, assets
`didc-linux64`, `didc-macos`, `didc-arm32`), so downloading
`releases/latest/…/didc-linux64` worked. Since 2026-06-25
(dfinity/candid#745), didc has its own release stream, built with
cargo-dist on `didc-vX.Y.Z` tags (first one `didc-v0.6.2`), with assets
named by target triple (`didc-x86_64-unknown-linux-gnu.tar.xz` plus
`.sha256`, and an installer script). Date-tagged releases now contain only
`candid_ui.wasm`. GitHub's "latest" release is whichever was published
last, so as soon as a Candid UI release came out (2026-09-25), every CI
that resolved `latest` got a 404. The two streams will keep alternating,
so resolve neither `latest` nor the newest tag: pin a `didc-v*` version
and bump it deliberately (`gh release list -R dfinity/candid`). The
`.sha256` file ends with an empty line, hence the `NF` filter.

### Step 4 — Run End-to-End Tests
If the repository contains end-to-end tests (e.g., in `test/e2e` or similar), add a step to run them. This usually requires `dfx` and a running local replica or `pocket-ic`.

```yaml
      - name: Run E2E tests
        run: |
          # Your E2E test command here
          # e.g., npm run test:e2e
```

## Common Pitfalls

1. **Unpinned or outdated Node version.** Use Node 24 in CI (`node-version: 24`), the version the packages are developed and published with. `latest` moves to the next major without notice, and older versions break Prettier and some Motoko tools.
2. **Benchmarks require a `pocket-ic` toolchain pin — there is no `dfx` fallback.** mops CLI v3.0.0 removed dfx-replica support entirely (the `--replica` flag on `mops test`/`mops bench` is also gone — it had been deprecated since 2.14). PocketIC is now the only runtime. If the package has **benchmarks**, make sure `[toolchain] pocket-ic` is pinned in `mops.toml` (add it with `mops toolchain use pocket-ic <version>` if missing — an unpinned project errors out naming the exact fix), then install the pinned binary and run bench (only in the job that runs `mops bench`). There is no need for a separate "start" step — `mops bench` starts (and stops) PocketIC itself:

    ```yaml
          - name: Make sure pocket-ic is installed
            run: mops toolchain bin pocket-ic
          - run: mops bench
    ```

    Note: `mops test` does not use `pocket-ic` (it runs via the Motoko interpreter or WASI), so the pin only matters for `mops bench` / replica tests / `--check-deploy`.

    **Remove any leftover `dfx` bench-runtime steps.** If you are updating an existing workflow that still installs `dfx` (`dfinity/setup-dfx@main`) or runs `dfx start --background --clean` purely to back `mops bench`, delete those steps — they no longer do anything for `mops bench` and cannot substitute for the `pocket-ic` pin:

    ```yaml
          # REMOVE these if present purely for `mops bench` — dfx-replica
          # support was removed in mops CLI v3.0.0:
          - name: Install dfx
            uses: dfinity/setup-dfx@main
          - name: Start dfx
            run: dfx start --background --clean
    ```

    (A `dfx` install is still legitimate for other jobs — e.g. building canisters/examples or E2E tests, see Step 3/4. This pitfall is specifically about the `mops bench` runtime.)
3. **Missing `pocket-ic` pin.** If `mops bench` (or `mops toolchain bin pocket-ic`) fails immediately with an error about an unpinned toolchain, `[toolchain] pocket-ic` is missing from `mops.toml` — pin it with `mops toolchain use pocket-ic <version>` (the error message names a concrete version) rather than trying to work around it with `dfx`.
4. **Benchmarking without `[optimize]`.** `mops bench` only runs `wasm-opt` if `mops.toml` has an `[optimize]` section — omit it and CI happily reports numbers for unoptimized Wasm, which don't represent what ships in production. If the package has benchmarks and `[optimize]` is missing, add it (with a `[toolchain] wasm-opt` pin) rather than treating "CI passes" as "CI measures the right thing" — see Step 1.
5. **Not showing versions.** Always include a step to show `mops` and `moc` versions. This helps in debugging CI issues.
6. **Not using parallel jobs.** Running formatting and tests in the same job is slower. Use separate jobs so GitHub runs them in parallel.
7. **Including `mops test` when no tests exist.** Always check if the package has a `test/` directory with `*.test.mo` files. If not, omit the `mops test` step to avoid CI failures.
8. **Including `mops bench` when no benchmarks exist.** Always check if the package has a `bench/` directory with `*.bench.mo` files. If not, omit the `mops bench` step.
9. **Old mops installation.** Avoid `npm i -g ic-mops` or `ZenVoich/setup-mops@v1`. Use `caffeinelabs/setup-mops@v1` instead.
10. **Simultaneous tool installation.** Do not install both `dfx` and `icp-cli`. Stick to one.
11. **Skipping existing tests.** If you are updating an existing CI, ensure it runs all tests and benchmarks found in the repo.
12. **Unnecessary tool installation.** Do not install `dfx` or `icp-cli` for library packages that only run `mops test` with no benchmarks. If the package has benchmarks, `pocket-ic` IS required (it is the only `mops bench` runtime) — install it via `mops toolchain bin pocket-ic` in the bench job only (plus `wasm-opt` if `[optimize]` is set). Do not install `dfx` or `icp-cli` just to run `mops bench`.
13. **`mops toolchain bin <tool>` installs the pinned tool itself.** It downloads the version pinned in `[toolchain]` if it isn't cached, so no `mops install` or `mops toolchain use` is needed before the `Make sure … is installed` steps (verified with an empty cache).
14. **`--locked` everywhere mops installs.** Add `--locked` to every `mops install`, `mops test`, `mops bench`, `mops build` and `mops check` in the workflow, including steps that run in an `examples/` directory. `mops toolchain …` and `mops sources` don't install and don't accept it. A `--locked` failure in CI means a `mops.toml` changed without its `mops.lock`: run `mops install` locally and commit the lock. The lock is stale when `mops.toml`'s dependencies changed, or a local `path` dependency's `mops.toml` changed (e.g. `examples/` depending on `"../"`); a newer release on the registry does not make it stale, since versions are exact.
15. **Missing `permissions`.** Without a top-level `permissions: contents: read`, the jobs get the repository's default token, often with write access. Add it unless a job really needs to write. Also set `persist-credentials: false` on every `actions/checkout` step: by default checkout leaves the token in the working copy's `.git/config`, where every later step — npm packages, the Prettier plugin, the mops toolchain — can read it. `permissions` limits what the token can do; `persist-credentials: false` keeps it out of reach. Omit it only in a job that pushes back to the repository.
16. **Pin `pocket-ic` 15.0.0.** 16.1.0 adds about 20,000 instructions to every bench call that writes to the heap. The version doesn't affect CI speed: `caffeinelabs/setup-mops` caches `~/.cache/mops`, keyed by `mops.toml`, so a pinned binary is downloaded once per change of the pin.
17. **Formatting Motoko with the Prettier plugin.** `prettier-plugin-motoko` is deprecated (mops CLI v3.7.0). Don't add `npm install prettier-plugin-motoko` or `prettier --plugin prettier-plugin-motoko` to a workflow, and replace them where they exist: `mops format --check` for `.mo` files, with `[toolchain] mo-fmt` pinned, and `npx -y prettier --check '**/*.{json,md}'` for the rest. `mops format` reads `.gitignore` but not `.git/info/exclude`, so it also checks local-only `.mo` files that are not listed in `.gitignore`; that only matters locally, since CI has a clean checkout.

## Verify It Works

1. **Check GitHub Actions tab.** Ensure both the `test` and `fmt` jobs are present and running.
2. **Review logs.** Verify that `mops install` correctly pulls dependencies and `mops bench` runs against PocketIC, the version pinned in `[toolchain] pocket-ic` (the `--replica` flag no longer exists as of mops CLI v3.0.0). If `mops.toml` has an `[optimize]` section, also confirm the `wasm-opt` step ran — its output should appear before the benchmark results.
3. **Check formatting.** Intentionally misformat a `.mo` file and a `.md` file and open a PR to ensure both steps of the `fmt` job fail as expected.
