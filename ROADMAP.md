# Lux Anti-X-ray roadmap

**Current implementation** See the [0.4.0 guide](observer/README.md) for current source features, defaults and limitations. The sections below describe design goals. Server ore settings remain read-only. Human playtesting and performance calibration are still open.

Lux brings three parts of a mining investigation together. Calcite controls which blocks reach each player. Lux analyzes the route a miner took and the evidence available at the time. Staff decide whether a pattern warrants a closer look.

[Protection](#1-protect-ores-with-calcite) · [Decoy detection](#2-detect-repeated-approaches-to-decoys) · [Mining patterns](#3-understand-how-the-player-mined) · [Profiles](#4-explain-each-review-signal) · [Investigation](#5-replay-a-mining-route) · [Admin menu](#6-manage-lux-in-game) · [Adaptive protection](#7-adjust-protection-within-server-limits) · [Testing](#8-measure-the-cost-and-check-for-mistakes)

## What ships at each stage

| Stage | What changes for the server | What has to work first |
| --- | --- | --- |
| Observer · available in source | Lux keeps a short mining trail for each active survival miner. | Builds against the [pinned SDK](observer/README.md#build-and-test). Verified with automated Java clients. |
| Evidence · preview | Connect direct harvests to the ore or terrain Calcite presented to that player. Start in observation mode with no staff alerts. | A compatible host and SDK, reliable history and a way to detect incomplete records. |
| Detection · opt-in preview | Identify independent decoy approaches and unusual mining routes. Explain why a case qualifies or was discarded. | Compare simulated routes with real client captures and ordinary mining sessions. |
| Investigation · opt-in preview | Staff get review alerts, suspicion profiles, event history and a private path replay. | Calibrated thresholds, restricted access, retention limits and reliable cleanup. |
| Administration · opt-in preview | Operators inspect protection and configure alerts, exemptions, language and monitoring in game. | Validated settings and clear reporting of which controls the host supports. |
| Adaptive protection · opt-in preview | Apply temporary stronger protection to selected players without lowering the server minimum. | Safe profile changes, expiry, client refresh and performance checks with multiple players. |

## 1. Protect ores with Calcite

Lux will build on [Calcite’s native concealment](https://github.com/ellipog/calcite/blob/39039facc6f4dc9e79e1ac3e01abc231efdebb88/docs/guide/configuration.md#anti-xray). These features belong to the server today. Lux reads the effective settings. Server operators edit the properties file separately.

| Protection | Planned operator control | Expected player experience |
| --- | --- | --- |
| Buried valuables | Show whether concealment is active and which additional block types are covered. | Enclosed valuables look like the surrounding terrain until exposed. |
| Realistic decoys | Read the vein mode selected by the server operator. | Fake veins disappear as a legitimate miner approaches. Real world blocks and drops stay intact. |
| Dense decoys | Recognize full coverage as a separate mode. | The extra noise can obscure resources. Dense decoys never count as targeted veins. |
| Cave visibility | Show raycasting status and cost separately from buried ore protection. | Calcite can conceal eligible valuables on dark cave walls, using nearby sight lines and more distant cave connectivity. |

Lux will leave the normal seed, terrain, structure generation and real ore distribution alone. Seed protection is outside this project. Changing a visibility profile must never regenerate a chunk or write fake blocks into a save.

## 2. Detect repeated approaches to decoys

Imagine a player digging east, turning north toward a fake diamond vein, then changing course again soon after the server replaces that vein with stone. A normal branch mine can produce the same shape. Lux needs independent evidence before asking anyone to investigate.

1. **Establish the earlier view.** Match the correct player session, world and chunk revision. Confirm that a sparse decoy was already present before the approach. Keep queued and confirmed outgoing changes distinct. Neither proves what the player saw.
2. **Check the target.** Require a distinct vein containing only ordinary ground beneath the decoy. Reject mixed groups, unknown contents and nearby competing explanations.
3. **Match the correction.** Link the change in the outgoing block state to that miner’s direct harvest. Ignore unchanged representations, stale chunks, missing history, simultaneous edits with uncertain attribution, explosions and other players’ actions.
4. **Follow the next cuts.** Look for a turn toward the target and continued mining away after enough time for a response. A pause, disconnect or abandoned session alone cannot qualify.
5. **Group independent episodes.** Count a single approach once, even if several blocks change. Keep repeated corrections for the same operation, vein or nearby site from multiplying the score.

### Scoring rules

The [live detector](observer/history.calx) keeps up to eight independent episodes. Each starts at 20 points. By default, review alerts start at 50 points and each episode loses five points per quarter of a 15-minute lifetime. Playback draws only confirmed cuts. A history gap ends the current route. A completed episode has its own evidence and can outlive a gap.

The original [synthetic detector](evidence.calx) looks for three approaches within 6,000 ticks, about five minutes at 20 TPS. It requires three cuts toward a target, a correction four to six blocks away and three steps increasing the distance after a response allowance of at least ten ticks. Separate sites must be at least twelve blocks apart by Manhattan distance.

These are test parameters. Real latency, mining speed and ordinary two-block-high tunnels may change them. The [test cases](tests/paths.calx) include straight routes, repeated groups, incomplete observations and expired evidence. The [integration contract](design/API-and-detection.md) lists the data needed from Calcite.

## 3. Understand how the player mined

Lux reports turns, reversals, returns to existing branches, and grouped diamond and ancient debris discoveries. These counts provide context only. Scoring a real-ore route would require stronger evidence for each of the following confounders.

| Signal | Context Lux must check |
| --- | --- |
| Repeated turns toward hidden diamonds or ancient debris | Was the deposit already exposed in a cave, revealed by a neighbor or placed by a player? |
| Many discoveries over a short route | Compare elevation, dimension, terrain, distance between veins and the number of ordinary blocks mined. |
| Very efficient mining | Account for branch and strip mining, Haste, Efficiency, tool changes and mining speed. |
| Large apparent harvests | Count a vein independently of Fortune drops. Exclude secondary breaks requested by VeinMiner or similar plugins. |
| Sudden changes in nearby ores | Separate TNT, bed mining, pistons, fluids and other players from the miner’s decisions. |

A rich vein, a lucky tunnel or a high diamond count alone will never trigger a punishment. If Lux cannot establish the context, the profile should explain what is unknown.

## 4. Explain each review signal

Each profile shows a time-ordered list of qualifying episodes, the reasons behind each score change and a short route around the event. Scores will decay as evidence ages. Alerts will be grouped and rate-limited so that one incident cannot flood staff chat.

| Proposed score | Staff experience |
| --- | --- |
| 0–24 · Normal | No alert. |
| 25–49 · Unusual | Collect additional context within the configured limits. |
| 50–74 · Suspicious | Send a review alert to authorized staff. |
| 75–89 · High priority | Move the case up the investigation list. |
| 90–100 · Critical | Send a high-priority alert with a direct route to the evidence. |

The ranges above are design targets. In 0.4.0, staff set their own alert threshold. The score sets review priority. It does not estimate the probability of cheating. The ranges are provisional. Staff can inspect evidence and dismiss a false alert. Lux will never automatically ban a player.

The current trail and expiring cases are session-only. Longer case history will need explicit retention limits, expiry and a way for authorized staff to clear it. Keep only the evidence needed for review. Avoid collecting chat, full inventories, world seeds or copies of entire chunks.

## 5. Replay a mining route

An investigator can open a case from an alert or a player profile, select an episode and trace the route in the world. The command is `/lux investigate <player>`. It is available in 0.4.0.

| Marker | Meaning |
| --- | --- |
| Gray | Ordinary direct mining |
| Green | A confirmed discovery |
| Yellow | A change of direction under review |
| Red | A qualifying approach to a corrected decoy |
| Aqua | Ore known to have been exposed earlier |

The replay will pair colored markers with a numbered event list and text descriptions. Only the authorized investigator should receive the particles. Limit the distance, duration and number of points per update. Stop on request, permission loss, disconnect or world change. Never draw a path to a still-hidden resource.

## 6. Manage Lux in game

The `/lux menu` administration screen uses a tracked chest. Operators should be able to move between pages without reopening the inventory, see the current value before changing it and tell whether a change took effect.

| Page | Controls and information |
| --- | --- |
| Protection | Effective world settings, buried blocks, realistic or dense decoys, cave raycasting and available profiles |
| Detection | Enabled signals, review thresholds, timing windows and observation-only mode |
| Players | Suspicion level, recent discoveries, contributing events and score decay |
| Investigations | Case timeline, evidence quality, route playback and dismissal |
| Alerts | Staff notifications, severity filters, cooldowns and grouped incidents |
| Statistics | Mining activity, qualifying approaches, excluded samples, missing history and review outcomes |
| Performance | Tick cost, memory, cache activity, queue pressure and lost observations where exposed |
| Exemptions and access | Separate rights for alerts, investigations and settings. Show the scope of each exemption. |
| Language | Translatable messages and menu text with stable actions across languages |

Settings will distinguish active, pending restart and unavailable values. Lux will recheck permissions and the current settings revision before applying a change. A rejected edit should leave the working configuration intact. Commands and menus should follow the same rules.

## 7. Adjust protection within server limits

Adaptive Rays is optional. The tiers below describe future extensions. The server’s minimum protection always applies. Operators will decide which stronger profiles Lux may request and how long overrides can last.

- **Baseline** uses the configured world protection.
- **Watch** collects more evidence within a fixed budget.
- **Enhanced** can request realistic decoys or tighter cave visibility when supported.
- **Maximum** uses the strongest profile the operator allows and prioritizes staff review.

When an override expires or the player changes world, disconnects or loses eligibility, Lux should clear it. Reload and plugin shutdown must also release temporary overrides. If Calcite cannot refresh a player’s loaded chunks safely, Lux will leave the profile unchanged and explain why.

## 8. Measure the cost and check for mistakes

Lux will keep a bounded history and use nearby observations. Calcite should continue preparing and sharing chunk data off the main gameplay path. Avoid per-block plugin callbacks, full-world scans and a separate copy of every chunk for each player.

Before enabling a feature by default, compare the same world, routes, player counts, view distances and tools across these configurations.

1. Native concealment alone, then the same server with the Lux observer.
2. Sparse and dense decoys, with and without raycasting.
3. Live evidence collection, profile changes and staff playback under concurrent mining and exploration.

Record tick-time percentiles, CPU, memory, network traffic, client frame rate, cache activity and lost observations. Measure false alerts per player-hour and missed scripted episodes separately. Publish the conditions and limitations with any performance claim.

A release candidate must handle fast mining at chunk borders, two players looking at the same vein, ordinary cave exploration, reconnects, stale menus, revoked permissions and lost evidence. Verify what each client receives and confirm the saved world is unchanged by concealment.

## Help shape the tests

Open a **Mining pattern** issue with a short fictional route, timing and the expected outcome. Preserve relative distances while removing real names and locations. See [Contributing](CONTRIBUTING.md) for the reporting checklist.
