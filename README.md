# Agent Mood Ring · Clawd 64 for OpenCode

A tiny 8 × 8 light board on your desk that shows what your [OpenCode](https://opencode.ai) AI agents are doing. Every session gets its own light: blue while it works, yellow when it needs you, green when it's done, red when something broke. Glance over instead of switching windows.

![Preview of the animations](Preview.gif)

## Quick start (about 10 minutes)

### What you need

- A **Waveshare ESP32-S3-Matrix** board ([product page](https://www.waveshare.com/wiki/ESP32-S3-Matrix)). It has to be this exact board. Other ESP32 boards won't work.
- A USB-C cable that can carry **data**. Some cheap cables only charge. If the board isn't found, try another cable.
- A Mac or Windows PC with [OpenCode](https://opencode.ai) and [Python 3](https://www.python.org/downloads/) installed.
- An internet connection during setup.

### Set it up

1. **Download this project.** Click the green **Code** button at the top of this page, then **Download ZIP**, and unzip it. (Or run `git clone https://github.com/sickinga/agent-mood-ring.git`.)
2. **Quit OpenCode completely.** Setup needs the USB port to itself.
3. **Plug in the board.** Unplug any other ESP32 boards first.
4. **Run the setup.**
   - **Mac:** double-click **Setup-Mac.command**. If macOS blocks it, open **Terminal**, type `cd ` (with a space), drag the project folder into the window, press Return, then run `python3 install.py`.
   - **Windows:** double-click **Setup-Windows.cmd**. If Windows warns you, click **More info**, then **Run anyway**, or run `py -3 install.py` in PowerShell inside the folder.
5. **Type `FLASH` when asked.** This puts the light software on the board. It wipes whatever was on the board before. You only need to do this once.
6. **Watch the preview.** Press Return and the board plays all of its animations.
7. **Start OpenCode again.** That's it. Give it a task and watch the board light up.

### What the lights mean

| Light | Meaning |
| --- | --- |
| 🔵 Blue, breathing | The agent is thinking |
| 🟣 Purple, pulsing | The agent is using a tool (reading files, running commands) |
| 🟡 Yellow, blinking | **The agent needs you**: it's asking a question or waiting for approval |
| 🟠 Orange, pulsing | Something hiccuped and it's retrying |
| 🟢 Green | Done |
| 🔴 Red, pulsing | Failed |
| ⚫ Off | Nothing running in that slot |

Green and red lights turn off by themselves after an hour. To make them go away sooner, see `linger_seconds` under [Settings](#optional-controls).

### Fun extras

- 💤 **Sleeping:** nothing has happened for 10 minutes, so two little Zs float around.
- 🎆 **All done:** when your last running session finishes, you get a check mark and fireworks.
- 🔥 **This is fine:** three failed sessions start a dumpster fire. Eight fill the whole board.
- 👀 **Performance review:** pick up the board with a small tilt and it panics, looks around and starts typing frantically.

### Something wrong?

- **"USB already in use":** OpenCode is still running somewhere. Quit every OpenCode window and terminal, then try again.
- **Board not found:** try another USB cable and plug it directly into the computer (not into a hub). Still nothing? Hold the **BOOT** button, tap **RESET**, release **BOOT**, and run setup again.
- **A dim red dash on the board:** the board is fine, but OpenCode isn't talking to it yet. Restart OpenCode.
- **Worked yesterday, not today (after plugging it in somewhere else):** your computer gives the board a new name for each USB socket, monitor or hub. Open the settings file (Mac: `~/.clawd64/settings.json`, Windows: `%USERPROFILE%\.clawd64\settings.json`), make sure it says `"port": "auto"`, save it and restart OpenCode.
- **Plugged into a monitor or hub and gone after sleep:** some monitors and hubs need a few seconds to wake their USB ports. Wait a moment, or unplug the board and plug it back in. It reconnects by itself.
- **Want to remove it?** Run `python3 install.py --uninstall` (Windows: `py -3 install.py --uninstall`).

The detailed reference follows below.

---

## Detailed reference

One RGB LED per observed OpenCode session, including subagents that have their own sessions. Works over USB-C on the same computer that runs the OpenCode server. No board Wi-Fi, API keys, Arduino IDE or separate service to start.

**For the Waveshare ESP32-S3-Matrix, 8 × 8 RGB with QMI8658, only.** Check the board name, not just the ESP32 chip. The one-time flash replaces the firmware and partition table and can erase settings and data. Back up anything you want to keep. This is an independent project.

## Mac first

1. Download or clone this repository. Quit OpenCode (including any running server). Attach only your Matrix using a USB **data** cable.
2. Open **Setup-Mac.command**, or open Terminal in this folder and run **python3 install.py**.
3. Check that the selected port belongs to the Matrix. Type **FLASH** to replace the board firmware. Once setup verifies USB, press Return to preview the four effects.
4. Restart OpenCode normally and start a task. No terminal helper needs to stay open.

## Windows

1. Download the ZIP and use **Extract All**, or clone the repository. Quit OpenCode and connect the Matrix with a data cable. Unplug other ESP boards.
2. Open **Setup-Windows.cmd**, or open PowerShell in the extracted folder and run **py -3 install.py**.
3. Check the target, type **FLASH** if prompted and press Enter for the preview. Restart OpenCode.

The launchers are unsigned scripts; if the desktop won't open one, inspect the source and use the Python command above. You'll need OpenCode, [Python 3](https://www.python.org/downloads/) with pip and venv (3.9+, 3.12 recommended) and internet during installation. Installer dependencies go in a private environment, not the global Python installation. If the board already responds as Clawd 64, setup skips flashing. If the printed case covers the buttons, take the back off for initial setup.

## What to look for

A blue dot turns green during the USB check. A dim red dash means the board is powered but the plugin is offline. It should disappear when OpenCode loads the plugin. The grid can be blank before your first task. Keep the USB cable attached.

| LED | Status |
| --- | --- |
| Blue, breathing | Working |
| Purple, pulsing | Running a tool |
| Yellow, blinking | Waiting for approval or an answer |
| Orange, pulsing | Retrying |
| Green | Session finished normally |
| Red, pulsing | Session failed |
| Off | Free, interrupted, deleted or archived |

**Idle:** after 10 minutes without active work, unanswered prompts or unresolved errors, two blue Zs drift up and down. New work wakes the display.

**All done:** a green check, fireworks, then a check. Plays once when the last active session finishes successfully; interrupted sessions don't count as successes. A green LED means OpenCode completed the turn, not that tests passed or the answer is correct.

**This is fine:** three distinct failed sessions trigger a dumpster fire. It gets bigger at five and fills the display at eight. Retrying or removing failed sessions clears their errors. An individual tool failure is not a session failure.

**Performance review:** while working or asleep, let the board rest for a second, then pick it up with a small tilt. It freezes, looks both ways and starts frantically typing. The 15-second cooldown prevents repeats. Movement is estimated, not touch sensing. The demo forces this scene; test the sensor separately with a real task.

Effects last about five seconds. Pending questions and permissions take priority. After an effect the current grid returns, not a stale screenshot. On loss of the host heartbeat the dash returns after four seconds.

## Optional controls

Quit OpenCode before running the commands below. On Windows substitute **py -3** for **python3**.

| Command | Purpose |
| --- | --- |
| python3 install.py --doctor | Check the plugin location, USB reply and motion sensor ID |
| python3 install.py --demo | Preview statuses and all four scenes; no model required |
| python3 install.py --plugin-only | Install or repair the plugin without opening a serial port |
| python3 install.py --port /dev/cu.usbmodem1101 | Select a known port for setup; substitute the actual name (e.g. COM5 on Windows). This saves the port in settings.json; set it back to "auto" afterwards if you move the board between sockets |
| python3 install.py --plugin-only --legacy | Force a legacy OpenCode 1.x function export |
| python3 install.py --uninstall | Remove the plugin only; the firmware is not rolled back |

Settings live in **~/.clawd64/settings.json** on Mac or **%USERPROFILE%&#92;.clawd64&#92;settings.json** on Windows. Restart OpenCode after editing. Brightness is capped to reduce heating. Do not bypass these limits in an enclosure.

| Setting | Default | Accepted values |
| --- | --- | --- |
| brightness | 15 | 1–15 percent, plus a total channel cap |
| rotation | 0 | 0, 90, 180 or 270 degrees clockwise; change if the check is sideways |
| motion | true | true or false |
| idle_minutes | 10 | Greater than 0 through 1440 |
| linger_seconds | 3600 | 5–3600; how long green and red lights stay on after a session ends |
| port | "auto" | "auto" or a specific serial device name |

Example that turns finished lights off after one minute:

```json
{
  "brightness": 15,
  "rotation": 0,
  "motion": true,
  "idle_minutes": 10,
  "linger_seconds": 60,
  "port": "auto"
}
```

## Troubleshooting

- **No device:** use a known data cable and a direct USB port. Close serial monitors. Hold BOOT, tap RESET and release BOOT, then run setup again. After writing, tap RESET if needed. If macOS asks about the USB accessory, make sure it is your board.
- **Red dash:** quit the app and any old OpenCode server, then run the doctor. If it passes, restart OpenCode on the USB-connected computer with plugins enabled. A remote server, WSL or a container won't automatically have the host's USB device.
- **Red dash after moving the board to another socket, monitor or hub:** the serial device name depends on the USB path (on a Mac, for example, /dev/cu.usbmodem1101 directly and /dev/cu.usbmodem111101 through a monitor hub). A fixed "port" in settings.json, for example one saved by --port, then points to a device that no longer exists. Set "port" to "auto" and restart OpenCode; auto-detection finds the board by its USB ID (303A:1001) under any name. Hubs in monitors can also take a few seconds after the computer wakes before the board reappears.
- **No movement response:** the doctor should show “Motion sensor: detected”. Let the board rest first and tilt as you lift. A lift straight up very slowly may go unnoticed. If the IMU is unavailable, the status grid still works.
- **Python or SSL errors:** use a recent python.org installation. On macOS complete the Python installer's certificates step if needed. If you removed the underlying Python installation, quit OpenCode, remove only the .clawd64/runtime directory, and rerun setup with the new Python.
- **Moving computers:** install on the new host. The installer will recognize a board that already has the firmware. After setup the extracted folder is not needed to run the plugin; keep it for diagnostics or removal.
- **Uninstall completely:** after removing the plugin and quitting OpenCode you can delete the .clawd64 directory. Replacing the device software requires flashing another firmware or your backup.

## Scope and privacy

OpenCode discovers a local clawd64.js in its config's plugins directory. The installer respects OPENCODE_CONFIG_DIR and XDG_CONFIG_HOME and doesn't edit opencode.json. It targets the modern server and setup APIs, with legacy detection when opencode --version is available. The plugin starts a Python USB worker on demand. Only hashed session IDs, status codes and transition times are shared through per-process snapshots under .clawd64/run. They are removed at normal exit; crashed workers' snapshots are ignored after six seconds. Only the 64 status characters, effect selection and display settings go over USB. No prompts, paths, source, tool output or credentials are sent to the board. The worker does not listen on a network port.

Slots stay assigned while visible. At capacity, prompts, failures and active work take precedence over old green lights. Success and failure markers age out after linger_seconds (one hour by default). Only sessions reported during the running plugin's lifetime are tracked, not chat history. Subagents sharing a single session ID share a light. Current runs from multiple local processes are merged. Restarting OpenCode resets the live view.

**Validation:** compiled for ESP32-S3 and checked the firmware image. Tested the local plugin with OpenCode 1.19.6, a local mock model and a virtual USB serial device on Linux. Both event formats, 64-pixel rendering, motion samples and reconnects were also exercised in software. Since then it has been used on macOS with OpenCode 2.3.0 and a physical board. Native Windows has not been verified. The supplied binary is a prototype. See BUILD.md for source, tests and dependencies.
