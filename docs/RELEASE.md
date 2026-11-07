# Release Flow

The shared `steam-mods` release contract is authoritative. Ze Flammenwerfer's
local exception is only that all three Unity bundles must be finalized before
the mod's final Release build. That build produces the public ZIP from the
verified baseline and current 1.7 payload. An installed copy can retain different
local legacy files. Use the ZIP's extracted contents as the public content folder,
so local legacy changes never enter GitHub or Steam publication.

## GitHub Release

`.github/workflows/release-mod.yml` owns tag/release automation, not artifact
creation. Before dispatch or an automatic version-triggered run, verify that
the checked-in workflow does not compile, stage, repackage, or clobber the
frozen locally tested `ZeFlammenwerfer.zip`. If it still contains a rebuild
path, migrate or bypass that path before pushing the version commit.

`.github/workflows/main.yml` moves the `latest` tag when a GitHub release is published. `About/Manifest.xml` points its `manifestUri` at that `latest` tag.

## Release Prep

If asset bundles changed, rebuild them before the release commit:

```bash
./scripts/build-assetbundles.sh --full
```

When publishing a new version:

1. Capture the release notes and update `ModVersion` in
   `Directory.Build.props`.
2. Rebuild all three Unity bundles first when their sources changed.
3. Run the repository's final Release build with the exact deployment target;
   it must produce the deployed mod and `ZeFlammenwerfer.zip` together.
4. Run the required automated, package, and live tests against those deployed
   files, then record/freeze the ZIP and runtime hashes.
5. Commit and push the source, metadata, and tracked output below without
   rebuilding.
6. Upload that exact frozen ZIP to GitHub and publish its matching extracted
   public content folder to Steam.

Include the generated release artifacts that intentionally changed:

- `Directory.Build.props`
- `About/About.xml`
- `About/Manifest.xml`
- `1.7/Assemblies/ZeFlammenwerfer.dll`
- `1.7/Resources/flamethrower-*`, if asset bundles changed

RimBridge companion tools are deployed locally to the global `BridgeTools`
folder for validation. The frozen public candidate excludes them with
`BuildBridgeTools=false`; companion tools are not part of the GitHub ZIP or
Steam content.

For ordinary source-only development commits, restore generated assemblies
before committing. If the same non-release commit changes a dependency consumed
by a tracked runtime DLL, include the complete affected dependent DLL set from
one validated build instead.

## Steam Workshop

The Steam Workshop item is [3751993368](https://steamcommunity.com/sharedfiles/filedetails/?id=3751993368). `About/PublishedFileId.txt` is the permanent item id returned by the first SteamWorkshopAgent publish.

Future Steam updates should publish the frozen public content folder against the
existing `PublishedFileId.txt`, without a detached-tag or publisher rebuild. Do
not replace or regenerate that id.
