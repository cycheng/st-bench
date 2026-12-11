---
name: benchmark-jichang
description: >-
  Sets up and runs Jichang silicon benchmarks with
  scripts/benchmark-jichang-commits.sh. Use when a developer asks to benchmark
  stinkytofu or hipblaslt commits, create or fill test-silicon-rel.cfg, clone
  rocm-libraries, report whether st-bench and rocm-libraries are
  behind origin, build the tensilelite gfx1250 release, rebuild it in a clean
  venv when the system rocisa hook blocks imports, install python3-joblib and
  python3-msgpack, choose a GPU, run MAF, MAB, or medium YAMLs, enable PM
  logging, report the benchmark summary, or run one YAML on the current
  checkout with scripts/run-single-yaml.sh and examples/test-silicon-rel.cfg.
---

# Benchmark Jichang commits

Drive this as an interactive setup, then run
`scripts/benchmark-jichang-commits.sh` from the `st-bench` checkout.
Do not clone, build, or start a benchmark until the user confirms that step.
If the user says "run" after a command has already been prepared, run it directly. Do not add a smoke test or extra preflight unless required information is missing.

## Progress

Copy and update this checklist:

```
- [ ] 1. Locate benchmark checkout; ask before fetch, then ask before update
- [ ] 2. Write test-silicon-rel.cfg
- [ ] 3. rocm-libraries present; ask before fetch, then ask before update (clone only if the user says yes)
- [ ] 4. Release build present (build only if the user says yes); venv rebuild if the system rocisa hook is active; libomp.so loads
- [ ] 5. joblib and msgpack import on the Python that Tensile.sh runs
- [ ] 6. Smoke-test examples/1024vgpr.yaml and tell the user it succeeded
- [ ] 7. Collect benchmark options and run
- [ ] 8. Dump summary.txt
```

## Fresh Developer Agent Prompt

One-sentence prompt for new users:

```text
Use the benchmark-jichang skill to run the standard GFX1250 MAF/MAB/Medium benchmark on <host> GPU <gpu-index>, repeat 3, validate-first-only, PM log MAF/MAB only, handle required ROCm-Libraries build fixes, and report results using the project's standard tables.
```

Full prompt template:

```text
Use the benchmark-jichang / st-bench workflow.

I want to benchmark GFX1250 YAMLs on <host> GPU <gpu-index>.

Categories to run:
- MAF
- MAB
- Medium

Run policy:
- repeat 3
- use --validate-first-only unless I explicitly say no validation
- run MAF and MAB separately
- enable PM logging for MAF and MAB
- do NOT enable PM logging for Medium
- keep raw PM logs for MAF/MAB
- use --rerun-failed when resuming
- do not run smoke tests unless something is missing or broken

Important MAB PM logging rule:
- For MAB FP4 YAMLs, use EnqueuesPerSync=5000 when PM logging is enabled, otherwise the PM effective clock samples may be too few or not meaningful.
- Do not change NumWarmups unless I explicitly ask.
- If the repo has *_eps5000.yaml FP4 MAB YAMLs, use those for PM-logged MAB FP4 runs.
- If not, create runtime YAML copies for MAB FP4/NVFP4 with EnqueuesPerSync=5000 and clearly report which YAMLs were patched.

Before running:
- confirm st-bench and rocm-libraries paths
- confirm test-silicon-rel.cfg uses HIP_VISIBLE_DEVICES=<gpu-index>
- confirm /opt/amd-apps/agt_internal/agt_internal exists and sudo -n works before enabling PM logging
- if newer rocm-libraries fails due missing cmake/modules/rocm_libraries_version_resource.cmake, add cmake to sparse checkout
- if Tensile fails with stale _rocisa.so, reinstall rocisa into the build tree and verify rocisa_import_ok

Report result:
- include output directories
- include rocm-libraries commit and st-bench commit
- include failures first, if any
- for MAF: report best/avg/std PF/s and PM freq
- for MAB: report best/avg/std TB/s, min/avg/std execution time us
- for MAB PM clocks: keep full AID0/AID1 min/avg/max in summary log, but in the chat report use compact GHz:
  GPU freq GHz, FCLK min GHz = min(AID0 min, AID1 min), GL2CLK min GHz = min(AID0 min, AID1 min)
- GL2CLK is the L2 clock signal
- for Medium: report performance only; PM logging is unnecessary
- use markdown tables unless I ask for ASCII or Excel format
```

## 1. Locate benchmark checkout

Find the directory that contains `scripts/benchmark-jichang-commits.sh`.
Run the benchmark from that directory. `workdir` in the config is this same checkout.

If that checkout is a git repo, ask before fetching. Stop until the user says yes. Do not fetch, pull, merge, or reset on your own.

After the user says yes, run this inside the checkout:

```
git fetch origin
git status -sb
git rev-list --left-right --count HEAD...@{u}
```

The left count is commits the local branch has that upstream does not. The right count is commits upstream has that the local branch does not. Tell the user the branch name and one of these:

- up to date: both counts are 0
- behind: the right count is greater than 0 and the left count is 0
- ahead: the left count is greater than 0 and the right count is 0
- diverged: both counts are greater than 0

Include the counts. If `HEAD...@{u}` fails because the branch has no upstream, say that and do not guess. A detached HEAD has no upstream; say it is detached and give the commit.

If the branch is behind and `git status -sb` shows no local changes, ask whether to update it. Stop until the user says yes. The update is `git pull --ff-only` on that branch. Afterwards, give the new HEAD. Do not merge, rebase, or reset. If the branch is ahead, diverged, detached, or has local changes, say so and do not update it.

If the user says no to the fetch, do not fetch. Say that freshness is unknown. If fetch fails, show the error and stop. Do not claim the checkout is up to date.

## 2. Write examples/test-silicon-rel.cfg

These three paths have to be right:

| Key | Meaning |
| --- | --- |
| `rocm_libraries_path` | rocm-libraries checkout the benchmark checks commits out in |
| `build_dir` | Release tensilelite build. Default: `<rocm_libraries_path>/projects/hipblaslt/tensilelite/new_rel_build_mi450` |
| `workdir` | benchmark checkout used as the benchmark working directory |

Ask for any path you cannot infer. Use absolute paths.

If `examples/test-silicon-rel.cfg` already exists, read it and confirm the three paths before rewriting. Do not replace another machine's paths without a yes.

Write this file. Set `list_file` to `<workdir>/test-lists/gfx1250.list`:

```
task_type=yaml

build_dir=<build_dir>
list_file=<workdir>/test-lists/gfx1250.list
rocm_libraries_path=<rocm_libraries_path>
workdir=<workdir>
output_root=./asm

env=ENABLE_DEBUG_STINKYTOFU_ASM=1
env=HIP_VISIBLE_DEVICES=<gpu>

docker_auto_start=false
keep_container_out=false
execution_mode=host
build_only=false
live_output=true
```

Ask which physical GPU to use before writing this file. `<gpu>` is that index (`1` means `env=HIP_VISIBLE_DEVICES=1`). If an `env=HIP_VISIBLE_DEVICES=` line is already present, replace it instead of adding a second one. The same index is passed as `--gpu` in step 7.

This file holds machine-local paths. Do not commit it unless the user asks.

Pass the same `rocm_libraries_path` as `--repo`. The script default is `~/rocm-libraries`, which is often a different tree.

## 3. Clone rocm-libraries if it is missing

The tree is ready when all of these exist:

- `<rocm_libraries_path>/.git`
- `<rocm_libraries_path>/projects/hipblaslt`
- `<rocm_libraries_path>/shared/stinkytofu`
- `<rocm_libraries_path>/shared/origami`
- `<rocm_libraries_path>/shared/mxdatagenerator`

If any are missing, ask whether to clone or sparse-checkout. Stop until the user says yes.

If the directory does not exist, clone into its parent so the resulting folder is `rocm_libraries_path`. When that folder is named `rocm-libraries`, use these commands exactly:

```
git clone --filter=blob:none --sparse git@github.com:ROCm/rocm-libraries.git

cd rocm-libraries
git sparse-checkout set projects/hipblaslt
git sparse-checkout add shared/stinkytofu
git sparse-checkout add shared/origami
git sparse-checkout add shared/mxdatagenerator
curl -o .clang-format https://raw.githubusercontent.com/ROCm/rocm-libraries/develop/.clang-format
```

Run the clone from the parent of `rocm_libraries_path`. If the target directory name is not `rocm-libraries`, pass that path as the clone destination and run the sparse-checkout and curl commands inside it. Keep the same flags and the same sparse paths.

If the repo already exists but a sparse path is missing, run only the matching `git sparse-checkout add` lines inside it. Do not clone again.

Newer hipBLASLt CMake expects the shared top-level `cmake/` directory. If a
sparse checkout build fails with missing
`cmake/modules/rocm_libraries_version_resource.cmake`, add `cmake` to the sparse
checkout and verify the file exists:

```
cd <rocm_libraries_path>
git sparse-checkout add cmake
test -f cmake/modules/rocm_libraries_version_resource.cmake
```

When the tree already exists, ask before fetching. Stop until the user says yes. Do not fetch, pull, merge, or reset on your own.

After the user says yes, run this inside `rocm_libraries_path`:

```
git fetch origin
git status -sb
git rev-list --left-right --count HEAD...@{u}
```

Use the same behind, ahead, diverged, and up-to-date counts as in step 1. Tell the user the branch name. A detached HEAD has no upstream; say it is detached and give the commit.

If the branch is behind and the only extra content is the untracked build directory, ask whether to update it. Stop until the user says yes. The update is `git pull --ff-only` on that branch. Afterwards, give the new HEAD. Do not merge, rebase, or reset. If the branch is ahead, diverged, detached, or has other local changes, say so and do not update it.

If the user named commits, check each one after the fetch with `git cat-file -e <sha>^{commit}`. If a commit is missing, say which one and stop before the benchmark. If the user said no to the fetch, skip that check and say the commits were not verified.

SSH access to `git@github.com:ROCm/rocm-libraries.git` is required. If clone or fetch fails, show the error and stop. Do not claim either repo is up to date.

## 4. Build the release if it is missing

A build is present when both files exist:

- `<build_dir>/Tensile.sh`
- `<build_dir>/tensilelite/client/tensilelite-client`

If either is missing, ask whether to build. Stop until the user says yes.

For the default `tensilelite/new_rel_build_mi450` build, run this from `<rocm_libraries_path>/projects/hipblaslt`:

```
cmake --preset tensilelite -S . -B tensilelite/new_rel_build_mi450  -DCMAKE_BUILD_TYPE=Release -DSTINKYTOFU_BUILD_TESTS=ON -DGPU_TARGETS=gfx1250
cmake --build tensilelite/new_rel_build_mi450 --parallel
```

If the user chose a different `build_dir`, use that path as `-B` instead of `tensilelite/new_rel_build_mi450`. Keep the other flags.

This compile is long. Wait until it exits, then check that both files above exist. Do not start the benchmark until they do. If cmake fails, show the error and stop.

After `Tensile.sh` exists, read which Python it runs. A system interpreter is a problem when that interpreter has an editable `rocisa` hook, usually `/usr/local/lib/python3.*/dist-packages/_editable_skbc_rocisa.pth`, whose finder points at a root-owned tree such as `/opt/amd-apps/rocm-libraries_tensilelite_v3`. `run-single-yaml.sh` and the benchmark script then fail during `from rocisa import rocIsa` with:

```
PermissionError: [Errno 13] Permission denied: '.../editable_rebuild.lock'
```

Activating a venv does not fix a `Tensile.sh` that already calls `/usr/bin/python3` by absolute path. Ask before rebuilding. Stop until the user says yes. Then create a venv without system site packages and rebuild the same `build_dir` with that interpreter. Default venv path is `$HOME/venv-tensile`.

```
python3 -m venv "$HOME/venv-tensile"
"$HOME/venv-tensile/bin/python" -m pip install -r <rocm_libraries_path>/projects/hipblaslt/tensilelite/requirements.txt
rm -rf <build_dir>
cmake --preset tensilelite -S . -B <build_dir> -DCMAKE_BUILD_TYPE=Release -DSTINKYTOFU_BUILD_TESTS=ON -DGPU_TARGETS=gfx1250 -DPython3_EXECUTABLE="$HOME/venv-tensile/bin/python"
cmake --build <build_dir> --parallel
```

Run cmake from `<rocm_libraries_path>/projects/hipblaslt`. Do not pass `--system-site-packages`. `requirements.txt` includes `joblib`, `msgpack`, and `pyyaml`; apt packages on the system interpreter are not visible inside this venv.

Wait until the build exits. `Tensile.sh` must invoke `$HOME/venv-tensile/bin/python`. With that interpreter and the `PYTHONPATH` from `Tensile.sh`, `from rocisa import rocIsa` and `from Tensile import Tensile` must succeed, and `sys.meta_path` must not contain `ScikitBuildRedirectingFinder`. `rocisa.__file__` must be under `build_dir`.

Do not tell the user to `source` the venv before `run-single-yaml.sh` or `benchmark-jichang-commits.sh`. Those scripts call `Tensile.sh`, which uses the venv interpreter by absolute path.

Newer `rocm-libraries` revisions can also fail when the source tree is newer
than the reused build-tree extension:

```
ImportError: rocisa C++ sources are newer than the built _rocisa.so
Rebuild: invoke rocisa
```

A clean rebuild should fix it. For the existing benchmark build tree, the faster
targeted fix is to overwrite the build-tree `rocisa` package using the same
Python that `Tensile.sh` runs. For the default release build:

```
cd <rocm_libraries_path>/projects/hipblaslt/tensilelite
/usr/bin/python3 -m pip install --no-deps --force-reinstall --upgrade \
  --target new_rel_build_mi450/tensilelite/rocisa ./rocisa

PYTHONPATH=<build_dir>/tensilelite/rocisa:<build_dir>/tensilelite:<rocm_libraries_path>/projects/hipblaslt/tensilelite:<rocm_libraries_path>/projects/hipblaslt/tensilelite/rocisa_stinkytofu_adaptor \
  /usr/bin/python3 -c 'from rocisa import rocIsa; print("rocisa_import_ok")'
```

If `Tensile.sh` uses a venv Python instead of `/usr/bin/python3`, use that
interpreter for both commands.

After the client exists, check that it can load `libomp.so`:

```
ldd <build_dir>/tensilelite/client/tensilelite-client | grep libomp.so
```

`run-single-yaml.sh` and the benchmark script both fail with this when it is missing:

```
tensilelite-client: error while loading shared libraries: libomp.so: cannot open shared object file: No such file or directory
```

If `ldd` reports `libomp.so => not found`, or a run already failed with that message, confirm this file exists:

```
/opt/rocm/lib/llvm/lib/x86_64-unknown-linux-gnu/libomp.so
```

Then add this line to the config, with the other `env=` lines, unless an `env=LD_LIBRARY_PATH=` line is already present:

```
env=LD_LIBRARY_PATH=/opt/rocm/lib/llvm/lib/x86_64-unknown-linux-gnu:$LD_LIBRARY_PATH
```

That is the config form of `export LD_LIBRARY_PATH=/opt/rocm/lib/llvm/lib/x86_64-unknown-linux-gnu:$LD_LIBRARY_PATH`. Do not add a second `env=LD_LIBRARY_PATH=` line. If one is already present and does not include that directory, say so and wait. If `libomp.so` is not at that path, show the error and stop. Do not start the benchmark while `ldd` still reports `libomp.so => not found`.

## 5. Install joblib and msgpack for the Python Tensile.sh runs

The benchmark imports `joblib` and `msgpack`. Check with the interpreter named in `Tensile.sh`, not whichever `python3` is first on `PATH`.

If `Tensile.sh` runs `$HOME/venv-tensile/bin/python`, those imports come from the venv `requirements.txt` install in step 4. Do not use apt for that interpreter.

If `Tensile.sh` runs the system interpreter, check:

```
python3 -c "import joblib, msgpack"
```

If that fails, install the distro packages and check again:

```
sudo apt-get install -y python3-joblib python3-msgpack
python3 -c "import joblib, msgpack"
```

Do not start the benchmark until the import succeeds on the interpreter `Tensile.sh` runs. If install fails, show the error and stop.

## 6. Smoke-test examples/1024vgpr.yaml

After the build, `libomp.so`, and Python imports are ready, run this from the benchmark checkout root. Use the config written in step 2. Do not `source` the venv.

```
./scripts/run-single-yaml.sh ./examples/test-silicon-rel.cfg ./examples/1024vgpr.yaml
```

`HIP_VISIBLE_DEVICES` in that config selects the GPU. Wait until the process exits. The initial test succeeded when the output contains `clientExit=0 (PASS)`. Tell the user that, and quote that line.

If it fails with `libomp.so: cannot open shared object file` or `editable_rebuild.lock` / `PermissionError`, apply the matching fix from step 4 and run this smoke test again. For any other failure, show the error and stop. Do not start the commit benchmark, and do not say the initial test succeeded.

## Run one YAML on the current checkout

Use this when the user wants one YAML on the checkout already at `rocm_libraries_path`. That includes a tuning sweep. Do not use `benchmark-jichang-commits.sh` for it. That script checks out commits and stashes the tree.

From the benchmark checkout root, pass the config and the YAML. Do not repeat `build_dir`, `workdir`, `execution_mode`, `HIP_VISIBLE_DEVICES`, or `build_only` as flags. The config already sets them.

```
./scripts/run-single-yaml.sh ./examples/test-silicon-rel.cfg <yaml>
```

`<yaml>` is a real file path. This script does not resolve catalog names such as `maf/f8_tn_maf.yaml`. An absolute path is fine.

With the config from step 2, output lands in the benchmark checkout:

- log: `asm/<yaml-base>/<yaml-base>.log`
- Tensile directory: `<yaml-base>.out` in `workdir`

`Tensile.sh` runs `cmake --build` before the YAML, so a stale release build is refreshed by the run.

Launch a long YAML in tmux and tee the command to a console log. Tell the user `tmux attach -t <session>` and both log paths immediately. After one short startup check, wait on a completion marker such as `__WORK_DONE__` in that log. Do not poll on a timer.

## 7. Ask what to benchmark

Ask in one turn. Use these defaults when the user does not care:

| Option | Default | Flag |
| --- | --- | --- |
| GPU index | ask; do not assume | `--gpu <n>`. Required. |
| commits | current checkout; do not change it | repeat `--commit <sha>`, or `--start` with `--end`. Never mix `--commit` with `--start`/`--end`. |
| repeat | 1 | `--repeat <n>` |
| build artifacts | cleanup by default | `benchmark-jichang-commits.sh` rebuilds each selected YAML once per invocation, reuses that fresh artifact for repeats, then removes it. Use `--keep-build-artifacts` only for debugging. |
| category | all of mab, maf, and medium | `--category mab`, `--category maf`, or `--category medium`. Omit the flag for all. This option is single-valued; `--category mab --category maf` runs only the last category. |
| yaml | all catalog YAMLs | Repeat `--yaml <path>` under `projects/hipblaslt/tensilelite/tensilelite/Utilities/tensile_generator/perf_yamls/gfx1250`. Catalog names such as `maf/f8_tn_maf.yaml` are accepted. Order is the order of the flags. |
| PM logging | no | `--enable-pm-log`. Logs every selected YAML and leaves warmup/enqueue counts unchanged. Old `--pm-log-maf`, `--pm-log-mab`, and `--force-pm-log` flags are aliases. |
| keep raw PM CSV | no | `--keep-pm-log`. Requires `--enable-pm-log`. |
| validation | first repeat only for repeated timing | Prefer `--validate-first-only` with `--repeat 3`. For faster perf-only sweeps, use `--no-validate`. |
| output-dir | `benchmark-results/<YYYYMMDD-HHMMSS>` | `--output-dir <dir>` |
| rerun failed | no | `--rerun-failed`. On resume, run selected YAMLs again when their saved status is `execution-failed`, `validation-failed`, or `no-score`. Passed and `asm-skipped` YAMLs stay skipped. |

`--enable-pm-log`, `--keep-pm-log`, `--yaml`, and `--category` are optional. `--gpu` is not. `--enable-pm-log` works for MAF, MAB, medium, and custom selected YAMLs without a whitelist.

Ask which physical GPU to use, for example `0` or `1`. Before running:

- Set or replace `env=HIP_VISIBLE_DEVICES=<n>` in the config. GPU `1` is `env=HIP_VISIBLE_DEVICES=1`.
- Pass `--gpu <n>`.

`--gpu <n>` runs the workload on that GPU and, with `--enable-pm-log`, monitors it. `agt_internal -i=0` is GPU 0. For GPU n the script passes `-i=5n` (`-i=5` for GPU 1, `-i=10` for GPU 2, `-i=15` for GPU 3). Do not pass `-i` yourself.

`--enable-pm-log` needs `/opt/amd-apps/agt_internal/agt_internal` and passwordless `sudo`. Check both before adding the flag. If either is missing, say so and run without PM logging unless the user fixes it. `--gpu` is still required.

Show the full command, then run it from the benchmark checkout root. Always pass `--config` and `--repo`.

```
./scripts/benchmark-jichang-commits.sh --repeat 3 --validate-first-only \
  --config ./examples/test-silicon-rel.cfg \
  --repo <rocm_libraries_path> \
  --output-dir ./benchmark-results/20261001-maf \
  --commit 75f256bfc \
  --commit 7fac33c60 \
  --commit 80414d879 \
  --commit 8ef6640ab \
  --gpu 1 \
  --enable-pm-log --keep-pm-log --category maf
```

Before starting, tell the user that the script stashes tracked local changes in `rocm_libraries_path` and checks out each commit there. Do not start if that checkout has unrelated work the user did not agree to stash.

The run can take a long time. Prefer launching long runs in `tmux` with a stable session name and teeing output to a console log. Immediately tell the user the `tmux attach -t <session>` command and the log path so they can watch live. If the user wants to watch output in the shared Cursor terminal instead, launch a foreground/background SSH command that streams the remote log rather than relying only on tmux. Avoid "check again in 5 minutes" style monitoring. After launch, do one short startup sanity check to catch immediate failures, then prefer an event marker or watcher that blocks until completion, such as a final `benchmark-exit.txt` file or a unique `__WORK_DONE__` line in the log. Do not repeatedly poll every 10 seconds just for status; use short waits around 10 seconds only while actively debugging a suspected hang or fresh failure.

If the user has just said "run" and previously complained not to smoke test, skip the startup sanity check and only report the PID/session and log path. Check status later only when asked or when a watcher/completion marker fires.

Wait until the process exits. Reusing the same `--output-dir` resumes; completed YAMLs are skipped. Pass `--rerun-failed` with that same output directory to run the failed selected YAMLs again. After an unexpected interruption, restore the rocm-libraries worktree manually before resuming.

The output directory stores resume metadata. A later resume must keep the same
config path, rocm-libraries path, repeat count, validation mode, and
`--enable-pm-log` setting. If the first run used `--enable-pm-log`, later
resumes in that same output directory also need `--enable-pm-log`.

To run only MAB and MAF in one output directory, either:

- run two commands with the same `--output-dir`, one for `--category maf` and
  one for `--category mab`, keeping compatible resume metadata as described
  above; or
- run one command without `--category` and exclude every medium YAML with
  repeated `--exclude-yaml medium/<name>.yaml`.

For performance-first runs where validation cost dominates, prefer:

```
./scripts/benchmark-jichang-commits.sh --repeat 3 --no-validate ...
```

Tell the user that this does not validate the numerical result. If they want
validation coverage plus faster repeated timing, prefer:

```
./scripts/benchmark-jichang-commits.sh --repeat 3 --validate-first-only ...
```

## 8. Dump the summary

When the process exits, print the full contents of `<output-dir>/summary.txt` in the reply. The script writes `summary.txt`, not `summary.log`. If the user asks for a compact view, run:

```
python3 scripts/rotate-summary.py <output-dir>/summary.txt
```

and show that rotated output.

Also give the absolute paths of:

- `summary.txt`
- `time-summary.txt`
- `results.csv`
- `failures.csv`, when it has any failure rows
- `pm-summary.csv`, when PM logging was enabled

How to read the table:

- MAB scores are max GB/s. MAF and medium scores are PFLOPS (max GFLOPS / 1000). Higher is better.
- A trailing `*` means that sample failed validation.
- A trailing `=` means the generated ASM matches the previous chronological commit.
- `0.00` means that YAML produced no finite score.

When PM logging is enabled, `summary.txt` includes a `PM Post Deep Sleep Freq
minimum` section. For MAF reports, pair each MAF score with its frequency from
that section, and mention the `PM annotation` if present. A warning such as
`active interval was too short or incomplete` means the frequency was captured
but should be treated as a weak sanity check rather than a robust clock
measurement. `pm-summary.csv` contains the per-test `sample-count`,
`interval-sample-count`, `used-sample-count`, and `all-xcd-min` values.

For MAB PM logging, `summary.txt` may also include
`PM FCLK/GL2CLK min/avg/max (best benchmark run; MHz)`. Keep that raw
summary-log detail for both AID0 and AID1. `GL2CLK` is the L2 clock signal to
inspect when the user asks about L2CLK. When reporting compact clock data in
chat or an Excel table, collapse conservatively:

- `FCLK min = min(FCLK AID0 min, FCLK AID1 min)`
- `GL2CLK min = min(GL2CLK AID0 min, GL2CLK AID1 min)`

Include `GPU freq` from the `PM Post Deep Sleep Freq minimum` section when the
user asks for clock data. Convert MHz to GHz when the user asks for GHz.
When PM logging MAB FP4 YAMLs, use `EnqueuesPerSync=5000`; otherwise the PM
effective clock samples can be too few or not meaningful. Prefer existing
`*_eps5000.yaml` variants when available, or make a runtime YAML copy that
changes only `EnqueuesPerSync`.

For compact MAF/MAB reporting:

- Use ASCII tables.
- Convert MAF raw scores to PF/s if needed, and convert MAB GB/s to TB/s.
- Include BKC and commit in summary tables when comparing systems or when the user asks for a summary table. Read BKC from `PLDM_BUNDLE` on the BMC using the `pldm-update` skill.
- Known active BKC values from 2026-11-12: a07-2 `1.7.26.13.28`; g04-2 `1.7.26.14.50`.
- When comparing hosts and the user names a base host, put the base host column before the compared host column.
- Express comparison as signed `perf diff` (`+/- x.xx%`) relative to the base score. If the user asks for "without avg, without us", use best-only score tables and omit timing.

Preferred summary comparison format, with the base host first:

```text
+--------+----------------+----------------+
| item   | <base-host>    | <other-host>   |
+--------+----------------+----------------+
| BKC    | <base-bkc>     | <other-bkc>    |
| commit | <base-commit>  | <other-commit> |
+--------+----------------+----------------+

MAF best PF/s, <base-host> as base
+--------------------------+-------------+--------------+-----------+
| test                     | <base-host> | <other-host> | perf diff |
+--------------------------+-------------+--------------+-----------+
| maf-bf16                 | ...         | ...          | +/-x.xx%  |
...
+--------------------------+-------------+--------------+-----------+

MAB best TB/s, <base-host> as base
+--------------+-------------+--------------+-----------+
| test         | <base-host> | <other-host> | perf diff |
+--------------+-------------+--------------+-----------+
| mab-bf16     | ...         | ...          | +/-x.xx%  |
...
+--------------+-------------+--------------+-----------+
```

If the process fails before writing a summary, show the error and the log path under `<output-dir>/logs/`. Do not invent scores. If the error is `libomp.so: cannot open shared object file`, add the `env=LD_LIBRARY_PATH=` line from step 4 and stop. If the error is `editable_rebuild.lock` with `PermissionError`, rebuild with the venv from step 4 and stop. Do not report scores from that run.
