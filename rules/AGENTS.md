# MechTools Alignment Rules

Use the bundled `mechtools` skills (`decomp`, `capture-and-align`, `pack-build`, `corpus`, `upgrade-version`) whenever working on Mechabellum reverse engineering, live-game capture, catalog extraction, replay corpus analysis, or version upgrades.

Non-negotiable invariants:

1. **One game, shared by turns.** Never raise queue level to cut in line; background batches must pass `--level 0`.
2. **Pinned hashes come only from live-game recordings**, never from the simulator. A moved hash is a finding to explain, not a number to edit.
3. **Never commit `work/` artifacts or copyrighted client media.** Local decompilations, recordings, and client assets stay in `<work_root>` or local Asset-only Overlay `.mpack` files.
4. **Verify knowledge freshness before trusting rules.** Check `mct rules status`; if `STALE`, verify against the build with `mct decomp` before citing.
5. **Keep public repos clean.** `mechcore` and `mechpacks` must never depend on `mechtools` paths or embed commercial rule docs.
