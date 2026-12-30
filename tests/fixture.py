"""Test Lux in an isolated Windows Calcite world. Keep the disposable world and log."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import tomllib
import zipfile

api = runpy.run_path(str(Path(__file__).with_name("client.py")))
Client, chat_runs, offline_id = (api[name] for name in ("Client", "chat_runs", "offline_id"))
BUILD = Path(__file__).resolve().parents[1] / "build"
STAFF, MINER = "LuxStaff", "LuxMiner"
ID = "lux_antixray"


def prepare(server, plugin, eula, policy, strict, deep):
    if "eula=true" not in eula.read_text(encoding="utf-8-sig").splitlines():
        raise ValueError("Supply an existing, accepted test server EULA file")
    for name in ("calcite.exe", "wasmtime.dll"):
        with (server / name).open("rb") as source:
            print(name, hashlib.file_digest(source, "sha256").hexdigest(), flush=True)
    metadata = tomllib.loads((plugin / "plugin.toml").read_text(encoding="utf-8-sig"))
    if metadata["id"] != ID or not {"mining_observer", "visibility_control"} <= set(metadata["capabilities"]):
        raise ValueError("Expected the observer build of Lux Anti-X-ray")
    BUILD.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="fixture-", dir=BUILD))
    print("Fixture:", work, flush=True)
    cache = server / "cache" / "vanilla-26.4.1.data"
    if cache.is_file():
        (work / "cache").mkdir()
        shutil.copyfile(cache, work / "cache" / cache.name)
    dest = work / "plugins" / (ID + ".calcite")
    dest.parent.mkdir(parents=True)
    source = plugin.with_suffix(".calcite")
    shutil.copyfile(source, dest)
    with zipfile.ZipFile(dest) as packed:
        assert sorted(packed.namelist()) == ["assets/description.md", "plugin.toml", "plugin.wasm"]
        assert packed.read("assets/description.md") == (BUILD.parent / "store/description.md").read_bytes()
        assert all(packed.read(n) == (plugin / n).read_bytes() for n in ("plugin.toml", "plugin.wasm"))
    if policy:
        (dest.parent / "capabilities.toml").write_text(
            f'[plugins.{ID}]\n{policy}\n', encoding="utf-8")
    shutil.copyfile(eula, work / "eula.txt")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    ground = "stone" if deep else "dirt"
    (work / "server.properties").write_text(f"""server-ip=127.0.0.1
server-port={port}
online-mode=false
enforce-secure-profile=false
white-list=true
max-players=2
level-type=minecraft:flat
generator-settings={{"biome":"minecraft:plains","layers":[{{"block":"minecraft:bedrock","height":1}},{{"block":"minecraft:{ground}","height":{70 if deep else 2}}},{{"block":"minecraft:grass_block","height":1}}]}}
generate-structures=false
gamemode=survival
difficulty=peaceful
spawn-protection=0
network-compression-threshold=-1
view-distance=3
simulation-distance=3
""", encoding="utf-8")
    (work / "calcite.properties").write_text(f"""auto-update=off
require-trusted-plugins={str(strict).lower()}
heartbeat=false
chunk-workers=1
hide-ores=true
hide-ores-decoys=veins
hide-ores-raycast=true
""", encoding="utf-8")
    identities = [{"name": name, "uuid": str(offline_id(name))} for name in (STAFF, MINER)]
    (work / "whitelist.json").write_text(json.dumps(identities), encoding="utf-8")
    op = dict(identities[0], level=4, bypassesPlayerLimit=False)
    (work / "ops.json").write_text(json.dumps([op]), encoding="utf-8")
    return work, port


def query(staff, command, *parts):
    staff.wait(.12)
    staff.messages.clear()
    staff.cmd(command)
    staff.wait(5, lambda: all(any(p in m for m in staff.chat) for p in parts), command)
    staff.wait(.1)
    print(command, staff.chat, flush=True)
    return [run for packet in staff.messages for run in chat_runs(packet)]


def check_colors(runs, label, value):
    text = "".join(word for word, _ in runs)
    colors = [color for word, color in runs for _ in word]
    start = text.index(label + ": " + value)
    end = start + len(label) + 2
    assert all(c == "aqua" for c in colors[start:end]), runs
    assert all(c == "green" for c in colors[end:end + len(value)]), runs
    for bar in re.finditer(r" \| ", text):
        assert all(c == "gray" for c in colors[bar.start():bar.end()]), runs


def no_access(miner):
    for cmd in ("lux", f"lux {STAFF}", "lux menu", "lux stats", f"lux path {STAFF}", "lux trail reset", f"lux rays {STAFF} on",
                "lux settings", "lux language", "lux alerts", "lux stop", f"lux investigate {STAFF}"):
        miner.wait(.12)
        miner.messages.clear()
        miner.cmd(cmd)
        miner.wait(3, lambda: bool(miner.messages), "ordinary permission denial")
        miner.wait(.2)
        assert miner.open_count == 0 and not miner.markers
        data = b"".join(miner.messages)
        assert not any(k in data for k in (b"Mode:", b"Mined:", b"Player:", b"Decoys:", b"Markers:", b"Strict Rays:")), data
        assert any(k in data.lower() for k in (
            b"requires", b"permission", b"unknown", b"denied", b"not allowed", b"only", b"not permitted"
        )), data
    print("PASS ordinary player denied status and named query", flush=True)


def review_pages(staff, window):
    """Exercise saved staff choices, policy and confirmation in one tracked view."""
    def click(slot, title, button=0, check=4):
        staff.click(slot, button)
        staff.wait(3, lambda: staff.slots and staff.slots[check] and staff.slots[check][0] == title, title)
        staff.wait(.15)
        assert staff.open_count == 1 and staff.window == window

    click(13, "Suspicious Players")
    assert staff.slots[22][0] == "No Players Found"
    assert "Detection is off" in " ".join(staff.slots[22][1])
    click(36, "Anti-X-Ray")
    click(15, "All Players")
    assert {staff.slots[i][0] for i in (10, 12)} == {STAFF, MINER}
    click(36, "Anti-X-Ray")
    click(20, "Investigations")
    assert staff.slots[21][0] == "No Recent Episodes"
    click(10, "All Players")
    chosen = next(i for i in (10, 12) if staff.slots[i][0] == MINER)
    click(chosen, "Investigations")
    assert MINER in staff.slots[4][1][0]
    click(36, "Anti-X-Ray")
    click(22, "Review Settings")
    for slot, label in [(10, "Detection"), (12, "Staff Alerts"), (14, "Adaptive Rays")]:
        assert staff.slots[slot][0] == label + " - OFF"
        click(slot, label + " - ON", check=slot)
        click(slot, label + " - OFF", check=slot)
    for slot, current, next_value in [(16, "- 50.", "- 60."), (19, "- 60 Seconds.", "- 120 Seconds."),
                                      (21, "- 15 Minutes.", "- 30 Minutes."), (25, "- 5 Seconds.", "- 8 Seconds.")]:
        for button, expected in [(0, next_value), (1, current)]:
            staff.click(slot, button)
            staff.wait(3, lambda: staff.slots[slot] and staff.slots[slot][1][0] == expected, expected)
            staff.wait(.15)
    click(23, "Exemption")
    click(36, "Review Settings")
    assert staff.slots[23][0] == "Exempt - OFF"
    for expected in ("ON", "OFF"):
        click(23, "Exemption")
        click(12, "Review Settings")
        assert staff.slots[23][0] == "Exempt - " + expected
    click(32, "Staff Options")
    assert staff.slots[12][1][0] == "Detection is off on this server."
    click(12, "Alerts - 75+", check=12)
    lore = " ".join(staff.slots[12][1])
    assert "75+ means a review score of 75 or more." in lore and "Server Minimum: 50/100" in lore, lore
    click(36, "Review Settings")
    for slot, phrase in [(10, "20 points"), (12, "alert permission"), (14, "high-scoring"),
                         (16, "Adaptive Rays"), (19, "separate cooldowns"), (21, "15, 10, 5"),
                         (23, "Manual inspection"), (25, "turning away")]:
        assert phrase in " ".join(staff.slots[slot][1]), staff.slots[slot]
    click(10, "Detection - ON", check=10)
    click(12, "Staff Alerts - ON", check=12)
    staff.click(16, 1)
    staff.wait(3, lambda: staff.slots[16][1][0] == "- 90.", "server minimum")
    staff.wait(.15)
    click(32, "Staff Options")
    assert staff.slots[12][1][0] == "Effective Minimum: 90/100", staff.slots[12]
    click(12, "Alerts - 90+", check=12)
    click(12, "Alerts - OFF", check=12)
    assert staff.slots[12][1][0] == "Your alerts are muted."
    click(12, "Alerts - 50+", check=12)
    click(10, "Opciones del equipo", button=1)
    assert staff.slots[36][0] == "Volver"
    assert staff.slots[12][1][0] == "Umbral efectivo: 90/100"
    assert "75+ indica" in " ".join(staff.slots[12][1])
    click(36, "Ajustes de revisi\u00f3n")
    assert "rayos adaptativos" in " ".join(staff.slots[16][1])
    click(36, "Anti-X-Ray")
    assert staff.slots[13][0] == "Jugadores sospechosos"
    click(22, "Ajustes de revisi\u00f3n")
    click(32, "Opciones del equipo")
    click(10, "Staff Options")
    click(36, "Review Settings")
    click(12, "Staff Alerts - OFF", check=12)
    click(10, "Detection - OFF", check=10)
    staff.click(16)
    staff.wait(3, lambda: staff.slots[16][1][0] == "- 50.", "restore minimum")
    staff.wait(.15)
    click(36, "Anti-X-Ray")
    print("PASS localized settings lore, server minimum override and mute", flush=True)
    print("PASS player selection, policy edits, exemptions, severity and Spanish navigation", flush=True)


def suggestions(c, line):
    """Check what a 779 client would insert, including the replacement range."""
    forward = c.handle
    replies = []
    request = getattr(c, "_suggest_id", 0) + 1
    c._suggest_id = request

    def handle(packet, body):
        forward(packet, body)
        if packet != 16:
            return
        r = api["Reader"](body)
        if r.var() != request:
            return
        start, length, count = r.var(), r.var(), r.var()
        assert start + length <= len(line) and count <= 100, (start, length, count)
        options = set()
        for _ in range(count):
            word = r.take(r.var()).decode()
            assert r.take(1) == b"\0"
            options.add(line[:start] + word + line[start+length:])
        replies.append(options)

    c.handle = handle
    try:
        c.send(15, api["vint"](request) + api["string"](line))
        c.wait(3, lambda: bool(replies), f"tab {line!r}")
        return replies[0]
    finally:
        c.handle = forward


def open_page(staff, slot, title):
    staff.click(slot)
    staff.wait(3, lambda: staff.slots[4] and staff.slots[4][0] == title, title)
    staff.wait(.15)


def panel(staff, miner):
    def page(title):
        staff.wait(3, lambda: staff.slots and staff.slots[4] and staff.slots[4][0] == title, title)
        staff.wait(.12)
        assert staff.open_count == 1 and staff.window is not None
        stats = title in ("Mining Activity", "Server Statistics", "Decoy Evidence")
        occupied = {11, 13, 15, 20, 22, 24} if stats else {10, 12, 14, 16}
        if title == "Server Limits":
            occupied.update((19, 21, 23, 25))
        if title == "Anti-X-Ray":
            occupied = {11, 13, 15, 20, 22, 24, 31}
            assert [staff.slots[i][0] for i in sorted(occupied)] == [
                "Protection Status - ON", "Suspicious Players", "All Players",
                "Investigations", "Settings", "Statistics", "How It Works"]
        if title == "How It Works":
            occupied.update((19, 25))
        assert {i for i in range(10, 35) if i % 9 not in (0, 8) and staff.slots[i]} == occupied, staff.slots
    staff.cmd("lux menu " + MINER)
    page("Anti-X-Ray")
    assert staff.menu_title == staff.slots[4][0]
    assert MINER in staff.slots[4][1][0]
    window = staff.window
    staff.click(13, 1)
    staff.wait(.15)
    assert staff.slots[4][0] == "Anti-X-Ray"
    for slot, title in [(10, "Ore Protection"), (12, "Mining Activity"), (14, "Server Statistics"),
                        (19, "My Trail"), (21, "Server Limits"), (23, "How It Works"),
                        (28, "Decoy Evidence"), (30, "Strict Rays")]:
        parent = None
        if slot in (12, 28, 30):
            parent = "Investigations"
            open_page(staff, 20, parent)
        elif slot in (19, 21):
            parent = "Review Settings"
            open_page(staff, 22, parent)
        staff.click({10: 11, 12: 32, 14: 24, 19: 28, 21: 30, 23: 31}.get(slot, slot))
        page(title)
        assert staff.slots[36][0] == "Back"
        if slot == 10:
            assert [staff.slots[i][0] for i in (10,12,14)] == ["Hiding - ON", "Decoys - Veins", "Raycasting - ON"]
        if slot == 12:
            assert staff.slots[11][1][:3] == ["- 1.", "Excluded Breaks", "- 0."], staff.slots
            assert staff.slots[24][1][0] == "- 1."
        if slot == 14:
            assert staff.slots[15][1][1] == "Checks Cut Short"
        if slot == 19:
            for index, unit, cap, prior in [(10, "Points", 24, 20), (12, "Blocks", 32, 24),
                                            (14, "Seconds", 60, 45)]:
                for button, expected in [(0, 1), (1, cap), (1, prior)]:
                    staff.click(index, button)
                    line = f"- {expected} of {cap} {unit}."
                    staff.wait(2, lambda: staff.slots[index][1][0] == line, line)
                    staff.wait(.06)
            staff.click(16)
            staff.wait(2, lambda: staff.slots[14][1][0] == "- 60 of 60 Seconds.", "reset")
            assert staff.slots[10][1][0] == "- 24 of 24 Points."
            assert staff.slots[12][1][0] == "- 32 of 32 Blocks."
        if slot == 21:
            assert staff.slots[19][0] == "Partial Trails - ON"
            assert staff.slots[21][1][0] == "- 5 Seconds."
        if slot == 23:
            assert "shows the known causes" in staff.slots[10][1][-1]
        if slot == 28:
            assert "Not Enough Data" in staff.slots[4][1][0] and staff.slots[24][1][0] == "- 0."
        if slot == 30:
            def status(wanted):
                for _ in range(20):
                    if staff.slots[10][0] == "Status - " + wanted:
                        return
                    staff.click(40)
                    staff.wait(.15)
                raise AssertionError((wanted, staff.slots[10]))
            status("OFF")
            staff.click(12)
            status("ON")
            left = int(re.search(r"\d+", staff.slots[10][1][0]).group())
            assert 25 <= left <= 30, left
            assert staff.slots[14][1][-1] == "Click to Release"
            staff.click(14)
            status("OFF")
            print("PASS strict rays applied, confirmed on a later tick and released", flush=True)
        staff.click(4)
        staff.wait(.15)
        staff.click(40)
        staff.wait(.2)
        assert staff.slots[4][0] == title
        if parent:
            open_page(staff, 36, parent)
        staff.click(36)
        page("Anti-X-Ray")
        assert staff.window == window
    review_pages(staff, window)
    staff.messages.clear()
    staff.markers.clear()
    miner.wait(.2)
    miner.markers.clear()
    open_page(staff, 20, "Investigations")
    staff.click(34)
    staff.wait(3, lambda: staff.window is None and bool(staff.markers), "staff-only particles")
    miner.wait(.35)
    assert (8.5, 100.5, 8.5) in staff.markers and not miner.markers
    print("PASS menu pages, one window, Back, refresh and staff-only trail", flush=True)


def rays_commands(staff):
    def until(text):
        for _ in range(12):
            staff.wait(.2)
            staff.messages.clear()
            staff.cmd("lux rays " + MINER)
            staff.wait(2, lambda: any("Strict Rays: " in m for m in staff.chat), "ray status")
            if any("Strict Rays: " + text in m for m in staff.chat):
                return
        raise AssertionError((text, staff.chat))
    until("OFF")
    query(staff, f"lux rays {MINER} off", "already off")
    query(staff, f"lux rays {MINER} on", "Strict Rays: Requested")
    until("ON")
    query(staff, f"lux rays {MINER} off", "Release Requested")
    until("OFF")
    query(staff, "lux rays", f"Player: {STAFF}", "Strict Rays: OFF")
    staff.wait(3)  # Stay clear of the command spam limit.
    print("PASS strict rays by command", flush=True)


def evidence(staff, miner):
    """Check that the host attributes the decoys that visibly vanish.

    Every usable site needs at least one link. Full patterns are only counted,
    since the plugin's own rule may reject a site. The host can refuse a dig in
    a superflat chunk, so refused digs are printed rather than counted as lost.
    """
    stone, seen, visits = 1, [], ([], [])
    staff.cmd("lux settings")
    staff.wait(4, lambda: staff.slots and staff.slots[4] and staff.slots[4][0] == "Review Settings", "settings")
    for slot, title in [(10, "Detection"), (12, "Staff Alerts"), (14, "Adaptive Rays")]:
        staff.wait(.2)
        staff.click(slot)
        staff.wait(3, lambda: staff.slots[slot][0] == title + " - ON", title)
    staff.wait(.2)
    staff.click(36)
    staff.wait(3, lambda: staff.slots[4][0] == "Anti-X-Ray", "home")
    staff.wait(.2)
    open_page(staff, 31, "How It Works")
    staff.click(25)
    staff.wait(3, lambda: staff.window is None, "close settings")
    query(staff, "lux", "Mode: Review")
    played = alerted = False
    untouched = 0
    staff.cmd(f"attribute {MINER} minecraft:block_break_speed base set 1024",
              f"attribute {MINER} minecraft:block_interaction_range base set 20",
              f"item replace entity {MINER} weapon.mainhand with minecraft:diamond_pickaxe")
    for site in range(8):
        cx, cy, cz = 208 + site * 160, -46, 208
        staff.cmd(f"tp {STAFF} {cx}.5 8 {cz}.5")
        staff.wait(1)
        staff.cmd(f"fill {cx} {cy} {cz} {cx} {cy + 1} {cz} air")
        staff.verify(f"if block {cx} {cy} {cz} air")
        miner.view, miner.blocks = (cx, cy, cz), {}
        staff.cmd(f"tp {MINER} {cx}.5 {cy} {cz}.5")
        miner.wait(8, lambda: miner.loc == (cx + .5, cy, cz + .5) and len(miner.blocks) >= 29**3 - 5000, "deep chunks")
        if site % 2:
            # Leave and return, so the same chunks are sent a second time.
            miner.wait(.3)
            staff.cmd(f"tp {MINER} {cx}.5 8 {cz + 192}.5")
            miner.wait(8, lambda: miner.loc[2] == cz + 192.5, "leave the site")
            miner.wait(.8)
            miner.blocks.clear()
            staff.cmd(f"tp {MINER} {cx}.5 {cy} {cz}.5")
            miner.wait(8, lambda: miner.loc[2] == cz + .5 and len(miner.blocks) >= 29**3 - 5000, "return")
        miner.wait(.6)
        miner.send(31, struct.pack(">dddffB", cx + .5, cy, cz + .5, 0., 20., 1))
        miner.send(13)  # ServerboundClientTickEnd on protocol 779
        fakes = {p for p, state in miner.blocks.items() if state not in (0, stone) and p[1] > -60}
        untouched += sum((x // 16, z // 16) != (cx // 16, cz // 16) for x, _, z in fakes)
        route = plan(fakes, (cx, cy, cz))
        print(f"Site {site}: {len(miner.blocks)} blocks, {len(fakes)} fake blocks, route {route}", flush=True)
        if route is None:
            continue
        digs, target = route
        gone = None
        for i, pos in enumerate(digs):
            miner.dig(pos)
            miner.wait(.75 if i == 6 else .25)
            staff.wait(.01)
            if gone is None and miner.blocks.get(target) == stone:
                gone = i
        assert miner.blocks.get(digs[-1]) == 0, "the last dig never reached the client"
        refused = sum(miner.blocks.get(p) != 0 for p in digs)
        staff.wait(.3)
        if any("Review: " + MINER in line for line in staff.chat):
            assert not alerted, "alerts must be grouped during the cooldown"
            assert any("/lux investigate " + MINER in line for line in staff.chat)
            assert not any("Review: " + MINER in line for line in miner.chat)
            alerted = True
            query(staff, "lux rays " + MINER, "Strict Rays: ON")
            print("PASS staff alert, investigation hint and automatic strict rays", flush=True)
        query(staff, "lux inspect " + MINER, "Turn-Away Patterns")
        text = "\n".join(staff.chat)
        row = {key: int(re.search(re.escape(key) + r": (\d+)", text).group(1)) for key in (
            "Mined", "Sparse Corrections", "Linked", "Other Cause", "Unknown", "No Record", "Unsorted", "Turn-Away Patterns")}
        print("Site", site, "refused digs", refused, "target gone at dig", gone, "partial" if "History: Partial" in text else "whole", row, flush=True)
        assert gone == 6, ("the client kept the decoy", gone)
        assert row["Linked"] > 0, ("the host linked nothing", site, row)
        assert row["Mined"] == len(digs) - refused, ("mined rows differ from the digs that went through", refused, row)
        assert row["Linked"] + row["Other Cause"] + row["Unknown"] == row["Sparse Corrections"]
        assert row["Turn-Away Patterns"] <= row["Linked"]
        wanted = "Some Evidence" if row["Linked"] else "Not Enough Data"
        assert "Coverage: " + wanted in text, text
        if row["Turn-Away Patterns"] and not played:
            staff.cmd(f"gamemode spectator {STAFF}", f"tp {STAFF} {cx}.5 {cy} {cz}.5")
            staff.wait(.55)
            staff.markers.clear()
            miner.markers.clear()
            assert "/lux investigate " + MINER + " 1" in suggestions(staff, "/lux investigate " + MINER + " ")
            query(staff, "lux investigate " + MINER, "Episode", "Only You")
            staff.wait(4, lambda: len(staff.markers) >= 3, "private playback")
            query(staff, "lux stop", "Replay: OFF")
            count = len(staff.markers)
            staff.wait(.5)
            miner.wait(.2)
            assert len(staff.markers) == count and not miner.markers
            assert all(tuple(int(v - .5) for v in point) in digs for point in staff.markers)
            print("PASS live case, private direct-cut replay and stop", flush=True)
            played = True
        seen.append(row)
        visits[site % 2].append(row)
    assert played and untouched > 0, (played, untouched)
    assert alerted, "no grouped staff alert"
    staff.cmd("gamemode survival " + STAFF)
    staff.verify("if entity @s[gamemode=survival]")
    staff.wait(.4)
    staff.cmd("lux menu " + MINER)
    staff.wait(3, lambda: staff.window and staff.slots[4][0] == "Anti-X-Ray", "case menu")
    open_page(staff, 13, "Suspicious Players")
    assert staff.slots[10][0] == MINER and not staff.slots[12]
    for slot, title in [(10, "Investigations"), (25, "Dismiss Case"), (12, "Investigations")]:
        staff.wait(.2)
        staff.click(slot)
        staff.wait(3, lambda: staff.slots[4][0] == title, f"slot {slot} -> {title}")
    assert staff.slots[21][0] == "No Recent Episodes"
    query(staff, "lux inspect " + MINER, "Review Priority: 0/100")
    print("PASS confirmed case dismissal", flush=True)
    print("PASS decoy blocks in untouched chunks:", untouched, flush=True)
    assert len(seen) >= 4, "too few usable decoy sites"
    linked = sum(bool(row["Linked"]) for row in seen)
    patterns = sum(row["Turn-Away Patterns"] for row in seen)
    print(f"PASS {len(seen)} decoys vanished on the client. The host linked {linked}, full patterns {patterns}.", flush=True)
    for name, rows in zip(("First visit", "Return visit"), visits):
        print(name, {k: sum(r[k] for r in rows) for k in ("Linked", "Sparse Corrections", "No Record", "Unsorted")}, "sites", len(rows), flush=True)


def plan(fakes, center, reach=5):
    """Two steps across, three toward a lone fake vein, then three away."""
    def far(a, b):
        return sum(abs(i - j) for i, j in zip(a, b))
    def add(p, d, n):
        return tuple(i + j * n for i, j in zip(p, d))
    for target in sorted(fakes, key=lambda p: far(p, center)):
        vein = {p for p in fakes if far(p, target) <= 2}
        around = [add(target, d, 1) for d in ((1,0,0), (-1,0,0), (0,1,0), (0,-1,0), (0,0,1), (0,0,-1))]
        # Only an anchor has arms on several sides. Its position sets the distance.
        # A neighboring anchor can look like an arm and be corrected one
        # cut early. Require a single star with no adjacent second group.
        if vein - set(around) != {target} or sum(p in fakes for p in around) < 2:
            continue
        for toward, side in [((1,0,0), (0,0,1)), ((-1,0,0), (0,0,1)), ((0,0,1), (1,0,0)), ((0,0,-1), (1,0,0)),
                             ((1,0,0), (0,0,-1)), ((-1,0,0), (0,0,-1)), ((0,0,1), (-1,0,0)), ((0,0,-1), (-1,0,0))]:
            pivot = add(target, toward, -reach)
            turn = add(pivot, toward, -3)
            digs = [add(turn, side, 3), add(turn, side, 2), add(turn, side, 1), turn, add(turn, toward, 1), add(turn, toward, 2),
                    pivot, add(pivot, side, -1), add(pivot, side, -2), add(pivot, side, -3),
                    add(pivot, side, -4)]
            if any(max(abs(i - j) for i, j in zip(p, center)) > 11 for p in [*digs, target]):
                continue
            if any(p in fakes or p == center or p[1] < -60 for p in digs):
                continue
            if add(target, toward, -1) in fakes:
                continue
            if any(far(p, pivot) <= reach for p in fakes - vein):
                continue
            return digs, target
    return None


def harvest(staff, miner, x=8):
    staff.cmd(f"setblock {x} 100 8 diamond_ore")
    staff.verify(f"if entity @a[name={MINER},gamemode=survival] if block {x} 100 8 diamond_ore")
    # Face the second ore as well when the server checks the mining ray.
    if x == 9:
        miner.send(31, struct.pack(">dddffB", 8.5, 100., 5.5, -18.435, 20., 1))
        miner.send(13)
    miner.wait(.25)
    miner.dig((x, 100, 8))
    miner.wait(1.1)
    miner.dig((x, 100, 8), finish=True)
    miner.wait(.45)
    staff.verify(f"if block {x} 100 8 air")


def config_checks(staff, miner, console, config, log):
    defaults = config.read_text(encoding="utf-8")

    def reload(text, result):
        offset = log.stat().st_size
        config.write_text(text, encoding="utf-8")
        console.write(f"plugin reload {ID}\n".encode())
        console.flush()

        def output():
            return log.read_bytes()[offset:].decode(errors="replace")

        staff.wait(6, lambda: result in output(), "reload " + result)
        # Service the other client keepalives during repeated reloads.
        miner.wait(.2)
        assert ("Lux settings loaded" in output()) == result.startswith("Lux settings loaded"), output()

    def menu():
        staff.cmd("lux menu " + MINER)
        staff.wait(3, lambda: staff.window and staff.slots and staff.slots[4], "config menu")
        staff.wait(.15)
        assert staff.menu_title == staff.slots[4][0]

    def page(slot, title):
        if slot in (19, 21):
            open_page(staff, 22, "Review Settings")
            slot = 28 if slot == 19 else 30
        elif slot == 36:
            open_page(staff, 36, "Review Settings")
        staff.click(slot)
        staff.wait(2, lambda: staff.slots[4][0] == title, title)
        staff.wait(.15)

    def help_chat():
        open_page(staff, 31, "How It Works")
        staff.messages.clear()
        staff.click(25)
        staff.wait(3, lambda: staff.window is None and any("/lux path" in m for m in staff.chat),
                   "command help")

    staff.markers.clear()
    menu()
    page(19, "My Trail")
    staff.click(12)
    staff.wait(2, lambda: staff.slots[12][1][0] == "- 1 of 32 Blocks.", "personal radius")
    page(36, "Anti-X-Ray")
    open_page(staff, 20, "Investigations")
    staff.click(34)
    staff.wait(2, lambda: staff.window is None and any("radius (1 block)" in m for m in staff.chat),
               "menu honors personal limit")
    query(staff, "lux path " + MINER, "radius (1 block)")
    assert not staff.markers
    menu()
    page(19, "My Trail")
    staff.click(16)
    staff.wait(.2)
    staff.click(12, 1)
    staff.wait(2, lambda: staff.slots[12][1][0] == "- 24 of 32 Blocks.", "personal radius before reload")
    page(36, "Anti-X-Ray")
    help_chat()
    partial = "# keep this comment\ndisplay_name = 'Ore Watch'\n[trail]\nmax_points = 7\nradius_blocks = 2\n"
    reload(partial, "Lux settings loaded. Trail limit 7, radius 2")
    merged = config.read_text(encoding="utf-8")
    expected = tomllib.loads(defaults)
    expected["display_name"] = "Ore Watch"
    expected["trail"].update(max_points=7, radius_blocks=2)
    assert "# keep this comment" in merged and tomllib.loads(merged) == expected, merged
    query(staff, "lux inspect " + MINER, "History: Partial", "Mined: 0")
    query(staff, "lux", "Ore Watch")
    menu()
    page(19, "My Trail")
    assert staff.slots[12][1][0] == "- 2 of 2 Blocks."
    assert staff.menu_title == "Ore Watch"
    staff.click(10, 1)
    staff.wait(2, lambda: staff.slots[10][1][0] == "- 4 of 7 Points.", "custom cap")
    staff.click(10)
    staff.wait(2, lambda: staff.slots[10][1][0] == "- 7 of 7 Points.", "custom cap wrap")
    page(36, "Ore Watch")
    help_chat()
    for invalid, reason in [
        ("max_points = 25", "should be from 1 to 24"),
        ('enabled = "yes"', "should be true or false"),
        ("radius_block = 2", "Unknown setting trail.radius_block"),
    ]:
        reload("[trail]\n" + invalid + "\n", reason)
        menu()
        page(21, "Server Limits")
        assert staff.slots[12][1][0] == "- 7 Points." and staff.slots[14][1][0] == "- 2 Blocks."
        page(36, "Ore Watch")
        help_chat()
    reload(defaults.replace("enabled = true", "enabled = false"), "Lux settings loaded")
    query(staff, "lux path " + MINER, "disabled")
    menu()
    open_page(staff, 20, "Investigations")
    assert staff.slots[34][0] == "Mining Trail - OFF"
    staff.click(34)
    staff.wait(.25)
    assert staff.window and not staff.markers
    open_page(staff, 36, "Anti-X-Ray")
    help_chat()
    reload(defaults.replace("[strict_rays]", "[strict_rays]\n#").replace("\nenabled = true\nseconds", "\nenabled = false\nseconds"), "Lux settings loaded")
    query(staff, f"lux rays {MINER} on", "disabled in the Lux config")
    reload(defaults.replace("\nseconds = 30", "\nseconds = 3"), "Lux settings loaded")
    query(staff, f"lux rays {MINER} on", "Strict Rays: Requested")
    staff.wait(.6)
    query(staff, "lux rays " + MINER, "Strict Rays: ON")
    staff.wait(3.2)
    query(staff, "lux rays " + MINER, "Strict Rays: OFF")
    print("PASS strict rays expire on their own", flush=True)
    reload(defaults.replace("max_age_seconds = 60", "max_age_seconds = 1"), "Lux settings loaded")
    menu()
    page(21, "Server Limits")
    assert staff.slots[16][1][0] == "- 1 Second."
    page(36, "Anti-X-Ray")
    help_chat()
    harvest(staff, miner)
    staff.wait(1.2)
    query(staff, "lux path " + MINER, "age limit (1 s)")
    reload(defaults.replace("allow_partial = true", "allow_partial = false"), "Lux settings loaded")
    harvest(staff, miner)
    query(staff, "lux path " + MINER, "History is partial")
    assert not staff.markers
    reload(defaults.replace("max_points = 24", "max_points = 1"), "Lux settings loaded")
    harvest(staff, miner)
    harvest(staff, miner, 9)
    query(staff, "lux path " + MINER, "History: Partial", "Trail Points: 1")
    assert staff.markers == [(9.5, 100.5, 8.5)], staff.markers
    reload(defaults, "Lux settings loaded. Trail limit 24, radius 32, age 60s.")
    print("PASS personal filters, server caps, newest point, partial history, merge and reload", flush=True)


def exercise(port, console, no_grant, config, log, check_config, no_rays, deep):
    with closing(Client(port, STAFF)) as staff:
        staff.join()
        staff.wait(3, lambda: any("mining_observer" in m if no_grant else "/lux settings" in m
                                 for m in staff.chat), "private setup report")
        welcome = "\n".join(staff.chat)
        if not no_grant:
            assert welcome.count("Anti-X-Ray: ON | Mode: Observe") == 1, welcome
            assert "Decoys: Veins | Raycasting: ON" in welcome, welcome
            assert "Detection: OFF | Staff Alerts: OFF" in welcome, welcome
            assert "calcite.properties" not in welcome, welcome
            assert ("visibility_control" in welcome) == no_rays, welcome
        staff.verify("")
        if no_grant:
            query(staff, "lux", "mining_observer")
            query(staff, "lux inspect " + STAFF, "mining_observer")
            assert not staff.markers and not staff.open_count
            print("PASS no mining data without explicit grant", flush=True)
            return
        runs = query(staff, "lux", "Anti-X-Ray", "Mode: Observe")
        check_colors(runs, "Mode", "Observe")
        check_colors(runs, "Decoys", "Veins")
        query(staff, "lux help", "/lux menu", "/lux path")
        targets = []
        for data in staff.messages:
            if b"click_event" not in data:
                continue
            msg = api["Reader"](data).tag()
            assert "click_event" not in msg
            for span in msg["extra"]:
                link = span["click_event"]
                assert span["color"] == "green" and link["action"] == "suggest_command"
                targets.append(link["command"])
        assert targets == ["/lux", "/lux menu ", "/lux stats", "/lux inspect ", "/lux path ", "/lux trail",
                           *([] if no_rays else ["/lux rays "]), "/lux investigate ", "/lux stop",
                           "/lux alerts", "/lux language", "/lux settings"], targets
        query(staff, "lux stats", "Sample Tick", "Total X-Ray Time")
        query(staff, "lux inspect MissingLuxUser", "unavailable")
        with closing(Client(port, MINER)) as miner:
            miner.join()
            assert not any("Anti-X-Ray:" in m or "Mode: Observe" in m or "/lux settings" in m for m in miner.chat)
            print("PASS setup report is private to admins", flush=True)
            if deep:
                evidence(staff, miner)
                return
            if no_rays:
                query(staff, f"lux rays {MINER} on", "visibility_control grant is missing")
                query(staff, "lux help", "/lux trail")
                assert not any("/lux rays" in m for m in staff.chat), staff.chat
                staff.cmd("lux menu " + MINER)
                staff.wait(3, lambda: staff.window and staff.slots and staff.slots[4], "menu without rays")
                staff.wait(.2)
                open_page(staff, 20, "Investigations")
                assert staff.slots[28] and not staff.slots[30], staff.slots[30]
                staff.click(30)
                staff.wait(.3)
                assert staff.window and staff.slots[4][0] == "Investigations"
                query(staff, "lux inspect " + MINER, "Mined: 0", "Coverage: Not Enough Data")
                print("PASS reports work without the ray control grant", flush=True)
                return
            no_access(miner)
            staff.cmd("fill 5 99 4 12 99 11 stone", "fill 5 100 4 12 102 11 air",
                      f"tp {STAFF} 10.5 100 5.5", f"tp {MINER} 8.5 100 5.5 0 20")
            miner.wait(6, lambda: miner.loc == (8.5, 100., 5.5), "miner at platform")
            miner.send(31, struct.pack(">dddffB", 8.5, 100., 5.5, 0., 20., 1))
            miner.send(13)
            staff.cmd(f"item replace entity {MINER} weapon.mainhand with minecraft:diamond_pickaxe")
            harvest(staff, miner)
            runs = query(staff, f"lux {MINER}", f"Player: {MINER}", "Mined: ")
            check_colors(runs, "Player", MINER)
            assert re.search(r"\bMined: 1\b", "\n".join(staff.chat)), staff.chat
            print("PASS survival harvest, staff status and color checks", flush=True)
            query(staff, "lux inspect " + STAFF, "Mined: 0")
            if check_config:
                config_checks(staff, miner, console, config, log)
                return
            runs = query(staff, "lux trail points", "Points: 1", "Cycle Radius", "/lux trail reset")
            check_colors(runs, "Points", "1")
            links = [api["Reader"](data).tag()["extra"][0]["click_event"]
                     for data in staff.messages if b"click_event" in data]
            assert links == [{"action": "suggest_command", "command": "/lux trail " + action}
                             for action in ("points", "radius", "age", "reset")]
            query(staff, "lux trail reset", "Points: 24", "Radius in Blocks: 32", "Age: 60 s")
            roots = suggestions(staff, "/lux ")
            assert {"/lux settings", "/lux inspect", "/lux investigate", "/lux trail"} <= roots, roots
            assert suggestions(staff, "/lux se") == {"/lux settings"}
            assert suggestions(staff, "/lux menu luxm") == {"/lux menu " + MINER}
            assert suggestions(staff, "/lux trail r") == {"/lux trail radius", "/lux trail reset"}
            assert suggestions(staff, "/lux rays " + MINER + " ") == {"/lux rays " + MINER + " on", "/lux rays " + MINER + " off"}
            assert not suggestions(miner, "/lux ")
            print("PASS command suggestions and permission filtering", flush=True)
            panel(staff, miner)
            query(staff, "lux language", "Language: en")
            query(staff, "lux language", "Idioma: es")
            query(staff, "lux help", "Investigar", "/lux investigate")
            links = [api["Reader"](data).tag()["extra"][0]["click_event"]
                     for data in staff.messages if b"click_event" in data]
            assert [entry["command"] for entry in links] == targets
            assert all(entry["action"] == "suggest_command" for entry in links)
            query(staff, "lux language", "Language: auto")
            query(staff, "lux investigate " + MINER + " 0", "episode number")
            query(staff, "lux stop", "Replay: OFF")
            rays_commands(staff)
            staff.cmd("setblock 8 100 8 obsidian")
            staff.verify("if block 8 100 8 obsidian")
            miner.wait(.2)
            # Replace the whole journal with attempts, without another harvest.
            for _ in range(68):
                miner.dig((8, 100, 8))
                miner.dig((8, 100, 8), abort=True)
                miner.wait(.055)
            miner.wait(.25)
            staff.verify("if block 8 100 8 obsidian")
            query(staff, "lux inspect " + MINER, "History: Partial", "Mined: 0",
                  "Starts: 64", "Aborts: 64", "Scoring: OFF")
            staff.cmd("lux menu " + MINER)
            staff.wait(3, lambda: staff.window and staff.slots and staff.slots[4], "full journal menu")
            staff.wait(.2)
            open_page(staff, 20, "Investigations")
            staff.click(32)
            staff.wait(3, lambda: staff.slots[4][0] == "Mining Activity", "four-page activity")
            staff.wait(.15)
            assert "Partial History" in staff.slots[4][1][0]
            assert staff.slots[11][1][0] == "- 0."
            staff.click(40)
            staff.wait(.2)
            staff.click(36)
            staff.wait(3, lambda: staff.slots[4][0] == "Investigations", "return after refresh")
            staff.messages.clear()
            staff.click(34)
            staff.wait(3, lambda: staff.window is None and any("No recent direct mining trail" in m for m in staff.chat),
                       "empty partial trail")
            print("PASS four full pages, truncated history marked partial in chat and menu", flush=True)
        staff.wait(.6)
        with closing(Client(port, MINER)) as again:
            again.join()
            query(staff, f"lux {MINER}", f"Player: {MINER}", "Mined: 0")
            print("PASS reconnect starts with an empty history", flush=True)
            query(staff, "lux path " + MINER, "No recent direct mining trail")
            staff.cmd("lux menu " + MINER)
            staff.wait(3, lambda: staff.window and staff.slots and staff.slots[4], "reopen menu")
            staff.wait(.2)
            console.write(f"deop {STAFF}\n".encode())
            console.flush()
            staff.wait(.5)
            staff.click(12)
            staff.wait(3, lambda: staff.window is None, "revoked access closes stale menu")
            staff.messages.clear()
            staff.cmd("lux")
            staff.wait(.4)
            assert not any(b"Mode:" in data for data in staff.messages)
            print("PASS server permission revoked during an open menu", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("server", "plugin", "eula"):
        parser.add_argument("--" + name, type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--setup", choices=("off", "full"), help="Verify advice for disabled or dense ore hiding")
    mode.add_argument("--no-grant", action="store_true")
    mode.add_argument("--config", action="store_true", help="Exercise config reload and rejection")
    mode.add_argument("--no-rays", action="store_true", help="Deny ray control and keep observation")
    mode.add_argument("--evidence", action="store_true", help="Measure live decoy attribution deep in solid stone")
    mode.add_argument("--restart", action="store_true", help="Check saved settings and session isolation across two processes")
    mode.add_argument("--traffic", choices=("native", "observer", "review"))
    parser.add_argument("--decoys", choices=("veins", "full"), default="veins")
    parser.add_argument("--without-rays", action="store_true")
    args = parser.parse_args()
    server = args.server.resolve()
    # Reload and evidence runs use Calcite's default, which grants what a plugin requests.
    strict = not (args.config or args.no_rays or args.evidence)
    policy = 'deny = ["visibility_control"]' if args.no_rays else ""
    if strict and not args.no_grant:
        policy = 'grant = ["mining_observer", "visibility_control"]'
    work, port = prepare(server, args.plugin, args.eula, policy, strict, args.evidence or args.traffic)
    if args.setup:
        props = work / "calcite.properties"
        text = props.read_text().replace("raycast=true", "raycast=false")
        if args.setup == "off":
            text = text.replace("hide-ores=true", "hide-ores=false").replace("decoys=veins", "decoys=false")
        else:
            text = text.replace("decoys=veins", "decoys=full")
        props.write_text(text)
    native = args.traffic == "native"
    if args.traffic:
        if native:
            (work / "plugins" / (ID + ".calcite")).rename(work / "unloaded.calcite")
        props = work / "calcite.properties"
        props.write_text(props.read_text().replace("decoys=veins", "decoys=" + args.decoys)
                         .replace("raycast=true", "raycast=" + str(not args.without_rays).lower()))
        with (work / "server.properties").open("a") as settings:
            settings.write("level-seed=8675309\n")
        print("Conditions", args.decoys, "raycast", not args.without_rays, flush=True)
    run_host(args, server, work, port, native)
    if args.restart:
        (work / "fixture.log").rename(work / "first.log")
        run_host(args, server, work, port, native, restored=True)


def saved_settings(port, restored):
    with closing(Client(port, STAFF)) as staff:
        staff.join()
        if restored:
            query(staff, "lux", "Mode: Review")
            query(staff, "lux alerts", "Alerts: 90+")
            query(staff, "lux language", "Idioma: es")
            query(staff, "lux language", "Language: auto")
            query(staff, "lux inspect", "Observations: 0", "Review Priority: 0/100")
            staff.verify("if block 8 100 8 diamond_ore")
            print("PASS saved review policy, staff preferences, clean session and unchanged ore", flush=True)
            return
        staff.cmd("setblock 8 100 8 diamond_ore")
        staff.verify("if block 8 100 8 diamond_ore")
        query(staff, "lux alerts", "Alerts: 75+")
        query(staff, "lux language", "Language: en")
        staff.cmd("lux settings")
        staff.wait(4, lambda: staff.slots and staff.slots[4][0] == "Review Settings", "settings")
        staff.wait(.2)
        staff.click(10)
        staff.wait(3, lambda: staff.slots[10][0] == "Detection - ON", "review enabled")
        staff.wait(.3)


def run_host(args, server, work, port, native, restored=False):
    log = work / "fixture.log"
    # A Calcite CI build runs its test suites unless it is told to act as the server.
    env = dict(os.environ, CALCITE_CI_ROLE="server")
    flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
    with log.open("wb") as output:
        host = subprocess.Popen([str(server / "calcite.exe")], cwd=work, stdin=subprocess.PIPE,
                                stdout=output, stderr=subprocess.STDOUT, creationflags=flags, env=env)
        try:
            deadline = time.monotonic() + 50
            while time.monotonic() < deadline:
                time.sleep(.1)
                text = log.read_text(errors="replace")
                if host.poll() is not None or "Plugin Host/ERROR" in text:
                    raise RuntimeError(text[-1200:])
                if (native or f"Loaded plugin {ID} " in text) and "Done (" in text:
                    break
            else:
                raise TimeoutError(text[-1200:])
            assert f"127.0.0.1:{port}" in text, text[-1200:]
            assert ("Anti-xray: off" in text) == (args.setup == "off"), text[-1200:]
            if args.setup:
                with closing(Client(port, STAFF)) as staff:
                    staff.join()
                    staff.wait(3, lambda: any("/lux settings" in m for m in staff.chat), "setup hint")
                    welcome = "\n".join(staff.chat)
                    print(welcome, flush=True)
                    assert ("hide-ores=true" in welcome) == (args.setup == "off")
                    assert "hide-ores-decoys=veins" in welcome and "hide-ores-raycast=true" in welcome
                    assert "restart Calcite" in welcome
                    expected = "Anti-X-Ray: OFF" if args.setup == "off" else "Anti-X-Ray: ON"
                    assert ("Decoys: Full" in welcome) == (args.setup == "full")
                    assert expected in welcome
                    links = [api["Reader"](data).tag()["extra"][0]["click_event"]
                             for data in staff.messages if b"click_event" in data]
                    assert links == [{"action": "suggest_command", "command": "/lux settings"}], links
                    query(staff, "lux", expected, "hide-ores-decoys=veins", "/lux settings")
            elif args.restart:
                saved_settings(port, restored)
            elif args.traffic:
                assert (f"Loaded plugin {ID} " in text) != native
                from traffic import traffic
                traffic(Client, STAFF, MINER, port, host, args.traffic)
            else:
                config = work / "plugins" / ID / "config.toml"
                template = (BUILD.parent / "observer/config.toml").read_text(encoding="utf-8")
                assert config.read_text(encoding="utf-8") == template
                exercise(port, host.stdin, args.no_grant, config, log, args.config, args.no_rays, args.evidence)
        finally:
            if host.poll() is None:
                host.stdin.write(b"save-all\nstop\n")
                host.stdin.flush()
            host.wait(timeout=45)
            host.stdin.close()
            text = log.read_text(errors="replace")
            if host.returncode or "Saving worlds" not in text:
                raise RuntimeError(text[-1200:])
            with socket.socket() as probe:
                probe.settimeout(.4)
                assert probe.connect_ex(("127.0.0.1", port)) != 0, "listener still open"
            print("PASS graceful save, exit and listener release", flush=True)
    faults = [line for line in text.splitlines() if "/ERROR]" in line or
              "ran out of its budget" in line or "panicked in" in line]
    expected = [] if not args.config else [
        "`max_points` should be from 1 to 24, not 25",
        "`enabled` should be true or false",
        "Unknown setting trail.radius_block",
    ]
    assert [line.partition("] ")[-1] for line in faults] == [
        "[Plugin Host/ERROR]: [lux_antixray] Check config.toml. " + reason for reason in expected
    ], faults


if __name__ == "__main__":
    main()
