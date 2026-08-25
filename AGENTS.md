# Ze Flammenwerfer Agent Guide

Ze Flammenwerfer is a C# RimWorld mod that adds a flamethrower weapon with custom fire/smoke Unity asset bundles, refueling jobs, rendering helpers, Harmony patches, and a small RimBridge tool surface for live validation.

Start here before making non-trivial changes:

- [docs/BUILD_AND_DEPENDENCIES.md](docs/BUILD_AND_DEPENDENCIES.md) for the build command, generated outputs, runtime folder policy, and dependency expectations.
- [docs/EVIDENCE_TESTS.md](docs/EVIDENCE_TESTS.md) for repeatable RimBridge companion-tool evidence suites and screenshot output conventions.
- [docs/RELEASE.md](docs/RELEASE.md) for the GitHub release workflow and pre-Steam Workshop first-publish state.
- [scripts/README.md](scripts/README.md) for local build, Unity asset bundle, and log-summary helpers.

## Working Rules

- Build from the repository root with `dotnet build Source/ZeFlammenwerfer.csproj -c Release` after C#, dependency, or project-file changes.
- For quiet local validation, use `./scripts/build-quiet.sh -c Release /p:RIMWORLD_MOD_DIR=`.
- The final release build writes the tracked runtime assembly under `1.6/Assemblies`, primarily `ZeFlammenwerfer.dll`, and produces the deployed/tested folder and ZIP that GitHub and Steam must publish unchanged.
- If `RIMWORLD_MOD_DIR` is set, the build copies the 1.6 mod payload into that RimWorld Mods directory, creates a zip there, and deploys RimBridge companion tools to the global sibling `BridgeTools/ZeFlammenwerfer` folder.
- This mod is RimWorld 1.6-only. `LoadFolders.xml` points RimWorld at the shared root plus `1.6`.
- Root `Defs`, `Resources`, `Sounds`, and `Textures` are active shared runtime payload for RimWorld 1.6. Do not move them under `1.6` unless `LoadFolders.xml` and release packaging are changed deliberately.
- Use `./scripts/build-assetbundles.sh` for Unity asset bundle rebuilds from `Originals/FlameThrowerUnity`; do not hand-copy Unity intermediates into `Resources`.
- The Steam Workshop item is `3751993368`. Keep the returned id in `About/PublishedFileId.txt` and use the normal SteamWorkshopAgent update flow for future releases.
- For live RimWorld validation, prefer loading the save named `zeflammenwerfer walkthrough`; it has a prepared test setup. `Dev quicktest` is still acceptable for fresh-colony smoke checks.
- Use existing RimBridge tools for broad orchestration: `rimworld/load_game_ready`, `rimbridge/wait_for_game_loaded`, `rimworld/list_colonists`, `rimworld/step_game_ticks`, `rimworld/screenshot_cell_rect`, and `rimbridge/list_logs`.
- Use this mod's `zeflammenwerfer/*` RimBridge tools for mod-owned state that generic RimBridge cannot see: control state, render pose/state, fuel read/write and refuel checks, flame line/collider probes, damage state, and controlled flame-damage probes.
- Prefer companion `[Tool]` harnesses for repeatable live validation sequences that need real game ticks or frames. The shell/Node wrappers are only launchers and artifact collectors; keep broad orchestration, tick stepping, and screenshots in C# companion tools such as `zeflammenwerfer/render_tank_pipe_pose_sweep`. Companion tools are local validation infrastructure and should deploy globally, not as part of the releasable mod payload.
- For UI or visible in-game validation on macOS, prefer the local `regionshot` workflow when screenshots or app/window inspection are needed.

## Commit Policy

- Normal development commits should usually be source-only. Restore generated assemblies before committing unless the commit changes a dependency consumed by a tracked runtime DLL; that dependency-coherence commit includes the complete affected dependent DLL set from one validated build.
- The final tested release commit includes DLLs and metadata from its frozen candidate. A version bump or `Configuration=Release` build alone does not make a commit release-like. Do not rebuild after the validation gate; a rebuild creates a new candidate that must be tested again.
- Do not use `.gitignore` or `git update-index --skip-worktree` as a shared policy for generated DLLs. They are tracked files and release commits must remain able to update them intentionally.
