"""Minimal Java 26.4.1 client for Lux's offline loopback fixture."""
from collections import deque
import hashlib
import re
import select
import socket
import struct
import time
import uuid
import zlib


def offline_id(name):
    return uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + name).encode()).digest(), version=3)


# Default Java 26.4.1 font advances. Include spaces, bullets and bold weight.
ADVANCES = {ch: pixels for pixels, chars in (
    (2, "!',.:;i|"), (3, "•`l"), (4, ' "()*I[]t{}'), (5, "<>fk"), (7, "@~")
) for ch in chars}
TITLE, VALUE, PROSE, HINT = "#64E3DE", "#FFCF72", "#C5CFD7", "#8CDBBD"
LORE_ROLES = {TITLE: "H", VALUE: "V", PROSE: "D", HINT: "A", "#FF8078": "A"}


def check_tooltip(slot, title, lore):
    """Validate the raw styled lines before returning plain strings to the fixture."""
    def check(node, bold=False):
        text = node["text"]
        assert node.get("italic") == 0 and node.get("bold", 0) == bold, (slot, node)
        assert not node.get("extra"), (slot, node)
        assert text == text.rstrip() and "\n" not in text and "\r" not in text, (slot, node)
        width = sum(ADVANCES.get(c, 9 if ord(c) >= 0x2E80 else 6) + bold
                    for c in text if not 0x300 <= ord(c) <= 0x36F)
        assert width <= 280, (slot, width, text)

    check(title, True)
    assert title["text"] and title["color"].upper() == (VALUE if slot == 4 else TITLE), (slot, title)
    roles = []
    for node in lore:
        text = node["text"]
        color = node["color"].upper()
        role = LORE_ROLES.get(color)
        if color == "#FF8078":
            assert text in ("Click to Stop", "Click to Clear", "Clic para detener", "Clic para borrar"), text
        check(node, role == "H")
        if not text:
            assert color == "GRAY", (slot, node)
            roles.append(" ")
            continue
        assert role, (slot, node)
        if text.startswith("- ") or (roles and roles[-1] == "H"):
            assert role == "V" and re.fullmatch(r"- [0-9].*\.", text), (slot, node)
        roles.append(role)
    # Optional subtitle/value, consecutive heading-value pairs, then a
    # blank before each description and action group. No trailing blanks.
    assert re.fullmatch(r"(?:V(?:HV)*)?(?: D+)?(?: A+)?", "".join(roles)), (slot, title, lore)
    if "H" in roles:
        assert re.fullmatch(r"- [0-9].*\.", lore[0]["text"]), (slot, lore)


class Reader:
    """Read literal chat text and colors from network NBT."""
    def __init__(self, body):
        self.body = body
        self.offset = 0

    def take(self, n):
        start = self.offset
        self.offset += n
        if n < 0 or self.offset > len(self.body):
            raise ValueError("truncated chat packet")
        return self.body[start:self.offset]

    def var(self):
        value, self.offset = read_vint(self.body, self.offset)
        return value

    def slot(self, index=None):
        count = self.var()
        if not count:
            return None
        item, added, removed = self.var(), self.var(), self.var()
        assert count == 1 and item > 0 and not removed and added <= 2
        title, lore = None, []
        for _ in range(added):
            kind = self.var()
            if kind == 18:
                assert added == 1 and self.take(3) == b"\1\1\0"
                return "", []
            elif kind == 6:
                assert title is None
                title = self.tag()
            elif kind == 11:
                size = self.var()
                assert 0 < size <= 20
                lore = [self.tag() for _ in range(size)]
            else:
                raise AssertionError(kind)
        assert title is not None, index
        check_tooltip(index, title, lore)
        return title["text"], [line["text"] for line in lore]

    def string(self):
        return self.take(int.from_bytes(self.take(2), "big")).decode()

    def tag(self, kind=None, depth=0):
        if depth > 12:
            raise ValueError("nested chat text")
        if kind is None:
            kind = self.take(1)[0]
        if kind == 10:
            fields = {}
            while child := self.take(1)[0]:
                key = self.string()
                fields[key] = self.tag(child, depth+1)
            return fields
        if kind == 8:
            return self.string()
        if kind in (1, 2, 3, 4):
            return int.from_bytes(self.take(1 << (kind-1)), "big", signed=True)
        if kind == 9:
            node, count = struct.unpack(">Bi", self.take(5))
            if not 0 <= count <= 256:
                raise ValueError("oversized chat text list")
            return [self.tag(node, depth+1) for _ in range(count)]
        raise ValueError(f"unexpected chat NBT {kind} at {self.offset}")


def chat_runs(packet):
    """Read Calcite literal chat components without losing colors at field boundaries."""
    # Vanilla command translations can include hover data for entities and items.
    if b"\x08\x00\x09translate" in packet:
        return []
    def runs(node, color=None):
        if isinstance(node, str):
            yield node, color
            return
        color = node.get("color", color)
        if node.get("text"):
            yield node["text"], color
        for child in node.get("extra", []):
            yield from runs(child, color)

    return list(runs(Reader(packet).tag()))


def vint(value):
    data = bytearray()
    while value >= 128:
        data.append(value & 127 | 128)
        value >>= 7
    data.append(value)
    return bytes(data)


def read_vint(buf, offset=0):
    n = 0
    for shift in range(0, 35, 7):
        if offset >= len(buf):
            return None
        b = buf[offset]
        offset += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, offset
    raise ValueError("invalid packet length")


def string(s):
    b = s.encode()
    return vint(len(b)) + b


def chunk_blocks(body, cx, cy, cz, radius=14, min_y=-64):
    """Decode the presented block states within a box, as the client received them."""
    x0, z0 = struct.unpack_from(">ii", body)
    if any(c + radius < base * 16 or c - radius > base * 16 + 15 for c, base in ((cx, x0), (cz, z0))):
        return {}
    reader = Reader(body)
    reader.take(8)
    for _ in range(reader.var()):
        reader.var()
        reader.take(reader.var() * 8)
    end = reader.var() + reader.offset
    found, base = {}, min_y
    while reader.offset < end:
        reader.take(4)
        for size, direct in ((4096, 8), (64, 3)):
            bits = reader.take(1)[0]
            palette = [reader.var()] if not bits else None
            if 0 < bits <= direct:
                palette = [reader.var() for _ in range(reader.var())]
            per = 64 // bits if bits else 0
            words = struct.unpack(">%dQ" % -(-size // per), reader.take(-(-size // per) * 8)) if bits else ()
            if size != 4096 or base > cy + radius or base + 15 < cy - radius:
                continue
            for i in range(4096):
                x, y, z = x0 * 16 + (i & 15), base + (i >> 8), z0 * 16 + (i >> 4 & 15)
                if max(abs(x - cx), abs(y - cy), abs(z - cz)) <= radius:
                    value = words[i // per] >> (i % per * bits) & (1 << bits) - 1 if bits else 0
                    found[(x, y, z)] = palette[value] if palette else value
        base += 16
    return found


class Client:
    # IDs and field order from Calcite src/protocol/{ids,login,play}.calx.
    def __init__(self, port, name, locale="en_us"):
        self.locale = locale
        self.name = name
        self.port = port
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buf = bytearray()
        self.compression = -1
        self.pending = -1
        self.state = "login"
        self.seq = 0
        self.received_chunks = False
        self.loc = None
        self.messages = deque(maxlen=40)
        self.marker = 0
        self.window = None
        self.menu_state = 0
        self.open_count = 0
        self.slots = []
        self.markers = []
        self.blocks = None  # Set a dict to record presented terrain.

    def close(self):
        self.sock.close()

    @property
    def chat(self):
        return ["".join(text for text, _ in chat_runs(packet)) for packet in self.messages]

    def send(self, packet, body=b""):
        data = vint(packet) + body
        if self.compression >= 0:
            if len(data) >= self.compression:
                data = vint(len(data)) + zlib.compress(data)
            else:
                data = b"\0" + data
        self.sock.sendall(vint(len(data)) + data)

    def join(self):
        self.send(0, vint(779) + string("localhost") + struct.pack(">HB", self.port, 2))
        player = offline_id(self.name)
        self.send(0, string(self.name) + player.bytes)
        self.wait(30, lambda: self.loc is not None and self.received_chunks, "spawn and chunk batch")
        self.send(44)  # player_loaded
        self.wait(.35)

    def receive(self):
        data = self.sock.recv(65536)
        if not data:
            raise ConnectionError(f"server closed in {self.state}")
        self.buf.extend(data)
        while True:
            header = read_vint(self.buf)
            if header is None:
                return
            size, i = header
            if not 0 < size <= 2**21:
                raise ValueError(f"invalid frame size {size}")
            if len(self.buf) < i + size:
                return
            payload = bytes(self.buf[i:i+size])
            del self.buf[:i+size]
            if self.compression >= 0:
                n, i = read_vint(payload)
                payload = payload[i:]
                if n:
                    if n > 8 << 20:
                        raise ValueError(f"invalid inflated size {n}")
                    stream = zlib.decompressobj()
                    payload = stream.decompress(payload, n+1)
                    if len(payload) != n or not stream.eof:
                        raise ValueError("truncated packet")
            packet, i = read_vint(payload)
            self.handle(packet, payload[i:])

    def handle(self, packet, body):
        if packet == {"login": 0, "config": 2, "play": 33}[self.state]:
            raise ConnectionError(f"disconnected during {self.state}: {body[:240]!r}")
        if self.state == "login":
            if packet == 1:
                raise RuntimeError("Use an isolated offline loopback test server")
            if packet == 3:
                self.pending = read_vint(body)[0]
            if packet == 2:
                self.send(3)
                if body[-1] & 2:
                    self.compression = self.pending
                self.state = "config"
                self.send(0, string(self.locale) + bytes([3, 0, 1, 127, 1, 0, 0, 0]))
            return
        if self.state == "config":
            if packet == 15:
                self.send(7, vint(1) + string("minecraft") + string("core") + string("26.4.1"))
            elif packet == 3:
                self.send(3)
                self.state = "play"
            elif packet in (4, 5):
                self.send(packet, body)
            return
        if packet == 49:
            _, start = read_vint(body)
            if len(body) == start + 52 and body[-2:] == b"\x02\x00":
                self.markers.append(struct.unpack_from(">ddd", body, start + 2))
        elif packet == 61:
            reader = Reader(body)
            self.window = reader.var()
            assert reader.var() == 4
            title = reader.tag()
            self.menu_title = title if isinstance(title, str) else title["text"]
            assert self.menu_title in ("Anti-X-Ray", "Ore Watch")
            self.open_count += 1
            self.slots = []
        elif packet in (18,19,21) and self.window is not None:
            reader = Reader(body)
            if reader.var() != self.window:
                return
            if packet == 18:
                self.window = None
                return
            self.menu_state = reader.var()
            if packet == 19:
                assert reader.var() == 81
                self.slots = [reader.slot(i) for i in range(45)]
            else:
                index, = struct.unpack(">h", reader.take(2))
                if self.slots and 0 <= index < 45:
                    self.slots[index] = reader.slot(index)
        elif packet == 74:
            tid, i = read_vint(body)
            self.loc = struct.unpack_from(">ddd", body, i)
            self.send(0, vint(tid) + body[i:i+24] + body[i+48:i+56])
        elif packet == 12:
            self.received_chunks = True
            self.send(11, struct.pack(">f", 10.0))
        elif packet in (46, 63):
            self.send(28 if packet == 46 else 45, body)
        elif packet == 47 and self.blocks is not None:
            self.blocks.update(chunk_blocks(body, *self.view))
        elif packet == 9 and self.blocks is not None:
            at, = struct.unpack_from(">Q", body)
            x, y, z = at >> 38, at & 4095, (at >> 12) & 0x3ffffff
            pos = (x - (x >> 25 << 26), y - (y >> 11 << 12), z - (z >> 25 << 26))
            self.blocks[pos] = read_vint(body, 8)[0]
        elif packet == 87 and self.blocks is not None:
            at, = struct.unpack_from(">Q", body)
            sx, sz, sy = at >> 42, (at >> 20) & 0x3fffff, at & 0xfffff
            sx, sz, sy = sx - (sx >> 21 << 22), sz - (sz >> 21 << 22), sy - (sy >> 19 << 20)
            count, i = read_vint(body, 8)
            for _ in range(count):
                entry, i = read_vint(body, i)
                self.blocks[(sx * 16 + (entry >> 8 & 15), sy * 16 + (entry & 15),
                             sz * 16 + (entry >> 4 & 15))] = entry >> 12
        elif packet in (90, 125):
            self.messages.append(body)

    def wait(self, seconds, check=None, description=""):
        end = time.monotonic() + seconds
        while (remaining := end-time.monotonic()) > 0:
            if check and check():
                return
            if select.select([self.sock], [], [], remaining)[0]:
                self.receive()
        if check and not check():
            tail = [re.sub(rb"[\x00-\x1f]", b" ", p[:300]) for p in list(self.messages)[-8:]]
            raise AssertionError(f"{description} at {self.loc}, recent messages {tail!r}")

    def click(self, slot, button=0):
        self.send(18, vint(self.window) + vint(self.menu_state) + struct.pack(">hbBBB", slot, button, 0, 0, 0))

    def cmd(self, *commands):
        for c in commands:
            self.send(7, string(c))

    def verify(self, *conditions):
        # Unique success markers make failed conditions distinct from any
        # earlier message. Check only server-sent system text, no log scraping.
        for condition in conditions:
            self.marker += 1
            expected = f"LUX_OK_{self.marker}_END"
            prefix = "execute " + condition + " run " if condition else ""
            self.cmd(prefix + f'tellraw @s "{expected}"')
            marker = b"\x08" + struct.pack(">H", len(expected)) + expected.encode() + b"\x00"
            self.wait(3, lambda: marker in self.messages, condition or "fixture op")

    def dig(self, pos, finish=False, abort=False):
        x, y, z = pos
        self.seq += 1
        packed = ((x & 0x3ffffff) << 38) | ((z & 0x3ffffff) << 12) | (y & 4095)
        self.send(41, vint(2 if abort else 3 if finish else 0) + struct.pack(">QB", packed, 2) + vint(self.seq))
        self.send(13)
