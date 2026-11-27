# Ze Flammenwerfer Agent Guide

Ze Flammenwerfer is a C# RimWorld mod that adds a flamethrower weapon with custom fire/smoke Unity asset bundles, refueling jobs, rendering helpers, Harmony patches, and a small RimBridge tool surface for live validation.

Start here before making non-trivial changes:

- [docs/BUILD_AND_DEPENDENCIES.md](docs/BUILD_AND_DEPENDENCIES.md) for the build command, generated outputs, runtime folder policy, and dependency expectations.
- [docs/EVIDENCE_TESTS.md](docs/EVIDENCE_TESTS.md) for repeatable RimBridge companion-tool evidence suites and screenshot output conventions.
- [docs/RELEASE.md](docs/RELEASE.md) for the GitHub release workflow and pre-Steam Workshop first-publish state.
- [scripts/README.md](scripts/README.md) for local build, Unity asset bundle, and log-summary helpers.

## Working Rules

- Main and companion target net10.0/AnyCPU for RimWorld 1.7. The pinned SDK is in global.json.
- Use `./scripts/build-quiet.sh -c Release /p:RIMWORLD_MOD_DIR=` for a local build.
- Use `./scripts/build-quiet.sh -c Release --package` for a local ZIP without installation. This mode clears an inherited RIMWORLD_MOD_DIR.
- Use `./scripts/build-quiet.sh -c Release --check` for build, package and disposable delivery checks.
- For normal install and ZIP, set RIMWORLD_MOD_DIR to the 1.7 Mods directory and run `./scripts/build-quiet.sh -c Release`.
- The command builds the main/companion pair, installs the pair, writes Mods/ZeFlammenwerfer.zip and verifies its baseline and 1.7 contents. The companion stays outside the ZIP.
- Deployment follows the shared steam-mods companion template. `scripts/rimworld_deploy_guard.py` validates the Mods path, holds the deploy lock, refuses a running game and runs `_CopyToRimworldUnlocked`. That target calls `scripts/package.py deploy`. `Source/BridgeTools/ZeFlammenwerfer.BridgeTools.targets` builds the companion and copies it to `$(RIMWORLD_MOD_DIR)/../BridgeTools/ZeFlammenwerfer`.
- Keep the guard and the targets file as rendered from the steam-mods templates. Put mod-specific deploy logic in `scripts/package.py`.
- The command never starts or stops the game. It refuses installation while RimWorld is running.
- Write player-facing changes to `PENDING_RELEASE_NOTES.md`.
- Directory.Build.props owns ModVersion. The normal build syncs About/About.xml and About/Manifest.xml from it.
- Keep 1.6/, root Defs/, Resources/, Sounds/ and Textures/ frozen. Their bytes match Workshop 3751993368 as verified by Andreas. scripts/frozen-payload.json guards those bytes and the existing preview artwork.
- Existing complete legacy/shared payloads may differ from the public baseline. Preserve every file outside 1.7/ and the current files in `METADATA` of `scripts/package.py` in place, including bytes, inode and mtime. Keep extra historical files and local debug symbols.
- Refuse incomplete legacy runtime payloads and symlinks before any install change. Historical PDB/MDB files are optional and remain outside public ZIPs.
- Public ZIPs use the verified repository baseline plus current 1.7/metadata. Never collect legacy bytes from the installed folder. Verify installed 1.7 files against the ZIP, and verify preserved legacy file identities separately.
- RimWorld 1.6 retains `/` plus `1.6`. RimWorld 1.7 loads only `1.7`, including its copied definitions, sounds, textures and platform bundles.
- Build outputs may not target a frozen folder. Publicised references stay in project obj/ directories, never in shared NuGet caches.
- The companion restores the published RimBridgeServer.Sdk 2.0.0 package from NuGet.org.
- Keep `scripts/run-tank-pipe-evidence.sh` unchanged during this port. Its pre-existing edit belongs to Andreas.
- Current acceptance is a new game without errors. Andreas owns that smoke test. The older feature suites below are historical recipes, not gates for this bounded port.
- Current shader programs live in `1.7/Defs/ShaderDefs` and `1.7/Shaders`. Keep the Unity project for prefabs, textures, meshes and audio.
- Load the Linux bundle on Waylith so its Vulkan shaders preserve imported materials until native shader replacement. The Metal-only Mac bundle loses those materials during import.
- The bundles keep their flat names `1.7/Resources/flamethrower-{win,linux,mac}`. They do not use the shared `Resources/{Win64,Linux,MacOS}/` layout, because every platform loads the Linux bundle. Expect the validator warnings `unity.runtime-loader` and `unity.bundle-missing`.
- The native render probe needs at least two seconds to include smoke because the original smoke prefab has a one-second start delay.
- `scripts/build-assetbundles.sh` now exports only into 1.7/Resources. Preserve the existing Unity editor and legacy bundles. This port copies the bundles without rebuilding them.
- The Steam Workshop item is `3751993368`. Keep the returned id in `About/PublishedFileId.txt` and use the normal SteamWorkshopAgent update flow for future releases.
- For live RimWorld validation, prefer loading the save named `zeflammenwerfer walkthrough`; it has a prepared test setup. `Dev quicktest` is still acceptable for fresh-colony smoke checks.
- Use existing RimBridge tools for broad orchestration: `rimworld/load_game_ready`, `rimbridge/wait_for_game_loaded`, `rimworld/list_colonists`, `rimworld/step_game_ticks`, `rimworld/screenshot_cell_rect`, and `rimbridge/list_logs`.
- Use this mod's `zeflammenwerfer/*` RimBridge tools for mod-owned state that generic RimBridge cannot see: control state, render pose/state, fuel read/write and refuel checks, flame line/collider probes, damage state, and controlled flame-damage probes.
- Prefer companion `[Tool]` harnesses for repeatable live validation sequences that need real game ticks or frames. The shell/Node wrappers are only launchers and artifact collectors; keep broad orchestration, tick stepping, and screenshots in C# companion tools such as `zeflammenwerfer/render_tank_pipe_pose_sweep`. Companion tools are local validation infrastructure and should deploy globally, not as part of the releasable mod payload.
- For interactive macOS UI checks, prefer Computer Use when available. Otherwise use `brrainztools`.

## Commit Policy

- Normal development commits should usually be source-only. Restore generated assemblies before committing unless the commit changes a dependency consumed by a tracked runtime DLL; that dependency-coherence commit includes the complete affected dependent DLL set from one validated build.
- The final tested release commit includes DLLs and metadata from its frozen candidate. A version bump or `Configuration=Release` build alone does not make a commit release-like. Do not rebuild after the validation gate; a rebuild creates a new candidate that must be tested again.
- Do not use `.gitignore` or `git update-index --skip-worktree` as a shared policy for generated DLLs. They are tracked files and release commits must remain able to update them intentionally.
