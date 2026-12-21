# Contributing to Lux Anti-X-ray

## Report a problem

Use the bug form for build, loading and mining history problems. Use the detection form to describe an ordinary mining pattern that a rule might misread. Specify whether the result came from a synthetic test or a running server. The current server plugin cannot produce live alerts.

Replace player names and identifiers with fictional ones. Translate coordinates to a fictional origin while preserving distances and chunk boundaries. Never attach whole world saves, server logs, credentials, network addresses or unredacted screenshots. Keep sensitive reports out of public issues and pull requests. Use GitHub’s private reporting option if the repository offers it.

## Propose a change

Describe the player or operator problem, how to reproduce it and how to tell whether the change works. For features that need a new Calcite hook, describe what the server can actually observe and what remains unknown.

## Open a pull request

1. Start from a current checkout. Keep the change focused and link any related issue.
2. Add a small regression case in [tests/paths.calx](tests/paths.calx). For a detection rule, include an ordinary mining route that must remain unflagged and an eligible route that exercises the rule.
3. Run the [build and test commands](README.md#build-and-test). Record the compiler, SDK and server revisions, the commands you ran and any checks you skipped.
4. Explain the impact on event volume, retained data, permissions, world state and compatibility. Include matched measurements for performance claims.
5. Review the diff. Leave out local settings, build products, credentials, player information and bundled copies of the server or SDK. Preserve existing notices and credits.

## Review criteria

A missing observation stays unknown. A plugin-triggered break must never count as a player choosing a direction. Session or world boundaries must end the old trail. A review signal must never trigger automatic punishment. Changes to the visibility contract should include two observers, reconnects and a cross-chunk case.

Documentation-only changes can use a link and example check in place of compiling unchanged code. State what you verified.
