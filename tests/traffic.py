"""Matched two-client workload. Run through fixture.py --traffic."""
import ctypes
import json
import time
import subprocess
import re
from contextlib import closing


def server_pid(host):
    # The Windows launcher supervises a separate server process.
    query = f"Get-CimInstance Win32_Process -Filter \"Name='calcite.exe' AND ParentProcessId={host.pid}\" | Select-Object -ExpandProperty ProcessId"
    children = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", query],
                                       creationflags=subprocess.CREATE_NO_WINDOW).split()
    assert len(children) <= 1
    return int(children[0]) if children else host.pid


def process_sample(pid):
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.OpenProcess(0x410, False, pid))
    assert handle.value
    try:
        return counters(handle)
    finally:
        kernel.CloseHandle(handle)


def counters(handle):
    times = [ctypes.c_uint64() for _ in range(4)]
    assert ctypes.windll.kernel32.GetProcessTimes(handle, *(ctypes.byref(v) for v in times))
    memory = (ctypes.c_size_t * 11)()
    assert ctypes.windll.psapi.GetProcessMemoryInfo(handle, memory, ctypes.sizeof(memory))
    return (times[2].value + times[3].value) / 1e7, memory[2]


def traffic(client, staff_name, miner_name, port, host, mode):
    with closing(client(port, staff_name)) as staff, closing(client(port, miner_name)) as miner:
        staff.join()
        miner.join()
        staff.verify("")
        if mode == "review":
            staff.cmd("lux settings")
            staff.wait(4, lambda: staff.slots and staff.slots[4][0] == "Review Settings", "settings")
            for slot, title in ((10, "Detection"), (12, "Staff Alerts")):
                staff.wait(.2)
                staff.click(slot)
                staff.wait(3, lambda: staff.slots[slot][0] == title + " - ON", title)
            staff.wait(.2)
            staff.click(36)
            staff.wait(3, lambda: staff.slots[4][0] == "Anti-X-Ray", "home")
            staff.wait(.2)
            staff.click(31)
            staff.wait(3, lambda: staff.slots[4][0] == "How It Works", "guide")
            staff.wait(.2)
            staff.click(25)
            staff.wait(3, lambda: staff.window is None, "close")
        staff.cmd("tp @a 208.5 8 208.5")
        staff.wait(.8)
        # Materialize the four test chunks before timing. A block high
        # above the tunnels keeps their surrounding rock intact.
        staff.cmd("fill 207 0 207 208 0 208 air", "fill 207 -46 208 209 -45 208 air")
        staff.verify("if block 208 -46 208 air")
        for player, name, x in ((staff, staff_name, 207), (miner, miner_name, 209)):
            staff.cmd(f"attribute {name} minecraft:block_break_speed base set 1024",
                      f"attribute {name} minecraft:block_interaction_range base set 20",
                      f"item replace entity {name} weapon.mainhand with minecraft:diamond_pickaxe",
                      f"tp {name} {x}.5 -46 208.5")
            player.wait(4, lambda: player.loc == (x + .5, -46, 208.5), "at mine")
            player.blocks, player.view = {}, (208, -46, 208)
        staff.wait(.5)
        miner.wait(.5)

        def stats():
            staff.messages.clear()
            staff.cmd("mspt xray")
            staff.wait(4, lambda: any("tick_10s_p95_ms" in t for t in staff.chat), "mspt xray")
            return json.loads(next(t for t in staff.chat if "tick_10s_p95_ms" in t))

        pid = server_pid(host)
        before = stats()
        cpu, _ = process_sample(pid)
        start = time.monotonic()
        # Start in visible rock, then follow adjacent cuts. Dense concealment
        # correctly refuses a first dig into distant, still-disguised ore.
        routes = [[(208 + x, -46, 208 + d * z) for z in range(2, 8)
                   for x in (range(10) if z % 2 == 0 else range(9, -1, -1))] for d in (-1, 1)]
        for i in range(60):
            staff.dig(routes[0][i])
            miner.dig(routes[1][i])
            staff.wait(.09)
            miner.wait(max(.001, start + .18 * (i + 1) - time.monotonic()))
        staff.wait(.3)
        miner.wait(.1)
        elapsed = time.monotonic() - start
        cpu_end, rss = process_sample(pid)
        assert cpu_end > cpu and rss > 16 * 1024 * 1024
        alerts = sum("Review: " in line for line in staff.chat)
        after = stats()
        for player, route in zip((staff, miner), routes):
            missing = [(pos, player.blocks.get(pos)) for pos in route if player.blocks.get(pos) != 0]
            assert not missing, ("unconfirmed cuts", len(missing), missing[:6])
        assert not alerts, "unexpected alert on straight rows"
        result = {k: after[k] for k in ("tick_10s_p50_ms", "tick_10s_p95_ms", "tick_10s_p99_ms")}
        for k in ("ticks", "bytes_sent_total", "xray_bytes_sent_total", "xray_tick_ns_total"):
            result[k] = after[k] - before[k]
        if mode == "review":
            for name in (staff_name, miner_name):
                staff.messages.clear()
                staff.cmd("lux inspect " + name)
                staff.wait(4, lambda: any("Turn-Away Patterns" in s for s in staff.chat), "review")
                line = next(s for s in staff.chat if "Review Priority" in s)
                assert re.match(r"Review Priority: [0-9]+/100", line) and "Observations: 0 " not in line, line
                result[name] = line
        print("TRAFFIC", json.dumps(dict(result, mode=mode, alerts=alerts, cuts=120, seconds=elapsed,
                                         cpu_seconds=cpu_end-cpu, working_set=rss)), flush=True)
