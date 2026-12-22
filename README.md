# Lux Anti-X-ray

A server-side Minecraft project for studying how players change course while mining. Lux aims to help staff distinguish ordinary mining from repeated approaches to ore decoys.

> **Developer preview · 0.1.0**
> The current plugin records a short mining trail in memory. Decoy detection runs only in the test suite. This build offers no live X-ray protection, alerts or enforcement. For ore concealment today, use [Calcite’s built-in anti-X-ray settings](https://github.com/ellipog/calcite/blob/39039facc6f4dc9e79e1ac3e01abc231efdebb88/docs/guide/configuration.md#anti-xray).

[Full roadmap](ROADMAP.md) · [Build and test](#build-and-test) · [Private server setup](#private-server-setup) · [Detection design](design/API-and-detection.md) · [Contribute](CONTRIBUTING.md)

## Where Lux is headed

The planned plugin will use Calcite’s realistic fake veins and cave raycasting to help staff investigate unusual mining routes. Lux will look for repeated approaches to disappearing decoys, account for ordinary mining methods and show the evidence behind each alert.

The [full roadmap](ROADMAP.md) covers suspicion profiles, private path replay, the administration menu, adaptive protection, performance testing and the server changes each feature needs. Normal world generation stays unchanged. Staff retain responsibility for moderation.

## Lux 0.3.1 observer preview

[Lux 0.3.1](observer/README.md) adds a staff menu, recent mining reports, decoy evidence, staff-only trail markers and a short strict raycasting control. It needs plugin API 1.9 and the mining calls that Calcite merged in [commit 9c4f9005f](https://github.com/ellipog/calcite/commit/9c4f9005f0433c1ca1e29c6cb4b992e9f32a3a8c) on December 21, 2026. Older nightlies will not load it. There is no packaged Lux release yet, so you build it from source. The rest of this page describes 0.1.0, which builds against stock Calcite.

## What the observer does

When a survival player harvests a block, Lux records the block position, original state, server tick and operation ID. It keeps up to **24 direct harvests** for that player in the current world. Secondary breaks requested by plugins such as VeinMiner do not extend the trail.

Lux clears the trail on disconnect, respawn, a world change, a teleport event or adoption after a hot restart. A backward clock, a gap longer than 100 ticks or more than three blocks of Manhattan distance between successive samples starts a new trail. Lux writes no long-term mining log, sends no telemetry and makes no changes to blocks, drops, seeds or world generation.

The observer runs silently. There are no player commands, configuration screens or staff permissions in this preview. A successful load alone cannot verify that mining events were delivered.

## What counts as evidence?

A miner can walk past a fake vein without ever seeing it. A server can also replace a real ore with a decoy. Both cases matter when interpreting a change in direction.

The [experimental detector](evidence.calx) uses simulated corrections. It looks for a turn toward a sparse decoy followed by sustained digging away after the correction. It requires three separate qualifying episodes within 6,000 ticks for a review signal. Uncertain attribution, mixed veins and missing history disqualify the observation. These thresholds need gameplay testing. A signal alone cannot establish cheating.

The next integration requires a per-player record of the blocks Calcite actually sent. The [design notes](design/API-and-detection.md) cover that dependency, future investigation tools and the checks required before enabling alerts.

## Build and test

| Component | Development target |
| --- | --- |
| Minecraft Java | 26.4.1, protocol 779 |
| Calcite | [39039facc](https://github.com/ellipog/calcite/tree/39039facc6f4dc9e79e1ac3e01abc231efdebb88), plugin API 1.5 |
| Calx | Nightly 202612201104, commit a0c585549dca |
| Build tools | Git, Python 3.12, Calx and wasm-ld on PATH |

From the root of this project, run the following commands in PowerShell. The test suite needs only Python and the Calx toolchain. The build also needs a Calcite checkout containing the pinned commit. If you already have one, set `$repo` to its path and skip the clone.

```powershell
$calx = (Get-Command calx -CommandType Application).Source
& $calx --version
python -B tools/test.py $calx

$repo = Join-Path (Get-Location) 'build/calcite-source'
git clone --filter=blob:none --no-checkout https://github.com/ellipog/calcite.git $repo
python -B tools/build.py $repo $calx
```

The tests should print `PASS` after checking path retention, resets, evidence filters and the review threshold. The build verifies the SDK tree and formatting, type-checks source in a temporary directory, and compiles a safe-only WebAssembly module. It prints the module’s SHA-256 digest and writes two files.

```text
build/lux_antixray/
├── plugin.toml
└── plugin.wasm
```

These checks cover compilation and synthetic paths. They do not exercise server startup, packet delivery, real players or performance. There is no packaged release. Development binaries can include local source paths, so hashes may differ across builds. Keep development binaries private.

## Private server setup

Use a disposable server with the matching Calcite revision and its WebAssembly runtime. This procedure is intended for integration testing and has not yet been verified in a live session.

1. Stop the test server normally. Keep a copy of its plugin configuration.
2. From `build/`, run the matching server executable with `--pack-plugin lux_antixray` and copy the resulting `lux_antixray.calcite` into `plugins/`. Keep only one copy of the plugin ID.
3. Review the capability below. Merge it into `plugins/capabilities.toml` only if you accept the grant. Preserve existing sections and grants.
4. Start the server. Check its console for missing capabilities, duplicate plugin IDs and load failures. Use an ordinary survival account to test mining. Expect no chat output.

```toml
[plugins.lux_antixray]
grant = ["mine_as_player"]
```

The [pinned API](https://github.com/ellipog/calcite/blob/39039facc6f4dc9e79e1ac3e01abc231efdebb88/docs/plugins/api/events.md#player_mined) requires this explicit grant for the mining event. It also permits requesting additional breaks. Lux only observes harvests. The manifest also requests `events` and `persistence` for event subscriptions and session storage. No native trust setting is required.

To remove Lux, stop the server, remove its plugin archive and its grant, then start the server again. Leave the world and other plugins’ data in place.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Git cannot resolve the SDK tree | Verify that the checkout contains the pinned commit. A shallow clone may omit it. |
| Calx cannot find the SDK | Run the build script from the project root. It stages the matching SDK automatically. |
| Linking fails | Check that `wasm-ld` is available to the build process and verify the compiler revision. |
| The console reports a missing capability | Check the exact plugin ID, grant and server revision. Restart the test server after changing grants. |
| No alerts appear | This preview has no live alerts. Use the synthetic tests to exercise detection. |

## Feedback

Open an issue for a reproducible problem or a proposed improvement. Include the exact revisions and a small, anonymized example. See [Contributing](CONTRIBUTING.md) before sharing traces or opening a pull request.
