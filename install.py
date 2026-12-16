#!/usr/bin/env python3
"""Clawd 64 installer. Run with python3 on macOS, or py on Windows."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
APP = Path.home() / ".clawd64"
VENV = APP / "runtime"
EXE = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
BASE = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode"
CONFIG = Path(os.environ.get("OPENCODE_CONFIG_DIR") or BASE).expanduser().resolve()
PLUGIN = CONFIG / "plugins" / "clawd64.js"
BINARY = ROOT / "bin" / "Clawd64-S3.bin"
DIGEST = "f0b1e85ae81acd30ed9db0d09df3dd7c851228f38f7c688eb3b246d076d29ddf"
MARKER = "// Clawd 64 "
sys.path.insert(0, str(ROOT / "plugin"))
import bridge


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--plugin-only", action="store_true", help="install the local plugin, no device required")
    modes.add_argument("--demo", action="store_true", help="show the four effects without OpenCode")
    modes.add_argument("--doctor", action="store_true", help="check the plugin path, serial link and IMU")
    modes.add_argument("--uninstall", action="store_true", help="remove the plugin; keep settings and firmware")
    p.add_argument("--port", help="specific USB serial device, for example COM5 or /dev/cu.usbmodem1101")
    p.add_argument("--legacy", action="store_true", help="use function export for OpenCode before 1.18.29")
    return p.parse_args()


def run(*cmd):
    subprocess.run([str(x) for x in cmd], check=True)


def runtime():
    if sys.version_info < (3, 9):
        raise SystemExit("Install Python 3.9 or newer (3.12 recommended) from python.org first.")
    APP.mkdir(mode=0o700, exist_ok=True)
    if not EXE.exists():
        print("Creating a private Python runtime in", VENV, flush=True)
        run(sys.executable, "-I", "-m", "venv", VENV)
    check = subprocess.run([str(EXE), "-I", "-c", "import serial;assert serial.VERSION=='3.5'"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if check.returncode:
        run(EXE, "-I", "-m", "pip", "--disable-pip-version-check", "install", "-q", "pyserial==3.5")
    if os.path.normcase(os.path.abspath(sys.prefix)) != os.path.normcase(str(VENV)):
        raise SystemExit(subprocess.call([str(EXE), "-I", str(ROOT / "install.py"), *sys.argv[1:]]))


def plugin_text(legacy):
    text = (ROOT / "plugin" / "clawd64.mjs").read_text(encoding="utf-8")
    text = text.replace("__CLAWD_PYTHON__", json.dumps(str(EXE)))
    text = text.replace("__CLAWD_BRIDGE__", json.dumps(str(APP / "bridge.py")))
    if legacy:
        text = text.replace('export default { id: "clawd64", server, setup }', 'export const Clawd64 = server')
    return text


def old_version():
    try:
        version = subprocess.check_output(["opencode", "--version"], timeout=4, stderr=subprocess.STDOUT)
        match = re.search(rb"(\d+)\.(\d+)\.(\d+)", version)
        if match:
            print("OpenCode", match[0].decode())
            return tuple(map(int, match.groups())) < (1, 18, 29)
    except (OSError, subprocess.SubprocessError):
        print("OpenCode not found on PATH. Using the current plugin format.")
    return False


def check_path():
    if PLUGIN.exists() and not PLUGIN.read_text(encoding="utf-8").startswith(MARKER):
        raise SystemExit("Refusing to overwrite an unrelated file: " + str(PLUGIN))


def install(args, cfg):
    check_path()
    PLUGIN.parent.mkdir(parents=True, exist_ok=True)
    bridge.atomic(APP / "bridge.py", (ROOT / "plugin" / "bridge.py").read_text(encoding="utf-8"))
    settings_path = APP / "settings.json"
    if not settings_path.exists() or args.port:
        bridge.atomic(settings_path, json.dumps(cfg, indent=2) + "\n")
    bridge.atomic(PLUGIN, plugin_text(args.legacy or old_version()))
    print("Installed:", PLUGIN)
    print("Settings: ", settings_path)


def flash(cfg):
    if hashlib.sha256(BINARY.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("Firmware checksum mismatch. Do not flash this copy.")
    candidates = bridge.ports(cfg["port"])
    if not candidates:
        raise SystemExit("No Espressif USB device. Use a data cable. Hold BOOT, tap RESET, release BOOT, then run setup again.")
    if len(candidates) != 1:
        raise SystemExit("Several Espressif devices: " + ", ".join(candidates) + ". Unplug the others or use --port.")
    dev = candidates[0]
    print("\nTarget:", dev)
    print("Confirm this is your Waveshare ESP32-S3-Matrix, not another ESP board.")
    print("Flashing replaces the firmware and partition table and can erase settings/data. Back up first.")
    if input("Type FLASH to proceed, or press Return to cancel: ").strip() != "FLASH":
        raise SystemExit("Cancelled. Nothing was written to the board.")
    run(EXE, "-I", "-m", "pip", "--disable-pip-version-check", "install", "-q", "esptool==4.9.0")
    run(EXE, "-I", "-m", "esptool", "--chip", "esp32s3", "--port", dev, "--baud", "460800",
        "--before", "default_reset", "--after", "hard_reset", "write_flash", "0x0", BINARY)
    print("Firmware written. If the board stays in boot mode, tap RESET now.", flush=True)
    time.sleep(1.7)


def demo(handle, cfg):
    def scene(seconds, label, pattern, mode="N"):
        print("  " + label, flush=True)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            bridge.write(handle, bridge.packet(cfg, pattern.ljust(64, "."), mode))
            if mode != "Z":
                mode = "N"
            time.sleep(.65)

    scene(3, "Busy, tool, waiting, retry, completed, failed (first row)", "BTWRDE")
    scene(4, "Idle", "", "Z")
    scene(5.2, "All done", "DDDDD", "C")
    scene(5.2, "This is fine", "EEE", "F")
    scene(1, "Back to work", "B.T...R")
    scene(5.2, "Performance review (forced preview)", "B.T...R", "p")
    scene(1, "Done", "DDDDD")


def inspect(cfg, preview=False, attempts=1):
    for _ in range(attempts):
        handle, imu = bridge.connect(cfg["port"])
        if handle:
            break
        time.sleep(.5)
    else:
        return False
    with handle:
        bridge.write(handle, bridge.packet(cfg, "B" + "." * 63))
        print("USB verified:", handle.port, "| Motion sensor:", "detected" if imu else "not detected")
        if preview:
            demo(handle, cfg)
        else:
            time.sleep(.45)
            bridge.write(handle, bridge.packet(cfg, "D" + "." * 63))
    return True


def main():
    args = cli()
    if args.uninstall:
        check_path()
        PLUGIN.unlink(missing_ok=True)
        print("Plugin removed. Restart OpenCode. Firmware and", APP, "were left intact.")
        return
    runtime()
    cfg = bridge.settings(APP)
    if args.port:
        cfg["port"] = args.port
    if args.plugin_only:
        install(args, cfg)
        print("Restart OpenCode. No USB device was opened.")
        return
    folder = APP / "run"
    folder.mkdir(exist_ok=True, mode=0o700)
    print("Clawd 64  |  Waveshare ESP32-S3-Matrix")
    print("Close OpenCode and other serial monitors before continuing.")
    with bridge.ownership(folder) as leader:
        if not leader:
            raise SystemExit("USB already in use by Clawd. Quit the OpenCode app and any open servers first.")
        if args.doctor or args.demo:
            print("Plugin:", PLUGIN, "(installed)" if PLUGIN.exists() else "(missing)")
            print("USB candidates:", ", ".join(bridge.ports(cfg["port"])) or "none")
            if not inspect(cfg, args.demo):
                raise SystemExit("No Clawd handshake. Check the cable, close serial monitors, then tap RESET.")
            return
        check_path()
        if not inspect(cfg):
            flash(cfg)
            if not inspect(cfg, attempts=6):
                raise SystemExit("No response after flashing. Tap RESET, then rerun setup. Already-running firmware is detected automatically.")
        install(args, cfg)
        print("Ready! Restart OpenCode and start a task. A red dash means the plugin is offline.")
        if sys.stdin.isatty() and input("Run a 25-second preview now? [Y/n] ").strip().lower() not in ("n", "no"):
            if not inspect(cfg, True):
                print("Reconnect the board and use --demo.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Setup failed: %s\nSee README.md for troubleshooting." % exc)
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Stopped.")
