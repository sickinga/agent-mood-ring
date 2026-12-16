# Developer notes

The included bin/Clawd64-S3.bin is ready to use; there is no need to build it for setup.

## Rebuild

With Python, PlatformIO Core 6.x and esptool 4.9.0, from the package root:

```sh
pio run -d firmware
python3 firmware/merge.py
```

The merge script assumes the standard PlatformIO location unless PLATFORMIO_CORE_DIR is set. The build pins espressif32 6.10.0, Arduino-ESP32 2.0.17 and Adafruit NeoPixel 1.12.5. Rebuilding can change timestamps and paths. Review the build, then update DIGEST in install.py to the new SHA-256 printed by merge.py. The installer skips recognized firmware, so to replace an already-flashed build first put the Matrix into ROM download mode (hold BOOT, tap RESET, release BOOT). Flashing is destructive.

Hardware: native ESP32-S3 USB Serial/JTAG at 115200, 4 MiB DIO, 80 MHz flash. Matrix data GPIO14, RGB 800 kHz row-major. QMI8658 SDA GPIO11 / SCL GPIO12, WHO_AM_I 0x05 on 0x6a or 0x6b; ±4g and ±512 dps. No network provisioning.

## Tests

Use Python with pyserial 3.5, Node 20+ and a C++11 compiler. The USB integration test uses a pseudo-terminal on macOS/Linux; no actual board is opened.

```sh
python3 tests/test_bridge.py
python3 tests/usb.py
c++ -std=c++11 -Wall -Wextra -Werror tests/display.cpp -o display-test
./display-test
```

## Wire protocol

The device sends a CLAWD64/1 beacon followed by IMU=0 or IMU=1 every 750 ms. The host waits for that exact firmware signature before writing status. Auto-detection only considers VID:PID 303A:1001. The installer additionally requires manual consent before using esptool on an unrecognized board.

Frames are ASCII with LF termination. The 71 bytes preceding LF are: C1, two decimal brightness digits (01–15), one quarter-turn digit, one motion digit, a mode character, then 64 cells. Modes: N normal/heartbeat, Z sleep, C completion, F/G/H fire levels, p force demo review. Cells: . empty, B busy, T tool, W wait, R retry, D done, E error. C1 OK acknowledges a valid frame. A normal frame updates the grid under an animation. Host timeout: 4 s.

## Libraries and references

- [OpenCode local plugins](https://opencode.ai/docs/plugins/) and [server plugins](https://opencode.ai/docs/build/plugins/server).
- [Waveshare ESP32-S3-Matrix](https://www.waveshare.com/wiki/ESP32-S3-Matrix) and [vendor examples](https://files.waveshare.com/wiki/ESP32-S3-Matrix/ESP32-S3-Matrix-Demo.zip).
- [Espressif Arduino-ESP32 2.0.17](https://github.com/espressif/arduino-esp32/tree/2.0.17), Arduino team and Espressif Systems. Arduino core and Wire: LGPL 2.1 or later and individual file licenses. [ESP-IDF](https://github.com/espressif/esp-idf), Espressif Systems and contributors: Apache 2.0 and component licenses.
- [Adafruit NeoPixel 1.12.5](https://github.com/adafruit/Adafruit_NeoPixel/tree/1.12.5), Adafruit Industries and contributors: LGPL v3. Relevant library sources and copyright notices are included under notices. These source copies are not used automatically by PlatformIO; to modify and relink a dependency use a local library or framework override and rebuild the firmware above.
- [PySerial](https://github.com/pyserial/pyserial) and [esptool](https://github.com/espressif/esptool) are installed separately via pip. No OpenCode executable or model is bundled.
