tdm3 GIR frame-contract comparison: #17044 frontend vs loop model (codegen only, gfx1250)

Runs
  A  users/pochang/tdm3-frame-contract (#17044, 5ac9ca54c46) + yamls/tdm3-frame-debug.yaml
     Frame contract from TensileLite GirContract.py.
  B  user/chengchingwen/loopmodel (1f1b8038535) + yamls/tdm3-loopmodel-frame-debug.yaml
     Frame contract from the loop model (UseLoopModel: [true]).
  The two YAMLs differ only by UseLoopModel. Both add StinkyTofuPrintBeforePass "StinkyIRVerifier"
  and StinkyTofuDebugPass "StinkyBuildImplicitDependencyPass,GirFrameWaits" to the st-bench originals.

Files (asm/)
  pochang.s / loopmodel.s                       final StinkyTofu assembly
  *.before-backend.stir                         region IR entering the backend (loopWithPrefetch+noLoadLoopBody)
  *.trace.log                                   Tensile log with the GIR traces ([GirToken], [GirCover], [gir-wait])

Results
                                     A (#17044)                    B (loop model)
  tagged in STIR                     137 (3 TDM, 128 ds, 6 br)     288 (3 TDM, 96 ds, 128 wmma, 61 other)
  memory tokens entering backend     0                             0
  GIR access occurrences             458                           298
  kernel s_wait_tensorcnt values     1 1 1 0 0                     0 1 1 0
  kernel s_wait_dscnt                54                            12
  kernel GIR fences                  6                             4
  kernel ds_load / v_wmma            144 / 144                     96 / 144
  loop tensorcnt / dscnt / fences    1 / 12 / 2                    1 / 4 / 2
  instruction bytes                  68800                         68496

  Both loops get one GIR RAW fence, one GIR WAR fence and s_wait_tensorcnt 1. B is software-pipelined
  (first tile's reads in the prologue, next trip's reads at the end of the loop body, no reads in
  toPGR1/GSU_3) and tags WMMAs, so GIR also grades the ds_load -> WMMA waits.

How it was run
  A: scripts/run-single-yaml.sh --config pochang.cfg --yaml yamls/tdm3-frame-debug.yaml \
       --run-dir <dir> --env LD_LIBRARY_PATH=/opt/rocm/lib:/opt/rocm/lib64 \
       --env PYTHONPATH=<this dir>/pyshim --build-only --no-validate
     pochang.cfg is examples/test.cfg with build_dir pointing at a separate #17044 worktree build.
  B: same with --config examples/test.cfg and yamls/tdm3-loopmodel-frame-debug.yaml, main worktree
     on the loop-model branch, its build rebuilt from those sources.
  Both builds carry the codegen-only toolchain patch (Architectures.py, memory_gfx.h, KernelWriter cmpasm),
  minus its CpuThreads hunk (the YAMLs set CpuThreads: 1).

Pitfalls this comparison works around
  - The venv has an editable rocisa install whose import hook (ScikitBuildRedirectingFinder) loads one
    fixed rocisa/StinkyTofu build ahead of PYTHONPATH, whatever --build-dir says.
    SKBUILD_EDITABLE_SKIP does not disable it. pyshim/sitecustomize.py removes the hook so each run
    loads its own build. Without it, StinkyTofu C++ changes are ignored until `invoke rocisa`.
  - run-single-yaml.sh reads --config after the command line, so the config's build_dir overrides
    --build-dir. Use a config per build instead.
  - On the loop-model branch, an explicit TDMPlusLdsBuf: 1 stays on without UseLoopModel, so
    tdm3-frame-debug.yaml there builds the 3-buffer kernel on memory tokens (no frame contract).
    That is not a comparison with #17044.
