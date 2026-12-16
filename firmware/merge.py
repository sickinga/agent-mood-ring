"""Combine the S3 bootloader, partition table, OTA selector and firmware for offset zero."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
root = Path(__file__).resolve().parents[1]
pio = Path(os.environ.get("PLATFORMIO_CORE_DIR", Path.home()/".platformio")).expanduser()
folder = root/"firmware"/".pio"/"build"/"clawd"
ota = pio/"packages"/"framework-arduinoespressif32"/"tools"/"partitions"/"boot_app0.bin"
output = root/"bin"/"Clawd64-S3.bin"
output.parent.mkdir(exist_ok=True)
subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3", "merge_bin",
                "-o", str(output), "--flash_mode", "dio", "--flash_freq", "80m", "--flash_size", "4MB",
                "0x0", str(folder/"bootloader.bin"), "0x8000", str(folder/"partitions.bin"),
                "0xe000", str(ota), "0x10000", str(folder/"firmware.bin")], check=True)
print(hashlib.sha256(output.read_bytes()).hexdigest())
