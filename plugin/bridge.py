"""Clawd 64 • one private, transient snapshot per OpenCode process, one USB writer."""
import contextlib
import json
import os
from pathlib import Path
import sys
import threading
import time

APP = Path(__file__).resolve().parent
RUN = APP / "run"
DEFAULTS = dict(brightness=15, rotation=0, motion=True, idle_minutes=10, linger_seconds=3600, port="auto")
ACTIVE = "BTWR"
TTL = 6


def settings(folder=APP):
    path = folder / "settings.json"
    values = DEFAULTS.copy()
    if path.exists():
        values.update(json.loads(path.read_text(encoding="utf-8-sig")))
    if not (type(values["brightness"]) is int and 1 <= values["brightness"] <= 15
            and values["rotation"] in [0, 90, 180, 270] and type(values["rotation"]) is int
            and type(values["motion"]) is bool and type(values["port"]) is str
            and type(values["idle_minutes"]) in [int, float] and 0 < values["idle_minutes"] <= 1440
            and type(values["linger_seconds"]) in [int, float] and 5 <= values["linger_seconds"] <= 3600):
        raise ValueError("Check brightness (1-15), rotation (0/90/180/270), motion, idle_minutes and linger_seconds (5-3600).")
    return values


def fresh(rows, linger, now_ms=None):
    # Finished (green) and failed (red) sessions go dark linger seconds after their last change.
    cutoff = (time.time() * 1000 if now_ms is None else now_ms) - linger * 1000
    return {k: v for k, v in rows.items() if v[0] not in "DE" or v[1] >= cutoff}


def packet(cfg, grid, mode="N"):
    assert len(grid) == 64 and mode in "NZCFGHp"
    header = "C1%02d%d%d%s" % (cfg["brightness"], cfg["rotation"] // 90, cfg["motion"], mode)
    return (header + grid + "\n").encode("ascii")


class Dashboard:
    """Preserve positions, debounce final idle/error, distinguish cancellation from success."""
    def __init__(self, now, idle=600):
        self.slots = {}
        self.prev = {}
        self.quiet = now
        self.idle = idle
        self.batch = False
        self.cancelled = False
        self.due = None
        self.fire_level = 0

    def update(self, records, now):
        # records: hashed ID -> (status, last transition time in ms)
        live = {k: v for k, v in records.items() if v[0] in ACTIVE + "DE"}
        working = any(v[0] in ACTIVE for v in live.values())
        waiting = any(v[0] == "W" for v in live.values())
        failures = sum(v[0] == "E" for v in live.values())
        changes = [v[0] for k, v in records.items() if self.prev.get(k) != v]
        lost = any(v[0] in ACTIVE and (k not in records or records[k][0] == ".")
                   for k, v in self.prev.items())
        # A very short task can finish between two USB updates. A recent terminal
        # event is valid, but don't replay an old success after a leadership change.
        quick = any(v[0] == "D" and self.prev.get(k) != v and
                    abs(time.time() * 1000 - v[1]) < 500 for k, v in live.items())
        if working or failures or changes or lost:
            self.quiet = now
        if working or quick:
            if not self.batch:
                self.cancelled = False
            self.batch = True
            self.due = None
        if lost or "X" in changes:
            self.cancelled = True
        if failures:
            self.due = None
            if not working:
                self.batch = False
        elif not working and self.batch and self.due is None:
            self.due = now + .45 if "D" in changes and not self.cancelled else None
            if self.due is None:
                self.batch = False
        mode = "N"
        if self.due is not None and now >= self.due:
            if not self.cancelled and live and all(v[0] == "D" for v in live.values()):
                mode = "C"
            self.batch = False
            self.due = None
        level = 3 if failures >= 8 else 2 if failures >= 5 else 1 if failures >= 3 else 0
        if not level:
            self.fire_level = 0
        if level > self.fire_level and not waiting:
            mode = " FGH"[level]
            self.fire_level = level
        if not working and not failures and now - self.quiet >= self.idle:
            mode = "Z"

        # Keep visible slots stable; if full prefer prompts, failures and live work over old greens.
        priority = {"W": 0, "E": 1, "T": 2, "B": 2, "R": 2, "D": 3}
        chosen = sorted(live, key=lambda k: (priority[live[k][0]], -live[k][1]))[:64]
        self.slots = {k: i for k, i in self.slots.items() if k in chosen}
        free = iter(sorted(set(range(64)) - set(self.slots.values())))
        grid = ["."] * 64
        for k in sorted(chosen, key=lambda k: live[k][1]):
            if k not in self.slots:
                self.slots[k] = next(free)
            grid[self.slots[k]] = live[k][0]
        self.prev = dict(records)
        return "".join(grid), mode


def ports(name="auto"):
    from serial.tools import list_ports
    if name and name != "auto":
        return [name]
    found = {}
    for p in list_ports.comports():
        if (p.vid, p.pid) != (0x303A, 0x1001):
            continue
        dev = p.device
        if sys.platform == "darwin" and dev.startswith("/dev/tty."):
            cu = dev.replace("/dev/tty.", "/dev/cu.", 1)
            if os.path.exists(cu):
                dev = cu
        found[dev] = True
    return sorted(found)


def connect(name="auto", stop=None):
    """Passively identify firmware before sending even one byte."""
    import serial
    for port in ports(name):
        handle = serial.Serial(port=None, baudrate=115200, timeout=.10, write_timeout=.35)
        ok = False
        try:
            handle.port = port
            handle.dtr = False
            handle.rts = False
            handle.open()
            end = time.monotonic() + 2.3
            while time.monotonic() < end and not (stop and stop.is_set()):
                msg = handle.read_until(b"\n", 96).strip()
                if msg in (b"CLAWD64/1 IMU=1", b"CLAWD64/1 IMU=0"):
                    ok = True
                    return handle, msg.endswith(b"1")
        except (OSError, ValueError):
            pass
        finally:
            if not ok:
                handle.close()
    return None, False


def write(handle, data):
    if handle.write(data) != len(data):
        raise OSError("Incomplete serial write")
    end = time.monotonic() + .6
    while time.monotonic() < end:
        if handle.read_until(b"\n", 96).strip() == b"C1 OK":
            return
    raise OSError("No acknowledgement from Clawd")


def atomic(path, content):
    temp = path.with_suffix(".tmp")
    temp.write_text(content, encoding="utf-8")
    os.replace(temp, path)


def records(folder=RUN):
    merged = {}
    for path in folder.glob("oc-*.json"):
        try:
            if time.time() - path.stat().st_mtime > TTL:
                # A process killed mid-write must not leave a phantom agent.
                if time.time() - path.stat().st_mtime > 86400:
                    path.unlink()
                continue
            for key, status, stamp in json.loads(path.read_text(encoding="utf-8")):
                if len(key) == 20 and isinstance(status, str) and len(status) == 1 and status in "BTWRDEX." and isinstance(stamp, int):
                    if key not in merged or stamp > merged[key][1]:
                        merged[key] = (status, stamp)
        except (OSError, TypeError, ValueError, KeyError):
            continue
    return merged


@contextlib.contextmanager
def ownership(folder=RUN):
    # First byte range lock on Windows, advisory flock on macOS. Released even on a crash.
    with (folder / "usb.lock").open("a+b") as lock:
        try:
            lock.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
        else:
            yield True


def lead(stop):
    cfg = settings()
    engine = Dashboard(time.monotonic(), cfg["idle_minutes"] * 60)
    device, last, retry, sent = None, None, 0, 0
    try:
        while not stop.is_set():
            now = time.monotonic()
            grid, mode = engine.update(fresh(records(), cfg["linger_seconds"]), now)
            if device is None and now >= retry:
                try:
                    device, _ = connect(cfg["port"], stop)
                except (OSError, ValueError):
                    pass
                retry = time.monotonic() + 2
                last = None
                if device:
                    continue
            if device:
                data = packet(cfg, grid, mode)
                if data != last or now - sent >= 1:
                    try:
                        write(device, data)
                        last, sent = data, now
                    except (OSError, ValueError):
                        device.close()
                        device = None
                        retry = now + 1
            stop.wait(.09 if device else .6)
    finally:
        if device:
            device.close()


def run():
    RUN.mkdir(mode=0o700, parents=True, exist_ok=True)
    mine = RUN / ("oc-%s.json" % os.getpid())
    stop = threading.Event()

    def listen():
        prev = None
        try:
            for line in sys.stdin.buffer:
                try:
                    text = line.decode("ascii")
                    if text != prev or not mine.exists():
                        atomic(mine, text)
                        prev = text
                    else:
                        mine.touch()
                except (ValueError, OSError):
                    continue
        finally:
            stop.set()

    threading.Thread(target=listen, daemon=True).start()
    try:
        while not stop.is_set():
            with ownership() as leader:
                if leader:
                    lead(stop)
            stop.wait(.45)
    finally:
        with contextlib.suppress(OSError):
            mine.unlink()


if __name__ == "__main__":
    run()
