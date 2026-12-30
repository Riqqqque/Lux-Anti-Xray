# Lux Anti-X-ray

Review suspicious mining routes with private playback, expiring case histories and optional alerts for staff.

## What made that turn worth a look?

A miner turns toward a fake ore vein. Calcite replaces the vein with stone as the miner gets closer. The miner changes course again. Lux checks whether the server linked the correction to that player's own dig and whether the surrounding route supports the pattern.

One turn can be a coincidence. Lux groups independent episodes and lowers their priority over time. Open an alert to prepare an investigation command, choose a case and follow the numbered markers. Only the investigator sees them. Dismiss a case to clear the evidence.

## Getting started

- Use Calcite 1.0.2 with plugin API 1.26 and Minecraft Java 26.4.1. Players can join with an ordinary client.
- Set `hide-ores=true` and `hide-ores-decoys=veins` in `calcite.properties` and restart Calcite. Lux reads those settings and leaves them unchanged.
- Run `/lux` to check coverage and `/lux menu <player>` to inspect activity.
- Enable automatic review in `/lux settings` when you are ready. Alerts and temporary stricter ray checks have separate switches.
- Staff can choose English or Spanish and set a personal alert threshold.

Only direct Survival mining counts toward scores. Creative breaks are excluded. Cases clear when the miner leaves.

Lux can only analyze records Calcite provides. A record shows what the server sent, not what the player saw. A high score is a reason to look closer. Lux never automatically punishes anyone.
