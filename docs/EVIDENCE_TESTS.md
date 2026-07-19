# Evidence Tests

The evidence tests are repeatable RimBridge-driven scenarios that produce files suitable for visual and behavioral review.

## Tank And Pipe: 16 Aim Close-Ups

Run:

```bash
./scripts/run-tank-pipe-evidence.sh
```

What it does:

- Copies `Originals/zeflammenwerfer walkthrough.rws` into the configured RimWorld save folder.
- Starts or connects to GABS game id `rimworld-direct`.
- Runs `zeflammenwerfer/render_tank_pipe_pose_sweep` through the RimBridgeServer v2 companion SDK.
- Loads the `zeflammenwerfer walkthrough` save to visual readiness.
- Poses Rocha with 16 aim targets around his occupied cell using the mod-owned `zeflammenwerfer/set_tank_pipe_pose` tool.
- Captures each pose with `rimworld/screenshot_cell_rect`.
- Copies one raw source PNG per pose and a `manifest.json` into `artifacts/rimbridge-evidence/tank-pipe-16-aims-sdk/<run-id>/`.
- Removes the temporary `__cell_rect` crop files that RimBridge creates beside the raw screenshots for this suite.

The screenshot request is intentionally narrow:

```text
x = 117
z = 114
width = 1
height = 1
paddingCells = 2
rootSize = 2.5
```

That means the evidence target is Rocha's single occupied cell. RimBridge's cell-rect screenshot tool provides safe framing around that cell; the repo evidence wrapper keeps the raw framed source image rather than the derived crop.

The pose sweep is intentionally in C#, not hard-coded as Lua target-cell math. Use `zeflammenwerfer/list_tank_pipe_pose_sweep` to inspect the current 16-pose definition, `zeflammenwerfer/set_tank_pipe_pose` to apply one pose by one-based index, or `zeflammenwerfer/render_tank_pipe_pose_sweep` to run the full async screenshot harness.

Useful overrides:

```bash
./scripts/run-tank-pipe-evidence.sh --run-id manual-check
./scripts/run-tank-pipe-evidence.sh --padding-cells 1 --root-size 2.0
./scripts/run-tank-pipe-evidence.sh --force-takeover
```

## Flame Tests

Flame behavior tests should use the same companion-tool pattern, but they should not freeze the particle system at the setup point. Set up the target state, estimate the number of ticks needed for the flame particles to travel and collide, then advance real RimWorld ticks through the SDK:

```csharp
var tick = await ctx.Game.StepTicksAsync(estimatedTicks, new RimBridgeTickOptions
{
	TimeoutMs = timeoutMs,
	PauseFirst = true
}, cancellationToken: cancellationToken);
```

`ctx.Game.StepTicksAsync` advances the paused game through real Unity update frames, so particle systems and collision callbacks run through realistic behavior instead of being inspected as static state.

## Generated Equipment Tick Regression

Use this scenario to cover Ze Flammenwerfers created directly by RimWorld's equipment generation path, such as weapons assigned to traders and world pawns. Unlike a ground-spawned weapon, the fixture weapon has never received `SpawnSetup` before it is equipped.

1. Start RimWorld through GABS with only Harmony, RimBridgeServer, Core, and Ze Flammenwerfer active.
2. Load `zeflammenwerfer walkthrough` and record the latest RimBridge log sequence.
3. Call `zeflammenwerfer/setup_generated_equipment_tick_fixture` with `pawnId` set to `Thing_Human776` (Rocha).
4. Assert that `weaponSpawned` is `false`, `owningPawnCached` is `true`, and both `refuelableCached` and `flameCompCached` are `true`.
5. Advance five paused game ticks with `rimworld/step_game_ticks`.
6. Query errors after the recorded log sequence with `rimbridge/list_logs` and assert that no `ZeFlammenwerfer.Tick` exception was emitted.

The setup tool deliberately destroys the target pawn's current equipment before adding the generated weapon. Run it only in a disposable validation session. Its `assemblyVersion` and `assemblyMvid` fields identify the exact mod binary under test, while the `*CompExists` fields distinguish a missing XML comp from a failure to initialize the mod's cached comp references.

For the defensive cache-recovery path, call `zeflammenwerfer/run_equipment_cache_recovery_regression`. The companion tool loads the walkthrough save by default, equips a newly generated weapon, deliberately clears its cached `CompRefuelable` and `ZeFlameComp` references, and advances five paused equipment ticks. A successful result requires both caches and the owning pawn reference to be present afterward. Query new RimBridge errors around the call as a second assertion that the recovery did not emit a `ZeFlammenwerfer.Tick` exception.
