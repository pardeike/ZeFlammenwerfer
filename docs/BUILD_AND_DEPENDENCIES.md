# Build and dependencies

The current main project and RimBridge companion target .NET 10 / AnyCPU for
RimWorld 1.7. `global.json` pins the installed .NET 10.0.400 SDK.
`Directory.Build.props` owns version 1.0.0.2. The normal project build syncs
`About/About.xml` and `About/Manifest.xml` from that owner.

## Commands

Run from the repository root:

```sh
./scripts/build-quiet.sh -c Release /p:RIMWORLD_MOD_DIR=
./scripts/build-quiet.sh -c Release --package
./scripts/build-quiet.sh -c Release --check
```

The first command builds the main/companion pair without installation. The
second also writes `artifacts/package/ZeFlammenwerfer.zip`. The third adds four
focused delivery tests against disposable Mods directories. Package/check modes
clear an inherited `RIMWORLD_MOD_DIR`. Full logs stay in `artifacts/logs/build.log`.
Successful commands print only `ok`.

For the normal build, paired install and ZIP:

```sh
RIMWORLD_MOD_DIR="/path/to/RimWorld/Mods" ./scripts/build-quiet.sh -c Release
```

The main DLL goes to `Mods/ZeFlammenwerfer/1.7/Assemblies`. The matching companion
goes to the logical Mods directory's sibling `BridgeTools/ZeFlammenwerfer`.
The command writes `Mods/ZeFlammenwerfer.zip` from the verified repository
baseline plus current 1.7/metadata. It verifies installed 1.7 files against that
ZIP. Local legacy files may differ from public ZIP contents. The ZIP excludes companion and SDK assemblies. The command never starts
or stops RimWorld and refuses installation while the game runs.

The deploy uses the shared steam-mods companion template:

- `scripts/rimworld_deploy_guard.py` validates the Mods path and the macOS
  aliases, holds a global deploy lock and refuses a running game. It then runs
  the `_CopyToRimworldUnlocked` target and verifies the deployed pair.
- `_CopyToRimworldUnlocked` calls `scripts/package.py deploy`, which installs
  the payload and the ZIP.
- `Source/BridgeTools/ZeFlammenwerfer.BridgeTools.targets` restores and builds
  the companion and copies it to `$(RIMWORLD_MOD_DIR)/../BridgeTools`.

## Frozen payload

Andreas compared `1.6/`, `Defs/`, `Resources/`, `Sounds/` and `Textures/` with
Workshop item 3751993368 and confirmed matching bytes. These folders stay frozen.
`scripts/frozen-payload.json` also protects the existing preview artwork.
Existing complete legacy/shared payloads may differ from the baseline. Updates
preserve all installed files outside `1.7/`, except the version metadata in
`About/About.xml` and `About/Manifest.xml`, the mod icon `About/ModIcon.png`, and
the load mapping in `LoadFolders.xml`.
Preserved files keep their bytes, inode and mtime, including different old DLLs,
extra historical files, shared resources, and local debug symbols.

The installer refuses missing required legacy runtime files and symlinks before
changes. Historical PDB/MDB files are optional. Public ZIPs exclude those symbols
and always use baseline legacy bytes. They never collect legacy data from the
installed folder. Installation verification checks legacy preservation separately
from equality between installed 1.7 files and the ZIP.

The load mappings are:

- RimWorld 1.6: `/`, then `1.6`.
- RimWorld 1.7: only `1.7`.

Current resources live under `1.7/`. This includes both weapon definitions and
the copied job/workgiver definitions. The 1.7 asset loader loads
`1.7/Resources/flamethrower-linux` on every platform, because RimWorld 1.7
renders with Vulkan and the Metal-only Mac bundle loses its particle materials.
The bundles keep their flat names instead of the shared
`Resources/{Win64,Linux,MacOS}/` layout. This port does not rebuild bundles or
change the Unity project. Future explicit asset builds export to
`1.7/Resources` with the existing editor.

## Dependencies

The registry check on 2026-11-08 selected the newest 1.7 reference package.
`Lib.Harmony.Ref` stays at the Harmony version that Achtung, Zombieland and
Camera+ use.

| Package | Version |
| --- | --- |
| Krafs.Rimworld.Ref | 1.7.5000-unstable |
| Lib.Harmony.Ref | 3.0.0-rc.4 |
| Brrainz.RimWorld.CrossPromotion | 1.1.2 |
| TaskPubliciser | 1.0.3 |
| RimBridgeServer.Sdk | 2.0.0 from NuGet.org |

The build restores the published SDK from NuGet.org. SDK references are private
and excluded from runtime copying. CrossPromotion supplies its compatible net472 assembly for the
1.7 payload. Harmony comes from the installed Harmony mod.

Publicised game references stay under each project's `obj/publicised` directory.
The quiet wrapper uses a repository-local NuGet cache to avoid shared-cache
changes from concurrent projects. Normal builds first restore the companion,
then build it against the main DLL from the same build.

The remaining live acceptance is a new game without errors. Andreas performs
that smoke test. The historical feature evidence recipes remain in
[EVIDENCE_TESTS.md](EVIDENCE_TESTS.md); this bounded port does not rerun them.
