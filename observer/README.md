# Lux Anti-X-ray 0.3.1 · Observer preview

This standalone WebAssembly plugin gives staff recent mining reports, personal trail controls and a read-only view of Calcite’s ore visibility settings. It needs Calcite at [commit 9c4f9005f](https://github.com/ellipog/calcite/commit/9c4f9005f0433c1ca1e29c6cb4b992e9f32a3a8c) or later, which has plugin API 1.9, on Minecraft Java 26.4.1, protocol 779. Nightlies from before December 22, 2026 are too old. There is no packaged Lux release yet. The original stock 0.1.0 source and build are separate.

**Staff review only.** Lux never scores or punishes a player and never changes world generation. It reports what the host queued, which cannot prove what a miner saw. The one control, Strict Rays, is a short precaution that a staff member starts by hand.

**Decoy evidence is new and only tested with automated clients.** The host records which decoy a dig removed when it can establish what that player was sent. It linked a removal at all 120 sites of our flat-world fixture on the build that preceded API 1.9, and at all 8 sites of one run on the merged version. Real miners and generated terrain are untested. When the host is unsure, the record stays unknown. Read **Not Enough Data** as exactly that. It never clears a player.

## Staff commands

Use an in-game account with `lux_antixray.inspect`. The permission defaults to operators. A named inspection needs a connected player in the same server region and world. Omit the name to inspect yourself.

| Command | Result |
| --- | --- |
| `/lux` | Effective concealment, decoy mode and raycasting |
| `/lux help` | Editable command suggestions |
| `/lux inspect <player>` | Direct survival harvests, starts, aborts, secondary breaks, excluded harvests, sparse corrections and restored states |
| `/lux <player>` | Short inspection form. Use the explicit form if a name matches a subcommand. |
| `/lux menu <player>` | Open the five-row staff menu with spaced controls, Refresh at the bottom center and Back at the bottom left of detail pages |
| `/lux path <player>` | Show the investigator a brief trail using the same filters as the chest |
| `/lux trail` | Show personal display settings and editable shortcuts. Append `points`, `radius` or `age` to cycle one choice, or `reset` to follow server limits. |
| `/lux rays <player>` | Show whether strict rays are active. Append `on` or `off` to request or release them. This needs `lux_antixray.strict`. |
| `/lux stats` | Sample tick, chunk counter, discarded distant work, cumulative anti-X-ray time and peak terrain memory |

## Staff menu

Open `/lux menu Alex` to review Alex. The chest title defaults to **Anti-X-ray**. Click the header or bottom-center crystals to refresh. The bottom-left arrow returns to the same player.

| Menu item | What to look for |
| --- | --- |
| Ore Protection | Which forms of concealment Calcite has enabled. The server controls these settings. |
| Mining Activity | Compare attempts, direct survival breaks, plugin-driven breaks and visibility changes. Check the history label first. |
| Server Statistics | Look for visibility checks cut short by the ray budget. Counts and time cover the server as a whole. |
| Decoy Evidence | Compare fake vein changes linked to this player's own digs with those from other or unknown causes. **No Earlier Record** counts nearby changes with no remembered image. **Type Not Recorded** counts those where the host knew the block but not whether it was fake. |
| Strict Rays | Stop Calcite revealing ore ahead of this player's movement for a short time. Refresh to confirm the change. Shown only with `lux_antixray.strict` and the `visibility_control` capability. |
| Mining Trail | Close the menu and show markers only to you. Markers identify block centers. They cannot reconstruct the player's exact movement. |
| My Trail | Left-click to advance through the available values. Right-click goes back. Each setting wraps around and includes the exact server cap. Select **Use Server Defaults** to reset all three. |
| Server Limits | Check the active limits after a reload. Only the config file can change them. |
| Review Guide | Learn why a correction might appear alongside a restoration and what to check before acting. |
| Command Help | Close the chest and send editable shortcuts to chat. Select one, edit the name and press Enter to run it. |

## Configure Lux

First load creates [`plugins/lux_antixray/config.toml`](config.toml). Edit that file on the server. To apply it, run `plugin reload lux_antixray` from the console. Look for `Lux settings loaded`, reopen the menu and check **Server Limits**. Reloading interrupts the mining history for connected players.

The host fills missing settings and preserves existing values and comments. Lux rejects unknown names, invalid types and out-of-range numbers before replacing the running plugin. Correct the file and reload again if the log reports a problem. An invalid file at first launch prevents startup of Lux.

| Key | Default | Accepted values and effect |
| --- | --- | --- |
| `display_name` | `"Anti-X-ray"` | 1–20 UTF-8 bytes of plain text, no surrounding spaces or formatting codes. Changes the status and chest title. |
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

The request ends after the configured time, on a world change, on disconnect or when Lux reloads. It needs raycasting on the server. Another plugin's request is never replaced. Each request and release is written to the server log with both names.

## Build and test

Use Python 3.12, Calx nightly 202612201104 at a0c585549dca and wasm-ld on PATH. Run in PowerShell at the repository root. Set `$repo` to a Calcite checkout that contains commit 9c4f9005f, `$server` to a folder with `calcite.exe` and `wasmtime.dll` from that commit or later, and `$eula` to an existing accepted test server EULA file.

```powershell
$calx = (Get-Command calx -CommandType Application).Source
python -B tools/test.py $calx
python -B tools/build.py --observer $server $repo $calx
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --config
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --no-grant
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --no-rays
python -B tests/fixture.py --server $server --plugin build/observer/lux_antixray --eula $eula --evidence
```

The build takes the SDK from the pinned commit and checks its tree, then compiles in release mode and verifies both archive members. A debug module exhausted the default callback budget at 128 records. The Windows fixture uses two local protocol clients, a loopback-only offline test world, a whitelist and a synthetic operator. It saves and stops the server, verifies the port closed and keeps the temporary world under the ignored build directory.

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

The automated fixture checks packet styling, estimated default-font widths, menu actions and live config changes. Three deliberately rejected config edits must produce the expected log errors while the prior settings keep working. The `--evidence` run digs planned routes through solid stone and compares each decoy that vanished on the client with the host's record. It fails if a site has no link, or if the mined rows differ from the digs that went through. It counts full Turn-Away Patterns without requiring them. About a third of sites form none, and Lux's rule for side arms is the suspected reason. The server can refuse a dig in a superflat chunk nobody has edited, so the run also prints refused digs. Real miners and generated terrain are untested. Human visual review, high concurrency, sustained performance and any false-positive rate remain open. Lux keeps no long-term case history.
