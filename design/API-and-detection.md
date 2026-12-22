# Lux Anti-X-ray

## First integration target

The stock observer builds against Calcite 39039facc, Java 26.4.1 and plugin API 1.5. It stores the last 24 direct survival harvests in player session data. The server requires an explicit mine_as_player grant to receive player_mined. Lux issues no break requests. Switch to a narrow observer grant once available. No packets are intercepted and no world, seed, loot or generation settings are changed.

The stock build has no source of decoy history. It cannot flag a player. The evidence module runs against synthetic traces separately until a matching SDK and host can supply the observations below.

## Server integration contract

| Capability | What Lux needs | When information is missing |
| --- | --- | --- |
| Sent block history | A bounded per-viewer history of presentation changes, including the prior decoy before a correction. Include world, session, chunk revision, tick, order, cause and an opaque vein ID. | Discard stale, dropped or ambiguous history. Never infer receipt from server intent. |
| Mining attribution | Connect a direct player action to its removal, previous visibility and subsequent correction. Distinguish plugin follow-ups, other miners and environmental changes. | Keep an ordinary path sample only. |
| Decoy classification | A sparse, ground-only group with an actual change in sent block state and no nearby competing explanation. Exclude real valuables under a decoy. | Ignore full mode, mixed groups, unchanged representations and ambiguous causes. |
| Profiles | Read native capabilities and apply validated world defaults and expiring player overrides. Preserve the operator minimum, shared chunk cache and worker execution. | Show the actual effective value. Disable unsupported controls and label restart requirements. |
| Health | Aggregate timing, cache pressure, pending updates and lost history. | Report that metrics are unavailable. Reduce optional monitoring before affecting gameplay. |

The server owns realistic fake veins, line-of-sight checks, block correction and shared packet generation. Lux owns the review rules and operator policy. Use bounded regional queries or local deltas. Avoid per-block callbacks, per-viewer chunk copies and full-world scans. Expire temporary changes on revocation, reload, disconnect and world transfer. Never enable seed protection.

## First detection experiment

1. Accept only direct successful survival mining. Track the path independently per world and player. Clear it on a session change, teleport, respawn, discontinuity or timeout.
2. Match an actual outgoing correction to the responsible harvest and a decoy sent before the approach began. Check that the miner turned, then dug toward that group for three steps.
3. Require three steps increasing the distance after a response allowance. Silence, quitting and a single lucky turn never qualify.
4. Return a staff review signal after three independent episodes in 6,000 ticks. Ignore duplicate operations and groups, and targets less than 12 blocks apart by Manhattan distance. The ten-tick response floor, distances, time windows and threshold are experimental. Test high latency before adapting them. This signal cannot establish intent.

## Decoy attribution in the observer preview

The observer links a correction by its named cause position, the player session and a retained survival break. An ordinary dig has no operation ID, so an ID is compared only when both records carry one.

The first private development host rarely had the evidence. Over six automated runs it linked 2 of 48 decoys that vanished on the client. Live chunks are encoded after they are queued, and that host did not record them. It also sampled chunks only within 12 blocks of the player.

Calcite now notes when each chunk was sent to each viewer. When a dig makes it repair a sparse vein, it records the replaced decoy, its vein and whether only ordinary ground lies beneath. If anything in between is uncertain, the record stays unknown. This is part of plugin API 1.9, merged in Calcite 9c4f9005f. The figures below come from the private build that preceded it. One run on 9c4f9005f linked all 8 of its sites, 7 with a full pattern.

| Automated flat-world test | Result |
| --- | --- |
| Sites with a linked removal | 120 of 120 over 15 runs |
| Target decoy named, in the 11 runs logged in detail | 88 of 88 sites |
| Named decoys that matched the client's packets, same 11 runs | 320 of 320 |
| Sites forming a full turn-away pattern | 80 of 120 |

Where no pattern formed, the logged runs show the host had the evidence and the plugin's own rule rejected the route. A likely reason is that digging away past a side arm of the vein first looks like moving closer. This has not been traced.

Two details affect tests. The host can refuse a dig, which leaves a start with no harvest. Superflat chunks that nobody has edited are sent without decoys, so repairs there stay unknown.

These results measure attribution with automated clients, not cheating. Ordinary players, generated terrain and long sessions are untested. Lux does not accumulate suspicion.

## Next plugin stages

- Compare direct discoveries with mining depth, terrain, tool effects, visible cave ore, branch mining, blast mining and plugin-assisted breaks. Count discoveries independently of Fortune drops. Leave uncertainty visible.
- Give staff a decaying suspicion profile with a reason and a short path for each episode. Start with observation only. Never auto-ban.
- Render short, rate-limited path segments only to authorized nearby investigators using player_particles. Filter world and region, stop on revocation and never display unrevealed resources.
- Use a tracked chest for protection, detection, profiles, evidence, alerts, metrics, exemptions and language. Recheck permissions on every action. Separate alert access from settings changes. Use revision checks and show pending, active and unsupported settings truthfully.
- Validate adaptive policies with two observers, different permissions, expiry, reload and cache refresh. Compare native concealment alone with observation, realistic decoys, raycasting and temporary overrides under matched mining and traversal workloads. Track tick percentiles, bandwidth, memory, queue loss, false alerts per player-hour and missed episodes.

## Reproduce

Use Calx a0c585549dca with a compatible wasm-ld on PATH. Use the paths and PowerShell variables from the [build guide](../README.md#build-and-test) and run from the repository root. The build extracts the exact SDK in a temporary folder. It leaves a loose development plugin under build/lux_antixray.

```powershell
python -B tools/test.py $calx
python -B tools/build.py $repo $calx
```

The tests execute the Calx trail and evidence modules. They do not load a Minecraft client or verify host delivery. Before connecting the preview, replay a cross-chunk vein, a real ore under a fake, full-mode terrain, two miners in one tick, stale history, an explosion, rapid digging, an ordinary straight tunnel, a reconnect and a world switch. Compare outgoing states, including fake-to-concealed transitions, against the observer records.
