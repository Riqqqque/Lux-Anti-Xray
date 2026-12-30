# Lux Anti-X-ray 0.4.0

Lux is a staff review plugin for Minecraft Java 26.4.1 (protocol 779). It targets [Calcite API 1.26](https://github.com/ellipog/calcite/commit/8dcfb4828d181f786813fa9243d5e788090760f9). The original 0.1.0 recorder is a separate build. Lux leaves world generation and server ore settings alone. Staff decide what to do with the evidence. Lux never punishes a player.

## Server setup

Operators and staff with both `lux_antixray.inspect` and `lux_antixray.manage` receive a private report when they join. Run `/lux` to check again. The first ON/OFF value shows whether Calcite hides ores. Detection, Staff Alerts and Adaptive Rays are separate Lux switches.

Lux suggests changes to `calcite.properties` when needed. Use `hide-ores=true` for buried ores, `hide-ores-decoys=veins` for detection and `hide-ores-raycast=true` for cave walls. Restart Calcite after editing the file. Lux never changes these properties.

## First investigation

1. Run `/lux` to check concealment. The detector needs realistic vein decoys. The server operator controls them in Calcite.
2. Open `/lux settings` and enable Detection. Scoring, Staff Alerts and Adaptive Rays start off. Each switch is independent, and the last two require active detection to have an effect.
3. Use `/lux menu Alex` and select Investigations. Review a numbered episode or browse nearby players. Use `/lux investigate Alex` for the latest episode, or append its number, starting with 1 for the oldest. Stand near the route. Only the investigator receives markers. Each step has a text label. Use `/lux stop` to end playback.
4. Dismiss Case clears all retained episodes for that miner after confirmation. Review Settings on the miner's menu can exempt them from automatic analysis. Staff can still inspect the server's recent journal.

The score is a review priority. Each independent approach is worth 20 points and loses five each quarter of the retention period. Lux retains up to eight episodes per connected miner in the current world. The default lifetime is 15 minutes of server ticks. Change it in Review Settings. Disconnects, world changes and a reset of the journal sequence can end a case early. A gap interrupts the current route without deleting independent completed episodes. The Missed counter includes journal gaps and invalidations, including teleports. It is not a count of lost blocks. Pattern Window limits each leg of a turn to 2, 3, 5, 8 or 10 seconds, with a default of 5. A missing record is inconclusive. The same vein, operation or nearby site cannot produce a second score while retained.

Alerts start at 50 points by default, group later episodes for 60 seconds, and offer an editable investigation command. Set a personal minimum of 50, 75 or 90 or mute alerts. Automatic Strict Rays can request a time-limited lease on a new qualifying episode at or above the threshold. Manual requests take precedence. The server must support the request. Neither control can change the ore settings.

All permissions default to operators. Grant `lux_antixray.inspect` for basic reports and add `.investigate` for playback and dismissal, `.alerts` for notifications, `.manage` for policy and exemptions or `.strict` for ray controls, using the same `lux_antixray` prefix. Changing adaptive protection requires both management and strict rights. Keep saved plugin data with the world backup. Policy, exemptions, alert and language preferences survive restarts. Case coordinates stay in session records.

## Staff commands

Use an in-game account with `lux_antixray.inspect`. The permission defaults to operators. A named inspection needs a connected player in the same server region and world. Omit the name to inspect yourself.

| Command | Result |
| --- | --- |
| `/lux` | Effective concealment, decoy mode and raycasting |
| `/lux settings` | Manage automatic review, alerts, thresholds, retention and adaptive rays |
| `/lux language` | Cycle between client language, English and Spanish |
| `/lux alerts` | Cycle your alert filter |
| `/lux investigate <player> [episode]` | Replay recent evidence privately |
| `/lux stop` | End playback |
| `/lux help` | Editable command suggestions |
| `/lux inspect <player>` | Direct survival harvests, starts, aborts, secondary breaks, excluded harvests, sparse corrections and restored states |
| `/lux <player>` | Short inspection form. Use the explicit form if a name matches a subcommand. |
| `/lux menu <player>` | Open the five-row staff menu with spaced controls, Refresh at the bottom center and Back at the bottom left of detail pages |
| `/lux path <player>` | Show the investigator a brief trail using the same filters as the chest |
| `/lux trail` | Show personal display settings and editable shortcuts. Append `points`, `radius` or `age` to cycle one choice, or `reset` to follow server limits. |
| `/lux rays <player>` | Show whether strict rays are active. Append `on` or `off` to request or release them. This needs `lux_antixray.strict`. |
| `/lux stats` | Sample tick, chunk counter, discarded distant work, cumulative anti-X-ray time and peak terrain memory |

## Staff menu

Type `/lux ` and press Tab for available commands. Continue typing to complete online player names, trail options, ray controls or recent episode numbers.

Open `/lux menu` to start with yourself or `/lux menu Alex` to review Alex. The header shows the selected miner. Click it or the bottom-center crystals to refresh. Use the bottom-left arrow to go back.

| Dashboard | What to do |
| --- | --- |
| Protection Status | Check whether Calcite hides ores. Open it to see fake veins and raycasting. Run `/lux` for setup advice. |
| Suspicious Players | Find accessible miners in your world whose recent score meets the server threshold. Select a name to review the evidence. Your personal alert minimum does not filter this list. |
| All Players | Select an accessible player in this world, even if their score is zero. |
| Investigations | Review the selected miner. Click an episode to replay it, or use Mining Trail to see recent breaks. Mining Activity, Decoy Evidence and Strict Rays are here too. |
| Settings | Manage detection, alerts, thresholds and exemptions. Staff Options controls your language and personal alerts. My Trail controls marker count, radius and age. Server Limits shows the configured caps. |
| Statistics | Check the time and memory used by Calcite to hide blocks across the server. |
| How It Works | Learn how to evaluate a route. Command Help sends editable shortcuts to chat. |

If the list is empty, first check Detection in Settings. Mining toward a single fake vein may produce no episode. Inspect recent breaks under Investigations and look for repeated changes of direction when fake ore disappears. A score alone cannot establish intent.

## Configure Lux

First load creates [`plugins/lux_antixray/config.toml`](config.toml). Edit that file on the server. To apply it, run `plugin reload lux_antixray` from the console. Look for `Lux settings loaded`, reopen the menu and check **Server Limits**. Reloading interrupts the mining history for connected players.

The host fills missing settings and preserves existing values and comments. Lux rejects unknown names, invalid types and out-of-range numbers before replacing the running plugin. Correct the file and reload again if the log reports a problem. An invalid file at first launch prevents startup of Lux.

| Key | Default | Accepted values and effect |
| --- | --- | --- |
| `display_name` | `"Anti-X-Ray"` | 1–20 UTF-8 bytes of plain text, no surrounding spaces or formatting codes. Changes the status and chest title. |
| `trail.enabled` | `true` | Set to `false` to disable markers from both the menu and chat. Reports stay available. |
| `trail.allow_partial` | `true` | Show the retained segment with a Partial warning. Set to `false` to block incomplete trails. |
| `trail.max_points` | 24 | 1–24 eligible locations per request, newest first. |
| `trail.radius_blocks` | 32 | 1–32 blocks from the investigator, measured in three dimensions. |
| `trail.max_age_seconds` | 60 | 1–60 seconds of game time. |
| `continuity.max_pause_seconds` | 5 | 1–30 seconds between direct breaks. |
| `continuity.max_step_blocks` | 3 | 1–8 blocks, adding the absolute X, Y and Z changes. Two blocks east and one up count as three. |
| `strict_rays.enabled` | `true` | Set to `false` to disable strict ray requests. Applying the change reloads Lux, which also ends any active request. |
| `strict_rays.seconds` | 30 | 1–60 seconds before the player's normal ray checks return. |

Time limits use 20 ticks per second. A longer pause or larger step starts a fresh trail without reducing the activity counts. The viewer can lower the first three numeric limits for their own session. For example, choose four points and an eight-block radius to see only the four newest nearby breaks. Reconnecting resets those choices. A stricter server limit applies immediately, even to an existing preference.

## Reading the evidence

Reports read up to four pages of 32 records on demand. Counts cover the retained journal since the most recent detected interruption. Partial means records were lost or invalidated. Recent describes the host’s available samples and carries no completeness guarantee. A sparse correction counts a changed outgoing state from a ground-only fake vein to real or concealed terrain. It counts updates, not unique veins. Full-mode fakes, mixed targets and missing packet order cannot qualify. The restored count includes real states that replaced a hidden or fake state. These counters can overlap.

Every sparse correction has one of three causes.

- **Linked** means the host named this player's session and a block they just broke by hand. Lux also requires that break in the retained history.
- **Other Cause** covers another miner, a plugin's extra break, an explosion, a piston or the host's own ray and refresh updates.
- **Unknown** means the host could not name one exact cause, or the named break is missing.

A **Turn-Away Pattern** needs a linked change plus the path around it. The miner turns toward a lone fake vein, digs three steps closer, loses it, then digs three steps away. Two veins removed by one break, a resent chunk or a gap in the history rule it out. One pattern can still be chance. Look for repeats across separate trips and check for caves first.

## Strict Rays

Calcite normally reveals ore slightly ahead of a moving player. Strict Rays turns off that prediction for one player. Hidden blocks, decoys and the server's own settings stay the same, so protection never gets weaker. Ore in open caves may appear a moment late for them.

The request ends after the configured time, on a world change, on disconnect or when Lux reloads. It needs raycasting on the server. Another plugin's request is never replaced. Each manual request and release is written to the server log with both names.

## Build and test

Use Python 3.12, Calx nightly 202612252353 at 55c20296bf1a and wasm-ld on PATH. Run in PowerShell at the repository root. Set `$repo` to a Calcite checkout that contains commit 8dcfb482, `$server` to a folder with `calcite.exe` and `wasmtime.dll` from that commit or later, and `$eula` to an existing accepted test server EULA file.

```powershell
$calx = (Get-Command calx -CommandType Application).Source
python -B tools/test.py $calx
python -B tools/build.py --observer $server $repo $calx
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --config
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --no-grant
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --no-rays
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --evidence
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --restart
```

The build takes the SDK from the pinned commit and checks its tree, then compiles in release mode and verifies the manifest, Wasm module and Store description. A debug module exhausted the default callback budget at 128 records. The Windows fixture uses two local protocol clients, a loopback-only offline test world, a whitelist and a synthetic operator. It saves and stops the server, verifies the port closed and keeps the temporary world under the ignored build directory.

For a separate private test, place only `build/observer/lux_antixray.calcite` under the server’s `plugins/` directory. Remove duplicate copies of the same ID.

By default Calcite gives a plugin every capability it requests, so Lux needs no grant. To keep Lux read-only, deny ray control in `plugins/capabilities.toml` while the server is stopped. Reports still work without it.

```toml
[plugins.lux_antixray]
deny = ["visibility_control"]
```

With `require-trusted-plugins=true` in `calcite.properties`, Calcite withholds both mining capabilities until you grant them, even to a trusted plugin.

```toml
[plugins.lux_antixray]
grant = ["mining_observer", "visibility_control"]
```

While Calcite records or replays a session with anti-X-ray on, it withholds what players were shown. Reports, trails and Strict Rays are unavailable until the recording ends. The mining observer capability excludes the power to request mining. Calcite also requires `world_write` for filling virtual inventory slots. Lux uses it only for its staff menu. Session storage holds the active rules, personal display choices and current menu state. There is no persistent case database. Remove the archive and its section in `plugins/capabilities.toml` with the server stopped to uninstall.

To test native concealment, set `hide-ores=true`, `hide-ores-decoys=veins` and `hide-ores-raycast=true` in the disposable server’s `calcite.properties`. The plugin does not set these options. It leaves seed protection alone.

## Remaining checks

The automated fixture checks packet styling, estimated default-font widths, menu actions and live config changes. Three deliberately rejected config edits must produce the expected log errors while the prior settings keep working. The `--evidence` run digs planned routes through solid stone and compares each decoy that vanished on the client with the host's record. It checks attribution at each usable site, an alert after repeated independent approaches, automatic ray tightening, private playback and confirmed case dismissal. The run also checks neighboring unedited chunks and private playback. Automated clients cannot establish how often real miners will be flagged. Test generated terrain, ordinary branch mining, high concurrency and client rendering before relying on alerts.


## Two-player comparison

Use the same fixture arguments with `--traffic native`, `--traffic observer` or `--traffic review`. The first omits Lux. The second loads Lux with automatic scoring off. The third enables detection and staff alerts. Use `--decoys veins` or `--decoys full`, and add `--without-rays` to disable raycasting. Each mode has its own disposable loopback world. Two protocol clients mine 60 adjacent blocks each with accelerated tools. The fixture checks the resulting block updates and records the server's last ten seconds of tick times, wire bytes, process CPU time and final working set. A fresh process has a different decoy key even with a fixed world seed. Each run is a short sample and cannot establish a real-player false alert rate or frame rate.
